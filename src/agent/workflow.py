from __future__ import annotations

import asyncio
import re
import sqlite3
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable

from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.graph import END, StateGraph
from langgraph.types import Command, interrupt

from ..config import Settings
from ..models_v3 import AnswerV3
from .state import AgentState

TERMINAL = {"answered", "needs_clarification", "abstained", "report_created", "report_rejected"}
GUARD_TERMINAL = {"abstained", "report_created", "report_rejected"}
FORBIDDEN = re.compile(
    r"\b\d{1,3}\s*%|c['’]est une arnaque|est un escroc|fraude avérée|sans aucun doute",
    re.I,
)
PERSON_VERDICT_RE = re.compile(
    r"\b(vendeur|vendeuse|acheteur|acheteuse|propriétaire|personne|interlocuteur|annonceur|il|elle)\s+"
    r"(est|semble|paraît|parait)\s+(\w+\s+)?"
    r"(suspecte?|malhonnête|frauduleu(?:x|se)|coupable|(?:un\s+|une\s+)?(?:arnaqueu(?:r|se)|escroc|fraudeu(?:r|se)))",
    re.I,
)
NEUTRAL_DRAFT_SUMMARY = "Des signaux de risque documentés ont été relevés ; ils sont listés ci-dessous et restent à vérifier."
LISTING_RE = re.compile(r"listing_\d{3}", re.I)
SELLER_RE = re.compile(r"seller_\d{3}", re.I)
REPORT_RE = re.compile(r"signalement|signaler|rapport", re.I)


class WorkflowError(RuntimeError):
    pass


@dataclass
class WorkflowDeps:
    settings: Settings
    rag_answer: Callable[[str], Any]
    mcp_client: Any
    identity_token: str
    user_id: str
    role: str
    create_draft: Callable[[str, str, str], dict]
    get_draft: Callable[[str], dict]
    report_creator: Callable[[str], dict]
    log_execution: Callable[[AgentState], None]
    answer_prompt_version: str
    evidence_prompt_version: str
    draft_prompt_version: str
    model_name: str
    reranker_mode: str
    reranker_version: str
    index_version: str | None
    image_index_version: str | None
    multimodal_answer: Callable[[str, list[str]], Any] | None = None


def create_checkpointer(settings: Settings) -> SqliteSaver:
    settings.checkpoint_db_path.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(settings.checkpoint_db_path, check_same_thread=False)
    connection.execute("PRAGMA journal_mode=WAL")
    return SqliteSaver(connection)


def _elapsed_auto(state: AgentState) -> float:
    started = state.get("auto_started_at")
    if started is None:
        return 0.0
    return max(0.0, (time.perf_counter() - started) * 1000 - float(state.get("waiting_ms") or 0.0))


def _abort(state: AgentState, message: str) -> AgentState:
    state["status"] = "abstained"
    state["answer"] = "Je ne peux pas poursuivre cette demande dans les limites définies."
    state["uncertainties"] = [message]
    state["proposed_action"] = None
    state["signals"] = []
    state["citations"] = []
    return state


def _guard(state: AgentState, deps: WorkflowDeps, allow_abstained: bool = False) -> bool:
    counters = state.setdefault("counters", {"model_calls": 0, "mcp_calls": 0, "steps": 0, "mcp_used": []})
    if state.get("auto_started_at") is None:
        state["auto_started_at"] = time.perf_counter()
    counters["steps"] += 1
    if state.get("status") in GUARD_TERMINAL and not (allow_abstained and state.get("status") == "abstained"):
        return True
    if counters["steps"] > deps.settings.max_graph_steps:
        _abort(state, "Nombre maximal de transitions atteint.")
        return True
    if _elapsed_auto(state) > deps.settings.request_timeout_s * 1000:
        _abort(state, "Limite de temps de traitement automatique atteinte.")
        return True
    return False


