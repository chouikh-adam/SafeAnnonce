from __future__ import annotations

import re
from typing import Literal

from pydantic import BaseModel, Field, model_validator

from .models import CitationV1, SignalV1, StatusV1


class ImageExtractionV2(BaseModel):
    image_id: str
    source: Literal["ocr", "vlm"]
    text: str
    fields: dict[str, str] = Field(default_factory=dict)
    quality: Literal["usable", "low", "non_lisible"]


class VisualFindingV2(BaseModel):
    type: str
    description: str
    image_ids: list[str] = Field(default_factory=list)


class DuplicateCandidateV2(BaseModel):
    image_id: str
    matched_image_id: str
    method: Literal["phash"]
    distance: int = Field(ge=0)
    listing_ids: list[str] = Field(default_factory=list)


class PipelineTraceV2(BaseModel):
    ocr_ms: int = Field(ge=0)
    vlm_calls: int = Field(ge=0)
    vlm_ms: int = Field(ge=0)
    duplicate_checks: int = Field(ge=0)

    @model_validator(mode="after")
    def check_vlm_calls(self) -> "PipelineTraceV2":
        if self.vlm_calls > 1:
            raise ValueError("au plus un appel VLM par demande")
        return self


class AnswerV2(BaseModel):
    status: StatusV1
    answer: str
    signals: list[SignalV1] = Field(default_factory=list)
    citations: list[CitationV1] = Field(default_factory=list)
    uncertainties: list[str] = Field(default_factory=list)
    clarification_question: str | None = None
    proposed_action: dict | None = None
    image_extractions: list[ImageExtractionV2] = Field(default_factory=list)
    visual_findings: list[VisualFindingV2] = Field(default_factory=list)
    duplicate_candidates: list[DuplicateCandidateV2] = Field(default_factory=list)
    trace: PipelineTraceV2 = Field(default_factory=lambda: PipelineTraceV2(ocr_ms=0, vlm_calls=0, vlm_ms=0, duplicate_checks=0))

    @model_validator(mode="after")
    def check_consistency(self) -> "AnswerV2":
        if self.proposed_action is not None:
            raise ValueError("proposed_action must be null in V2A")
        if self.status == "report_proposed":
            raise ValueError("report_proposed requires MCP approval flow")
        if self.status == "needs_clarification" and not self.clarification_question:
            raise ValueError("clarification_question is required when status is needs_clarification")
        if self.status == "abstained" and self.citations:
            raise ValueError("abstained answers must not contain citations")
        texts = [self.answer, *self.uncertainties, *(finding.description for finding in self.visual_findings)]
        for text in texts:
            if re.search(r"\b\d{1,3}\s*%", text):
                raise ValueError("aucun pourcentage de confiance inventé n'est autorisé")
            if re.search(r"c['’]est une arnaque|est un escroc|fraude avérée|sans aucun doute", text, re.I):
                raise ValueError("aucun verdict sur une personne n'est autorisé")
        return self
