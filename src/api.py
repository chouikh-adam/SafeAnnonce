"""API FastAPI V1 : /ask et /health."""

from __future__ import annotations

from fastapi import FastAPI, Header, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from .auth import InvalidApiKey
from .backend import BudgetExceeded
from .config import get_settings
from .rag import RAGService, load_prompt
from .retrieval import load_index_version

app = FastAPI(title="SafeAnnonce V1", version="1.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["GET", "POST"],
    allow_headers=["*"],
)

_service: RAGService | None = None


class AskRequest(BaseModel):
    question: str = Field(min_length=1, max_length=600)


def get_service() -> RAGService:
    global _service
    if _service is None:
        _service = RAGService()
    return _service


@app.get("/health")
def health() -> dict:
    settings = get_settings()
    _, prompt_version = load_prompt(settings, "answer_v1.yaml")
    return {
        "status": "ok",
        "model": settings.ollama_model,
        "prompt_version": prompt_version,
        "index_version": load_index_version(settings),
    }


@app.post("/ask")
def ask(
    payload: AskRequest,
    x_api_key: str | None = Header(default=None, alias="X-API-Key"),
) -> dict:
    try:
        result = get_service().answer(payload.question, x_api_key)
    except InvalidApiKey as exc:
        raise HTTPException(status_code=401, detail=str(exc)) from exc
    except BudgetExceeded as exc:
        raise HTTPException(status_code=504, detail=str(exc)) from exc
    return result.answer.model_dump()