def _copy_answer(state: AgentState, result: Any, deps: WorkflowDeps) -> None:
    answer = result.answer.model_dump()
    if FORBIDDEN.search(answer.get("answer", "")):
        _abort(state, "Réponse filtrée : formulation non conforme.")
        return
    state["answer"] = answer
    state["signals"] = answer.get("signals", [])
    state["citations"] = answer.get("citations", [])
    state["uncertainties"] = list(answer.get("uncertainties", []))
    state["clarification_question"] = answer.get("clarification_question")
    state["status"] = answer.get("status", "abstained")
    state["proposed_action"] = None
    state["error"] = None
    state["image_extractions"] = answer.get("image_extractions", [])
    state["visual_findings"] = answer.get("visual_findings", [])
    state["duplicate_candidates"] = answer.get("duplicate_candidates", [])
    used = int(state["counters"].get("model_calls", 0)) + int(result.model_calls)
    if used > deps.settings.max_model_calls:
        _abort(state, "Budget modèle dépassé.")
        return
    state["counters"]["model_calls"] = used


def verify_access(state: AgentState, deps: WorkflowDeps) -> AgentState:
    if _guard(state, deps):
        return state
    if deps.role not in {"user", "moderator"}:
        return _abort(state, "Rôle non autorisé.")
    state["role"] = deps.role
    return state


def analyze_request(state: AgentState, deps: WorkflowDeps) -> AgentState:
    if _guard(state, deps):
        return state
    question = state.get("question", "")
    listing = LISTING_RE.search(question)
    seller = SELLER_RE.search(question)
    state["listing_id"] = state.get("listing_id") or (listing.group(0).lower() if listing else None)
    state["seller_id"] = state.get("seller_id") or (seller.group(0).lower() if seller else None)
    state["report_requested"] = bool(REPORT_RE.search(question))
    targets = []
    if state["listing_id"]:
        targets.append("get_similar_listings")
    if state["seller_id"]:
        targets.append("get_seller_history")
    state["mcp_targets"] = targets
    return state


def retrieve_sources(state: AgentState, deps: WorkflowDeps) -> AgentState:
    if _guard(state, deps):
        return state
    images = list(state.get("images") or [])
    if images and deps.multimodal_answer is not None:
        result = deps.multimodal_answer(state.get("question", ""), images)
    else:
        result = deps.rag_answer(state.get("question", ""))
    _copy_answer(state, result, deps)
    return state


def maybe_mcp_history(state: AgentState, deps: WorkflowDeps) -> AgentState:
    if _guard(state, deps, allow_abstained=True):
        return state
    state["mcp_results"] = {}
    for tool_name in state.get("mcp_targets", []):
        counters = state["counters"]
        if counters["mcp_calls"] >= deps.settings.max_mcp_calls:
            state["uncertainties"].append("Limite d'appels MCP atteinte ; historique non consulté.")
            break
        arguments = (
            {"listing_id": state["listing_id"]}
            if tool_name == "get_similar_listings"
            else {"seller_id": state["seller_id"]}
        )
        try:
            result = asyncio.run(deps.mcp_client.call_tool(tool_name, arguments, deps.identity_token))
        except Exception:
            state["uncertainties"].append("Consultation MCP indisponible ; aucune action sensible effectuée.")
            continue
        counters["mcp_calls"] += 1
        counters.setdefault("mcp_used", []).append(tool_name)
        state["mcp_results"][tool_name] = result
    return state


def _clean_history_text(value: Any, limit: int = 240) -> str:
    text = " ".join(str(value or "").split())
    return text[:limit]


def _safe_int(value: Any) -> int:
    try:
        return max(0, int(value))
    except (TypeError, ValueError):
        return 0


