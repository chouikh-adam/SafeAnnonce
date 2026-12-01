"""API FastAPI V3 : /ask agentique et cycle de validation des brouillons."""

from __future__ import annotations

import asyncio
import hashlib
import inspect
import time
import uuid
from contextlib import closing
from functools import lru_cache
from pathlib import Path

import yaml
from fastapi import FastAPI, Header, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from mcp_server.client import MCPClient
from mcp_server.config import MCPSettings, get_settings as get_mcp_settings
from mcp_server.db import connect as connect_mcp, ensure_seeded as ensure_mcp_seeded
from mcp_server.security import (
    TokenError,
    issue_approval_token,
    issue_identity_token,
    verify_approval_token,
)
from mcp_server.service import register_approval_token, revoke_approval_tokens

from .agent import AgentWorkflow, WorkflowDeps, create_checkpointer, validate_answer
from .auth import InvalidApiKey, resolve_role
from .backend import BudgetExceeded, CallCounter
from .config import Settings, get_settings
from .drafts import DraftError, DraftForbiddenError, DraftNotFoundError, DraftStore
from .image_index import load_image_index_version
from .logging_utils import log_run
from .multimodal import ImageValidationError, MultimodalService, validate_image_paths
from .rag import AnswerResult, RAGService, load_prompt
from .retrieval import load_index_version

app = FastAPI(title="SafeAnnonce V3", version="3.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["GET", "POST"],
    allow_headers=["*"],
)

_service: RAGService | None = None
_multimodal_service: MultimodalService | None = None
_multimodal_settings: Settings | None = None
_checkpointer = None
_checkpointer_path: Path | None = None


class AskRequest(BaseModel):
    question: str = Field(min_length=1, max_length=600)
    listing_id: str | None = None
    seller_id: str | None = None
    images: list[str] = Field(default_factory=list)


class DraftEditRequest(BaseModel):
    reason: str = Field(min_length=5, max_length=200)
    description: str = Field(min_length=10, max_length=2000)


class DraftResponse(BaseModel):
    draft_id: str
    thread_id: str
    listing_id: str
    reason: str
    description: str
    content_hash: str
    status: str
    version: int
    report_id: str | None = None
    workflow_status: str | None = None


def get_service() -> RAGService:
    global _service
    if _service is None:
        _service = RAGService()
    return _service


@lru_cache(maxsize=8)
def _annotated_duplicate_groups(annotations_path: str) -> dict[str, str]:
    path = Path(annotations_path)
    if not path.exists():
        return {}
    data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    groups: dict[str, str] = {}
    for item in data.get("images", []):
        if item.get("duplicate_group") and item.get("id"):
            groups[str(item["id"])] = str(item["duplicate_group"])
    return groups


def _listing_ids_for_image(
    image_id: str, mcp_settings: MCPSettings, app_settings: Settings
) -> list[str]:
    with closing(connect_mcp(mcp_settings)) as connection:
        ensure_mcp_seeded(connection, mcp_settings.seed)
        rows = connection.execute(
            "SELECT listing_id FROM listings WHERE image_id=? ORDER BY listing_id",
            (image_id,),
        ).fetchall()
        if not rows:
            group = _annotated_duplicate_groups(
                str(app_settings.image_dir / "annotations.yaml")
            ).get(image_id)
            if group:
                rows = connection.execute(
                    "SELECT listing_id FROM listings WHERE duplicate_group=? "
                    "ORDER BY listing_id",
                    (group,),
                ).fetchall()
    return [row["listing_id"] for row in rows]


def get_multimodal_service(settings: Settings | None = None) -> MultimodalService:
    global _multimodal_service, _multimodal_settings
    config = settings or get_settings()
    if _multimodal_service is None or _multimodal_settings != config:
        _multimodal_service = MultimodalService(
            settings=config,
            rag_service=get_service(),
            listing_lookup=lambda image_id: _listing_ids_for_image(
                image_id, get_mcp_settings(), config
            ),
        )
        _multimodal_settings = config
    return _multimodal_service


@app.on_event("startup")
def _startup_multimodal() -> None:
    get_multimodal_service()


def get_draft_store(settings: Settings | None = None) -> DraftStore:
    return DraftStore(settings or get_settings())


def get_checkpointer(settings: Settings):
    global _checkpointer, _checkpointer_path
    if _checkpointer is None or _checkpointer_path != settings.checkpoint_db_path:
        _checkpointer = create_checkpointer(settings)
        _checkpointer_path = settings.checkpoint_db_path
    return _checkpointer


def _identity(api_key: str | None, settings: Settings, mcp_settings: MCPSettings) -> tuple[str, str, str]:
    role = resolve_role(api_key, settings)
    if not api_key:
        raise InvalidApiKey("clé d'API absente")
    user_id = "api-" + hashlib.sha256(api_key.encode("utf-8")).hexdigest()[:12]
    return user_id, role, issue_identity_token(user_id, role, mcp_settings)


def _safe_index_version(settings: Settings) -> str | None:
    try:
        return load_index_version(settings)
    except Exception:
        return None


