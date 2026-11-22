"""Journalisation technique : une ligne JSON par exécution, sans contenu brut."""

from __future__ import annotations

import json
from datetime import datetime, timezone

from .config import Settings


def log_run(
    settings: Settings,
    role: str,
    answer_prompt_version: str,
    evidence_prompt_version: str,
    index_version: str | None,
    citation_ids: list[str],
    status: str,
    latency_ms: int,
    model_calls: int,
    model_name: str,
    reranker_mode: str | None = None,
    reranker_version: str | None = None,
    image_index_version: str | None = None,
    agent_prompt_version: str | None = None,
    mcp_calls: int | None = None,
) -> None:
    record = {
        "ts": datetime.now(timezone.utc).isoformat(),
        "role": role,
        "model": model_name,
        "prompt_version": answer_prompt_version,
        "evidence_prompt_version": evidence_prompt_version,
        "index_version": index_version,
        "citation_ids": citation_ids,
        "status": status,
        "latency_ms": latency_ms,
        "model_calls": model_calls,
        "reranker_mode": reranker_mode,
        "reranker_version": reranker_version,
        "image_index_version": image_index_version,
        "agent_prompt_version": agent_prompt_version,
        "mcp_calls": mcp_calls,
    }
    settings.log_path.parent.mkdir(parents=True, exist_ok=True)
    with settings.log_path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(record, ensure_ascii=False) + "\n")