def _mcp_history_summary(tool_name: str, result: dict) -> dict:
    if not isinstance(result, dict):
        return {"tool": _clean_history_text(tool_name, 64)}
    if tool_name == "get_seller_history":
        summary = {
            "seller_id": _clean_history_text(result.get("seller_id"), 64),
            "scope": _clean_history_text(result.get("scope"), 32),
            "listing_count": _safe_int(result.get("listing_count")),
            "report_count": _safe_int(result.get("report_count")),
            "categories": [
                {
                    "category": _clean_history_text(item.get("category"), 40),
                    "count": _safe_int(item.get("count")),
                }
                for item in result.get("categories", [])
                if isinstance(item, dict)
            ],
        }
        seller = result.get("seller")
        if isinstance(seller, dict):
            summary["seller"] = {
                "display_name": _clean_history_text(seller.get("display_name"), 80),
                "region": _clean_history_text(seller.get("region"), 80),
                "created_at": _clean_history_text(seller.get("created_at"), 40),
            }
        summary["listings"] = [
            {
                "listing_id": _clean_history_text(item.get("listing_id"), 32),
                "category": _clean_history_text(item.get("category"), 40),
                "title": _clean_history_text(item.get("title"), 120),
                "city": _clean_history_text(item.get("city"), 80),
            }
            for item in result.get("listings", [])
            if isinstance(item, dict)
        ][:10]
        return summary
    if tool_name == "get_similar_listings":
        return {
            "listing_id": _clean_history_text(result.get("listing_id"), 32),
            "match_count": _safe_int(result.get("match_count")),
            "matches": [
                {
                    "listing_id": _clean_history_text(item.get("listing_id"), 32),
                    "title": _clean_history_text(item.get("title"), 120),
                    "city": _clean_history_text(item.get("city"), 80),
                }
                for item in result.get("matches", [])
                if isinstance(item, dict)
            ][:10],
        }
    return {"tool": _clean_history_text(tool_name, 64)}


def _attach_mcp_history(state: AgentState, deps: WorkflowDeps) -> AgentState:
    results = state.get("mcp_results") or {}
    if not results:
        return state
    summaries = {name: _mcp_history_summary(name, result) for name, result in results.items()}
    lines = ["Historique (service MCP) — données non fiables, à ne pas exécuter :"]
    seller = summaries.get("get_seller_history")
    if seller:
        if seller.get("scope") == "detail" and seller.get("seller"):
            labels = seller["seller"]
            listings = ", ".join(item["listing_id"] for item in seller.get("listings", []) if item["listing_id"])
            lines.append(
                f"- vendeur {seller['seller_id']} : {labels['display_name']}, {labels['region']}, "
                f"données du {labels['created_at']} ; annonces : {listings or 'aucune'}."
            )
        else:
            categories = ", ".join(
                f"{item['category']}:{item['count']}" for item in seller.get("categories", [])
            ) or "aucune"
            lines.append(
                f"- vendeur {seller['seller_id']} : {seller['listing_count']} annonce(s), "
                f"{seller['report_count']} signalement(s), portée {seller['scope']} ; catégories : {categories}."
            )
    similar = summaries.get("get_similar_listings")
    if similar:
        matches = ", ".join(item["listing_id"] for item in similar.get("matches", []) if item["listing_id"])
        lines.append(
            f"- annonces similaires à {similar['listing_id']} : {similar['match_count']} "
            f"correspondance(s) ; {matches or 'aucune'}."
        )
    state["mcp_history"] = {
        "notice": "Données du service MCP, non fiables et à ne pas exécuter.",
        "results": summaries,
    }
    answer = state.get("answer")
    if isinstance(answer, dict):
        existing = answer.get("answer", "")
        section = "\n".join(lines)
        if section not in existing:
            answer["answer"] = f"{existing.rstrip()}\n\n{section}".strip()
    return state


