"""Schémas Pydantic de la V1."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field, model_validator

StatusV1 = Literal["answered", "needs_clarification", "abstained", "report_proposed"]
SignalOriginV1 = Literal["documentaire", "observation_visuelle", "hypothese_non_confirmee"]


class CitationV1(BaseModel):
    document_id: str
    page: int = Field(ge=1)
    element_id: str
    excerpt: str = ""


class SignalV1(BaseModel):
    type: str
    description: str
    citation_ids: list[str] = Field(default_factory=list)
    origin: SignalOriginV1 = "documentaire"


class AnswerV1(BaseModel):
    status: StatusV1
    answer: str
    signals: list[SignalV1] = Field(default_factory=list)
    citations: list[CitationV1] = Field(default_factory=list)
    uncertainties: list[str] = Field(default_factory=list)
    clarification_question: str | None = None
    proposed_action: dict | None = None

    @model_validator(mode="after")
    def check_consistency(self) -> "AnswerV1":
        if self.proposed_action is not None:
            raise ValueError("proposed_action must be null in V1")
        if self.status == "needs_clarification" and not self.clarification_question:
            raise ValueError("clarification_question is required when status is needs_clarification")
        if self.status == "abstained" and self.citations:
            raise ValueError("abstained answers must not contain citations")
        return self


class ClaimV1(BaseModel):
    text: str
    citation_ids: list[str] = Field(default_factory=list)


class InternalAnswerV1(BaseModel):
    status: Literal["answered", "needs_clarification", "abstained"]
    claims: list[ClaimV1] = Field(default_factory=list)
    signals: list[SignalV1] = Field(default_factory=list)
    uncertainties: list[str] = Field(default_factory=list)
    clarification_question: str | None = None


class EvidenceVerdictV1(BaseModel):
    claim_index: int = Field(ge=0)
    verdict: Literal["SUPPORTED", "NOT_SUPPORTED"]
    reason: str = ""


class EvidenceResultV1(BaseModel):
    verdicts: list[EvidenceVerdictV1] = Field(default_factory=list)
