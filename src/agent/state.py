from __future__ import annotations

from typing import Any, TypedDict


class AgentState(TypedDict, total=False):
    question: str
    listing_id: str | None
    seller_id: str | None
    images: list[str]
    role: str
    report_requested: bool
    mcp_targets: list[str]
    status: str
    answer: dict[str, Any]
    signals: list[dict[str, Any]]
    citations: list[dict[str, Any]]
    uncertainties: list[str]
    clarification_question: str | None
    proposed_action: dict[str, Any] | None
    mcp_results: dict[str, Any]
    mcp_history: dict[str, Any] | None
    image_extractions: list[dict[str, Any]]
    visual_findings: list[dict[str, Any]]
    duplicate_candidates: list[dict[str, Any]]
    error: dict[str, Any] | None
    draft_id: str | None
    thread_id: str
    counters: dict[str, int]
    trace: dict[str, Any]
    decision: str | None
    wait_started_at: float | None
    waiting_ms: float
    auto_started_at: float | None