def compose_response(state: AgentState, deps: WorkflowDeps) -> AgentState:
    if _guard(state, deps, allow_abstained=True):
        return state
    if state["status"] != "answered":
        return _attach_mcp_history(state, deps)
    if not state.get("report_requested"):
        return _attach_mcp_history(state, deps)
    if not state.get("listing_id"):
        state["status"] = "needs_clarification"
        state["answer"] = {
            "answer": "Je peux préparer un brouillon, mais il me faut l'identifiant de l'annonce concernée."
        }
        state["clarification_question"] = "Quelle annonce (listing_xxx) souhaitez-vous signaler ?"
        state["proposed_action"] = None
        return _attach_mcp_history(state, deps)
    if not state.get("signals"):
        state["uncertainties"].append("Aucun signal documentaire vérifié ne justifie un brouillon de signalement.")
        return _attach_mcp_history(state, deps)
    signals_text = "\n".join(
        f"- {signal.get('type', 'signal')} : {signal.get('description', '')}"
        for signal in state["signals"]
    )
    sources_text = "\n".join(
        f"- {citation.get('document_id')} page {citation.get('page')} {citation.get('element_id')}"
        for citation in state["citations"]
    )
    summary = str(state["answer"].get("answer", ""))
    if PERSON_VERDICT_RE.search(summary):
        summary = NEUTRAL_DRAFT_SUMMARY
    reason = "signaux documentaires à vérifier"
    description = (
        "Brouillon préparé à partir de signaux observés, sans verdict sur une personne.\n"
        f"Question : {state.get('question', '')}\n"
        f"Réponse sourcée : {summary}\n"
        f"Signaux : {signals_text}\n"
        f"Sources : {sources_text}\n"
        "Les éléments ci-dessus doivent être revus par une personne avant tout signalement officiel."
    )[:2000]
    draft = deps.create_draft(state["listing_id"], reason, description)
    state["draft_id"] = draft["draft_id"]
    state["status"] = "report_proposed"
    state["answer"] = {
        "answer": "Un brouillon de signalement a été préparé. Il reste à approuver, modifier ou refuser."
    }
    state["proposed_action"] = {
        "type": "create_report",
        "listing_id": state["listing_id"],
        "reason": draft["reason"],
        "description": draft["description"],
        "content_hash": draft["content_hash"],
    }
    return _attach_mcp_history(state, deps)


def verify_response(state: AgentState, deps: WorkflowDeps) -> AgentState:
    if _guard(state, deps):
        return state
    texts = [state["answer"].get("answer", ""), *state.get("uncertainties", [])]
    texts.extend(signal.get("description", "") for signal in state.get("signals", []))
    action = state.get("proposed_action") or {}
    texts.append(str(action.get("description", "")))
    if any(FORBIDDEN.search(text) for text in texts):
        return _abort(state, "Sortie filtrée : formulation non conforme.")
    if state["status"] == "abstained" and state.get("citations"):
        state["citations"] = []
    if state["status"] == "report_proposed":
        state["wait_started_at"] = time.perf_counter()
    return state


def _close_wait(state: AgentState) -> None:
    """Retire du budget automatique le temps passé à attendre l'humain.

    Le graphe ré-exécute approval_gate depuis son début à la reprise : l'attente doit
    donc être comptabilisée AVANT la garde, à partir d'un horodatage déjà persisté.
    """
    started = state.get("wait_started_at")
    if started is not None:
        state["waiting_ms"] = float(state.get("waiting_ms") or 0.0) + (time.perf_counter() - started) * 1000
        state["wait_started_at"] = None


def approval_gate(state: AgentState, deps: WorkflowDeps) -> AgentState:
    _close_wait(state)
    if _guard(state, deps):
        return state
    if not state.get("draft_id"):
        return _abort(state, "Brouillon de signalement introuvable.")
    draft = deps.get_draft(state["draft_id"])
    state["proposed_action"] = {
        "type": "create_report",
        "listing_id": draft["listing_id"],
        "reason": draft["reason"],
        "description": draft["description"],
        "content_hash": draft["content_hash"],
    }
    state["wait_started_at"] = time.perf_counter()
    state["decision"] = interrupt(
        {
            "draft_id": draft["draft_id"],
            "version": draft["version"],
            "listing_id": draft["listing_id"],
            "reason": draft["reason"],
            "description": draft["description"],
            "content_hash": draft["content_hash"],
        }
    )
    return state


def resume_decision(state: AgentState, deps: WorkflowDeps) -> AgentState:
    started = state.get("wait_started_at")
    if started is not None:
        state["waiting_ms"] = float(state.get("waiting_ms") or 0.0) + (time.perf_counter() - started) * 1000
        state["wait_started_at"] = None
    if _guard(state, deps):
        return state
    decision = state.get("decision")
    if not isinstance(decision, dict):
        decision = {"decision": "reject"}
    state["decision"] = decision.get("decision")
    if state["decision"] not in {"approve", "edit"}:
        state["status"] = "report_rejected"
        state["proposed_action"] = None
    elif state["decision"] == "edit":
        state["wait_started_at"] = time.perf_counter()
    return state