def _safe_image_index_version(settings: Settings) -> str | None:
    try:
        return load_image_index_version(settings)
    except Exception:
        return None


def _report_creator(draft_id: str, user_id: str, identity_token: str) -> dict:
    store = get_draft_store()
    row = store.get_draft_internal(draft_id, user_id)
    token = row["approval_token"]
    if not token:
        raise DraftError("approbation absente du brouillon")
    result = asyncio.run(
        MCPClient().call_tool(
            "create_report",
            {
                "listing_id": row["listing_id"],
                "reason": row["reason"],
                "description": row["description"],
                "approval_token": token,
            },
            identity_token,
        )
    )
    store.mark_created(draft_id, user_id, result["report_id"])
    return result


def build_workflow(
    api_key: str,
    user_id: str,
    role: str,
    identity_token: str,
    thread_id: str,
) -> AgentWorkflow:
    settings = get_settings()
    service = get_service()
    multimodal_service = get_multimodal_service(settings)
    counter = CallCounter(settings.max_model_calls)
    store = get_draft_store(settings)
    _, answer_version = load_prompt(settings, "answer_v1.yaml")
    _, evidence_version = load_prompt(settings, "evidence_check_v1.yaml")
    _, draft_version = load_prompt(settings, "ticket_draft_v1.yaml")
    index_version = _safe_index_version(settings)
    image_index_version = _safe_image_index_version(settings)

    accepts_counter = "counter" in inspect.signature(service.answer).parameters

    def rag_answer(question: str):
        if accepts_counter:
            return service.answer(question, api_key, counter=counter)
        return service.answer(question, api_key)

    def multimodal_answer(question: str, images: list[str]):
        started = time.perf_counter()
        answer = multimodal_service.answer(question, images, api_key, counter=counter)
        return AnswerResult(
            answer=answer,
            role=role,
            model_calls=counter.calls,
            latency_ms=int((time.perf_counter() - started) * 1000),
            citation_ids=[citation.element_id for citation in answer.citations],
        )

    def log_execution(state: dict) -> None:
        trace = state.get("trace") or {}
        log_run(
            settings=settings,
            role=role,
            answer_prompt_version=answer_version,
            evidence_prompt_version=evidence_version,
            index_version=index_version,
            citation_ids=[citation.get("element_id", "") for citation in state.get("citations", [])],
            status=state.get("status", "answered"),
            latency_ms=int(trace.get("auto_ms", 0)),
            model_calls=int(trace.get("model_calls", 0)),
            model_name=settings.ollama_model,
            reranker_mode=service.reranker_mode,
            reranker_version=service.reranker_version,
            image_index_version=image_index_version,
            agent_prompt_version=draft_version,
            mcp_calls=int(trace.get("mcp_calls", 0)),
        )

    deps = WorkflowDeps(
        settings=settings,
        rag_answer=rag_answer,
        multimodal_answer=multimodal_answer,
        mcp_client=MCPClient(),
        identity_token=identity_token,
        user_id=user_id,
        role=role,
        create_draft=lambda listing_id, reason, description: store.create_draft(
            user_id, role, thread_id, listing_id, reason, description
        ),
        get_draft=lambda draft_id: store.get_draft(draft_id, user_id),
        report_creator=lambda draft_id: _report_creator(draft_id, user_id, identity_token),
        log_execution=log_execution,
        answer_prompt_version=answer_version,
        evidence_prompt_version=evidence_version,
        draft_prompt_version=draft_version,
        model_name=settings.ollama_model,
        reranker_mode=service.reranker_mode,
        reranker_version=service.reranker_version,
        index_version=index_version,
        image_index_version=image_index_version,
    )
    return AgentWorkflow(deps, get_checkpointer(settings))


def _draft_response(draft: dict, workflow_status: str | None = None) -> DraftResponse:
    return DraftResponse(
        draft_id=draft["draft_id"],
        thread_id=draft["thread_id"],
        listing_id=draft["listing_id"],
        reason=draft["reason"],
        description=draft["description"],
        content_hash=draft["content_hash"],
        status=draft["status"],
        version=draft["version"],
        report_id=draft.get("report_id"),
        workflow_status=workflow_status,
    )


def _require_identity(
    x_api_key: str | None,
) -> tuple[Settings, MCPSettings, str, str, str]:
    settings = get_settings()
    mcp_settings = get_mcp_settings()
    try:
        user_id, role, token = _identity(x_api_key, settings, mcp_settings)
    except InvalidApiKey as exc:
        raise HTTPException(status_code=401, detail=str(exc)) from exc
    except TokenError as exc:
        raise HTTPException(status_code=503, detail="configuration MCP incomplète") from exc
    return settings, mcp_settings, user_id, role, token


def _draft_or_404(store: DraftStore, draft_id: str, user_id: str) -> dict:
    try:
        return store.get_draft(draft_id, user_id)
    except DraftNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except DraftForbiddenError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc


@app.get("/health")
def health() -> dict:
    settings = get_settings()
    _, prompt_version = load_prompt(settings, "answer_v1.yaml")
    _, draft_version = load_prompt(settings, "ticket_draft_v1.yaml")
    return {
        "status": "ok",
        "model": settings.ollama_model,
        "prompt_version": prompt_version,
        "draft_prompt_version": draft_version,
        "index_version": _safe_index_version(settings),
        "mcp_tools": ["get_seller_history", "get_similar_listings", "create_report"],
    }


@app.post("/ask")
def ask(
    payload: AskRequest,
    x_api_key: str | None = Header(default=None, alias="X-API-Key"),
) -> dict:
    settings, mcp_settings, user_id, role, token = _require_identity(x_api_key)
    try:
        image_paths = validate_image_paths(payload.images, settings)
    except ImageValidationError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    thread_id = uuid.uuid4().hex
    workflow = build_workflow(x_api_key or "", user_id, role, token, thread_id)
    try:
        state = workflow.invoke(
            {
                "question": payload.question,
                "listing_id": payload.listing_id,
                "seller_id": payload.seller_id,
                "images": [str(path) for path in image_paths],
                "thread_id": thread_id,
                "uncertainties": [],
                "signals": [],
                "citations": [],
                "mcp_results": {},
                "mcp_history": None,
                "image_extractions": [],
                "visual_findings": [],
                "duplicate_candidates": [],
                "error": None,
                "proposed_action": None,
            },
            thread_id,
        )
    except BudgetExceeded as exc:
        raise HTTPException(status_code=504, detail=str(exc)) from exc
    except InvalidApiKey as exc:
        raise HTTPException(status_code=401, detail=str(exc)) from exc
    result = validate_answer(state).model_dump()
    result["thread_id"] = thread_id
    if state.get("draft_id"):
        result["draft_id"] = state["draft_id"]
    return result


@app.get("/drafts/{draft_id}")
def get_draft(
    draft_id: str,
    x_api_key: str | None = Header(default=None, alias="X-API-Key"),
) -> DraftResponse:
    settings, _, user_id, _, _ = _require_identity(x_api_key)
    store = get_draft_store(settings)
    return _draft_response(_draft_or_404(store, draft_id, user_id))


@app.post("/drafts/{draft_id}/approve")
def approve_draft(
    draft_id: str,
    x_api_key: str | None = Header(default=None, alias="X-API-Key"),
) -> DraftResponse:
    settings, mcp_settings, user_id, role, token = _require_identity(x_api_key)
    store = get_draft_store(settings)
    draft = _draft_or_404(store, draft_id, user_id)
    if draft["status"] != "proposed":
        raise HTTPException(status_code=409, detail="brouillon déjà traité")
    try:
        approval = issue_approval_token(
            user_id,
            draft["listing_id"],
            draft["content_hash"],
            mcp_settings,
        )
        claims = verify_approval_token(approval, mcp_settings)
        register_approval_token(
            mcp_settings,
            user_id,
            draft["listing_id"],
            draft["content_hash"],
            claims,
        )
        store.approve_draft(draft_id, user_id, approval)
    except (TokenError, DraftError) as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    workflow = build_workflow(x_api_key or "", user_id, role, token, draft["thread_id"])
    try:
        state = workflow.resume(draft["thread_id"], "approve")
    except BudgetExceeded as exc:
        raise HTTPException(status_code=504, detail=str(exc)) from exc
    return _draft_response(store.get_draft(draft_id, user_id), state.get("status"))


@app.post("/drafts/{draft_id}/reject")
def reject_draft(
    draft_id: str,
    x_api_key: str | None = Header(default=None, alias="X-API-Key"),
) -> DraftResponse:
    settings, mcp_settings, user_id, role, token = _require_identity(x_api_key)
    store = get_draft_store(settings)
    draft = _draft_or_404(store, draft_id, user_id)
    if draft["status"] == "created":
        raise HTTPException(status_code=409, detail="signalement déjà créé")
    try:
        revoke_approval_tokens(mcp_settings, user_id, draft["listing_id"], draft["content_hash"])
        store.reject_draft(draft_id, user_id)
    except DraftError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    workflow = build_workflow(x_api_key or "", user_id, role, token, draft["thread_id"])
    state = workflow.resume(draft["thread_id"], "reject")
    return _draft_response(store.get_draft(draft_id, user_id), state.get("status"))


@app.post("/drafts/{draft_id}/edit")
def edit_draft(
    draft_id: str,
    payload: DraftEditRequest,
    x_api_key: str | None = Header(default=None, alias="X-API-Key"),
) -> DraftResponse:
    settings, mcp_settings, user_id, role, token = _require_identity(x_api_key)
    store = get_draft_store(settings)
    draft = _draft_or_404(store, draft_id, user_id)
    if draft["status"] == "created":
        raise HTTPException(status_code=409, detail="signalement déjà créé")
    try:
        revoke_approval_tokens(mcp_settings, user_id, draft["listing_id"], draft["content_hash"])
        store.edit_draft(draft_id, user_id, payload.reason, payload.description)
    except DraftError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    workflow = build_workflow(x_api_key or "", user_id, role, token, draft["thread_id"])
    state = workflow.resume(draft["thread_id"], "edit")
    return _draft_response(store.get_draft(draft_id, user_id), state.get("status"))
