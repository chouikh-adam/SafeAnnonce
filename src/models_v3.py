from __future__ import annotations

import re
from typing import Any, Literal

from pydantic import BaseModel, Field, model_validator

from .models import CitationV1, SignalV1
from .models_v2 import DuplicateCandidateV2, ImageExtractionV2, VisualFindingV2

StatusV3 = Literal[
    "answered",
    "needs_clarification",
    "abstained",
    "report_proposed",
    "report_created",
    "report_rejected",
]


class ProposedActionV3(BaseModel):
    type: Literal["create_report"] = "create_report"
    listing_id: str
    reason: str = Field(min_length=5, max_length=200)
    description: str = Field(min_length=10, max_length=2000)
    content_hash: str = Field(pattern=r"^[0-9a-f]{64}$")


class AgentErrorV3(BaseModel):
    code: Literal[
        "approval_expired",
        "approval_already_used",
        "approval_invalid",
        "database_busy",
        "internal_error",
        "budget_exceeded",
        "invalid_request",
    ]
    message: str
    retryable: bool = False


class WorkflowTraceV3(BaseModel):
    model_calls: int = Field(ge=0, default=0)
    mcp_calls: int = Field(ge=0, default=0)
    graph_steps: int = Field(ge=0, default=0)
    auto_ms: int = Field(ge=0, default=0)
    waiting_ms: int = Field(ge=0, default=0)
    mcp_used: list[str] = Field(default_factory=list)
    report_id: str | None = None
    versions: dict[str, str] = Field(default_factory=dict)


class AnswerV3(BaseModel):
    status: StatusV3
    answer: str
    signals: list[SignalV1] = Field(default_factory=list)
    citations: list[CitationV1] = Field(default_factory=list)
    uncertainties: list[str] = Field(default_factory=list)
    clarification_question: str | None = None
    proposed_action: ProposedActionV3 | None = None
    image_extractions: list[ImageExtractionV2] = Field(default_factory=list)
    visual_findings: list[VisualFindingV2] = Field(default_factory=list)
    duplicate_candidates: list[DuplicateCandidateV2] = Field(default_factory=list)
    mcp_history: dict[str, Any] | None = None
    error: AgentErrorV3 | None = None
    trace: WorkflowTraceV3 = Field(default_factory=WorkflowTraceV3)

    @model_validator(mode="after")
    def check_consistency(self) -> "AnswerV3":
        if self.status == "needs_clarification" and not self.clarification_question:
            raise ValueError("clarification_question requise")
        if self.status == "abstained" and self.citations:
            raise ValueError("abstention sans citation")
        if self.status in {"report_proposed", "report_created"} and self.proposed_action is None:
            raise ValueError("action de signalement requise")
        if self.status in {"answered", "abstained", "needs_clarification", "report_rejected"} and self.proposed_action is not None:
            raise ValueError("action de signalement interdite pour cet état")
        texts = [self.answer, *self.uncertainties, *(signal.description for signal in self.signals)]
        for text in texts:
            if re.search(r"\b\d{1,3}\s*%", text):
                raise ValueError("aucun pourcentage de confiance inventé")
            if re.search(r"c['’]est une arnaque|est un escroc|fraude avérée|sans aucun doute", text, re.I):
                raise ValueError("aucun verdict sur une personne")
        return self