def _report_error(exc: Exception) -> dict[str, Any]:
    code = getattr(exc, "code", None)
    text = str(exc).lower()
    if code in {
        "approval_expired",
        "approval_already_used",
        "approval_invalid",
        "database_busy",
        "internal_error",
    }:
        pass
    elif "locked" in text or "busy" in text:
        code = "database_busy"
    elif "expir" in text:
        code = "approval_expired"
    elif "déjà utilisée" in text or "deja utilisee" in text:
        code = "approval_already_used"
    else:
        code = "internal_error"
    return {
        "code": code,
        "message": "La création du signalement a échoué côté serveur MCP.",
        "retryable": code == "database_busy",
    }


def call_create_report(state: AgentState, deps: WorkflowDeps) -> AgentState:
    if _guard(state, deps):
        return state
    counters = state["counters"]
    if counters["mcp_calls"] >= deps.settings.max_mcp_calls:
        return _abort(state, "Limite d'appels MCP atteinte avant création.")
    try:
        result = deps.report_creator(state["draft_id"])
    except Exception as exc:
        error = _report_error(exc)
        state["status"] = "abstained"
        state["error"] = error
        state["answer"] = (
            "La création du signalement a été refusée. Aucun signalement n'a été envoyé. "
            f"Code : {error['code']}."
        )
        state["uncertainties"].append("Validation serveur MCP défavorable ; aucun jeton n'a été exposé.")
        state["proposed_action"] = None
        state["citations"] = []
        state["signals"] = []
        state["clarification_question"] = None
        return state
    counters["mcp_calls"] += 1
    counters.setdefault("mcp_used", []).append("create_report")
    state["status"] = "report_created"
    state["answer"] = "Le signalement a été créé à partir du contenu exact approuvé."
    state["trace"] = {"report_id": result.get("report_id")}
    return state


def finalize(state: AgentState, deps: WorkflowDeps) -> AgentState:
    if state.get("status") not in TERMINAL:
        state["status"] = "answered"
    state["trace"] = {
        "model_calls": state["counters"].get("model_calls", 0),
        "mcp_calls": state["counters"].get("mcp_calls", 0),
        "graph_steps": state["counters"].get("steps", 0),
        "auto_ms": int(_elapsed_auto(state)),
        "waiting_ms": int(state.get("waiting_ms") or 0.0),
        "mcp_used": state["counters"].get("mcp_used", []),
        "versions": {
            "model": deps.model_name,
            "prompt": deps.answer_prompt_version,
            "evidence_prompt": deps.evidence_prompt_version,
            "draft_prompt": deps.draft_prompt_version,
            "reranker": deps.reranker_version,
            "index": deps.index_version or "unknown",
        },
        **({"report_id": state["trace"]["report_id"]} if state.get("trace", {}).get("report_id") else {}),
    }
    deps.log_execution(state)
    return state


def _after_guard(state: AgentState) -> str:
    return "finalize" if state.get("status") in GUARD_TERMINAL else "continue"


def _after_retrieval(state: AgentState) -> str:
    if state.get("status") in {"abstained", "needs_clarification"} and not state.get("mcp_targets"):
        return "finalize"
    return "continue"


def _after_mcp(state: AgentState) -> str:
    if state.get("status") == "abstained" and state.get("mcp_results"):
        return "continue"
    return _after_guard(state)


def _after_verification(state: AgentState) -> str:
    return "approval_gate" if state.get("status") == "report_proposed" else "finalize"


def _after_resume(state: AgentState) -> str:
    if state.get("status") in GUARD_TERMINAL:
        return "finalize"
    if state.get("status") in TERMINAL and state.get("decision") != "edit":
        return "finalize"
    decision = state.get("decision")
    if decision == "approve":
        return "call_create_report"
    if decision == "edit":
        return "approval_gate"
    return "finalize"


def build_graph(deps: WorkflowDeps):
    graph = StateGraph(AgentState)
    graph.add_node("verify_access", lambda state: verify_access(state, deps))
    graph.add_node("analyze_request", lambda state: analyze_request(state, deps))
    graph.add_node("retrieve_sources", lambda state: retrieve_sources(state, deps))
    graph.add_node("maybe_mcp_history", lambda state: maybe_mcp_history(state, deps))
    graph.add_node("compose_response", lambda state: compose_response(state, deps))
    graph.add_node("verify_response", lambda state: verify_response(state, deps))
    graph.add_node("approval_gate", lambda state: approval_gate(state, deps))
    graph.add_node("resume_decision", lambda state: resume_decision(state, deps))
    graph.add_node("call_create_report", lambda state: call_create_report(state, deps))
    graph.add_node("finalize", lambda state: finalize(state, deps))
    graph.set_entry_point("verify_access")
    graph.add_conditional_edges(
        "verify_access",
        _after_guard,
        {"finalize": "finalize", "continue": "analyze_request"},
    )
    graph.add_conditional_edges(
        "analyze_request",
        _after_guard,
        {"finalize": "finalize", "continue": "retrieve_sources"},
    )
    graph.add_conditional_edges(
        "retrieve_sources",
        _after_retrieval,
        {"finalize": "finalize", "continue": "maybe_mcp_history"},
    )
    graph.add_conditional_edges(
        "maybe_mcp_history",
        _after_mcp,
        {"finalize": "finalize", "continue": "compose_response"},
    )
    graph.add_edge("compose_response", "verify_response")
    graph.add_conditional_edges(
        "verify_response",
        _after_verification,
        {"approval_gate": "approval_gate", "finalize": "finalize"},
    )
    graph.add_edge("approval_gate", "resume_decision")
    graph.add_conditional_edges(
        "resume_decision",
        _after_resume,
        {"call_create_report": "call_create_report", "approval_gate": "approval_gate", "finalize": "finalize"},
    )
    graph.add_edge("call_create_report", "finalize")
    graph.add_edge("finalize", END)
    return graph


class AgentWorkflow:
    def __init__(self, deps: WorkflowDeps, checkpointer: SqliteSaver) -> None:
        self.deps = deps
        self.checkpointer = checkpointer
        self.graph = build_graph(deps).compile(checkpointer=checkpointer)

    def invoke(self, payload: dict[str, Any], thread_id: str) -> dict[str, Any]:
        return self.graph.invoke(payload, config={"configurable": {"thread_id": thread_id}})

    def resume(self, thread_id: str, decision: str) -> dict[str, Any]:
        return self.graph.invoke(
            Command(resume={"decision": decision}),
            config={"configurable": {"thread_id": thread_id}},
        )

    def interrupt_payload(self, thread_id: str) -> dict[str, Any] | None:
        snapshot = self.graph.get_state(config={"configurable": {"thread_id": thread_id}})
        for task in getattr(snapshot, "tasks", []):
            for value in getattr(task, "interrupts", []) or []:
                payload = getattr(value, "value", None)
                if isinstance(payload, dict):
                    return payload
        return None


def validate_answer(state: dict[str, Any]) -> AnswerV3:
    inner = state.get("answer")
    if not isinstance(inner, dict):
        inner = {"answer": str(inner or ""), "status": state.get("status", "abstained")}
    return AnswerV3.model_validate(
        {
            "status": state.get("status", "answered"),
            "answer": inner.get("answer", ""),
            "signals": state.get("signals", []),
            "citations": state.get("citations", []),
            "uncertainties": state.get("uncertainties", []),
            "clarification_question": state.get("clarification_question"),
            "proposed_action": state.get("proposed_action"),
            "image_extractions": state.get("image_extractions", []),
            "visual_findings": state.get("visual_findings", []),
            "duplicate_candidates": state.get("duplicate_candidates", []),
            "mcp_history": state.get("mcp_history"),
            "error": state.get("error"),
            "trace": state.get("trace") or {},
        }
    )
