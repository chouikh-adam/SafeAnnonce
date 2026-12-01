import re
import time
from pathlib import Path
from typing import Callable

from .backend import CallCounter
from .config import Settings, get_settings
from .image_index import (
    DUPLICATE_MAX_DISTANCE,
    ImageRecord,
    hamming_distance,
    load_image_records,
    phash,
)
from .models import SignalV1
from .models_v2 import (
    AnswerV2,
    DuplicateCandidateV2,
    ImageExtractionV2,
    PipelineTraceV2,
    VisualFindingV2,
)
from .ocr import analyze_image, should_use_vlm
from .rag import RAGService, format_messages, load_prompt
from .visual_backend import BudgetedVisualBackend, OllamaVisualBackend

ALLOWED_IMAGE_SUFFIXES = {".jpg", ".jpeg", ".png", ".webp"}
MAX_IMAGE_BYTES = 5 * 1024 * 1024
MAX_IMAGES_PER_REQUEST = 4


class ImageValidationError(ValueError):
    pass


def validate_image_paths(raw_paths: list[str], settings: Settings | None = None) -> list[Path]:
    settings = settings or get_settings()
    if len(raw_paths) > MAX_IMAGES_PER_REQUEST:
        raise ImageValidationError(f"au plus {MAX_IMAGES_PER_REQUEST} images par demande")
    root = settings.image_dir.resolve()
    paths: list[Path] = []
    for raw in raw_paths:
        if not isinstance(raw, str) or not raw.strip():
            raise ImageValidationError("chemin d'image vide")
        candidate = Path(raw)
        if not candidate.is_absolute():
            candidate = (Path.cwd() / candidate).resolve()
        if not candidate.is_relative_to(root):
            candidate = (root / raw).resolve()
        if not candidate.is_relative_to(root):
            raise ImageValidationError("image hors du dossier autorisé")
        if candidate.suffix.lower() not in ALLOWED_IMAGE_SUFFIXES:
            raise ImageValidationError("type d'image non autorisé (jpg, jpeg, png, webp)")
        if not candidate.is_file():
            raise ImageValidationError("image introuvable")
        if candidate.stat().st_size > MAX_IMAGE_BYTES:
            raise ImageValidationError("image trop volumineuse (5 Mio maximum)")
        paths.append(candidate)
    return paths


class MultimodalService:
    def __init__(
        self,
        settings: Settings | None = None,
        rag_service: RAGService | None = None,
        visual_backend=None,
        image_records: list[ImageRecord] | None = None,
        listing_lookup: Callable[[str], list[str]] | None = None,
    ) -> None:
        self.settings = settings or get_settings()
        self.counter = CallCounter(self.settings.max_model_calls)
        self.rag = rag_service or RAGService(self.settings, enable_logging=False)
        base_visual = visual_backend or OllamaVisualBackend(self.settings)
        if isinstance(base_visual, BudgetedVisualBackend):
            base_visual = base_visual.backend
        self.base_visual = base_visual
        self.visual_backend = BudgetedVisualBackend(base_visual, self.counter)
        self.records = image_records if image_records is not None else load_image_records(self.settings)
        self.listing_lookup = listing_lookup
        prompt, self.visual_prompt_version = load_prompt(self.settings, "visual_analysis_v1.yaml")
        self.visual_prompt = prompt

    def answer(
        self,
        question: str,
        image_paths: list[str | Path],
        api_key: str | None = None,
        counter: CallCounter | None = None,
    ) -> AnswerV2:
        counter = counter or self.counter
        visual_backend = BudgetedVisualBackend(self.base_visual, counter)
        started = time.perf_counter()
        paths = [Path(path) for path in image_paths]
        extractions: list[ImageExtractionV2] = []
        ocr_ms = 0
        vlm_ms = 0
        vlm_calls = 0
        uncertainties: list[str] = []
        findings: list[VisualFindingV2] = []

        needing_vlm: list[tuple[Path, ImageRecord, object]] = []
        for path in paths:
            record = self._record(path)
            ocr = analyze_image(path, self.settings)
            ocr_ms += ocr.latency_ms
            if should_use_vlm(record.kind, ocr):
                needing_vlm.append((path, record, ocr))
            else:
                extractions.append(
                    ImageExtractionV2(
                        image_id=record.image_id,
                        source="ocr",
                        text=ocr.text,
                        fields=ocr.fields,
                        quality=ocr.quality,
                    )
                )
                findings.extend(self._findings_from_text(ocr.text, ocr.fields, record.image_id))

        if needing_vlm:
            target = next((item for item in needing_vlm if item[1].kind == "photo_objet"), needing_vlm[0])
            path, record, ocr = target
            focus = self._focus(question, record)
            response = visual_backend.describe(path, focus)
            vlm_ms = response.latency_ms
            vlm_calls = 1
            unreadable = not response.text.strip() or bool(
                re.search(r"je ne (?:peux|parviens) pas (?:à )?(?:voir|lire)|image (?:est )?(?:floue|illisible)", response.text, re.I)
            )
            extractions.append(
                ImageExtractionV2(
                    image_id=record.image_id,
                    source="vlm",
                    text=response.text,
                    fields=ocr.fields,
                    quality="non_lisible" if unreadable else "usable",
                )
            )
            if not unreadable:
                findings.extend(self._findings_from_text(response.text, ocr.fields, record.image_id))
            if len(needing_vlm) > 1:
                uncertainties.append(
                    f"{len(needing_vlm) - 1} image(s) supplémentaire(s) n’ont pas pu être analysée(s) : un seul appel VLM est autorisé par demande."
                )

        duplicates, duplicate_checks = self._find_duplicates(paths)
        for candidate in duplicates:
            linked = f" ; annonces liées : {', '.join(candidate.listing_ids)}" if candidate.listing_ids else ""
            findings.append(
                VisualFindingV2(
                    type="annonce_copiee",
                    description=(
                        f"Une forte ressemblance visuelle existe avec l’image {candidate.matched_image_id} "
                        f"(distance pHash {candidate.distance}{linked}). À vérifier manuellement."
                    ),
                    image_ids=[candidate.image_id, candidate.matched_image_id],
                )
            )

        ocr_text = " ".join(item.text for item in extractions if item.source == "ocr")
        retrieval_question = f"{question.strip()} {ocr_text}".strip()
        if len(re.findall(r"\w+", retrieval_question, flags=re.UNICODE)) < 6:
            retrieval_question = f"{retrieval_question} documents signaux risque annonce".strip()
        image_queries = [item.text for item in extractions if item.text.strip()]
        rag_result = self.rag.answer(retrieval_question, api_key, counter, image_queries=image_queries)
        rag_answer = rag_result.answer

        parts = [rag_answer.answer]
        descriptions = [finding.description for finding in findings]
        if descriptions:
            joined = " ; ".join(description.rstrip(".") for description in descriptions[:6])
            parts.append(f"Signaux visuels relevés : {joined}.")
        answer_text = "\n".join(part for part in parts if part.strip())

        status = rag_answer.status
        clarification_question = rag_answer.clarification_question
        if paths and not any(item.quality == "usable" and item.text.strip() for item in extractions):
            status = "needs_clarification"
            clarification_question = (
                "L’image fournie est illisible ou inexploitable. Pouvez-vous renvoyer une capture nette, "
                "en évitant le flou et les reflets, ou décrire le texte visible ?"
            )
            answer_text = "Je ne peux pas exploiter l’image fournie.\n" + answer_text
        elif status == "abstained" and findings:
            status = "answered"
        signals = [
            SignalV1(
                type=signal.type,
                description=signal.description,
                citation_ids=signal.citation_ids,
                origin=signal.origin,
            )
            for signal in rag_answer.signals
        ]
        signals.extend(
            SignalV1(
                type=finding.type,
                description=finding.description,
                origin="hypothese_non_confirmee" if finding.type == "annonce_copiee" else "observation_visuelle",
            )
            for finding in findings
        )

        return AnswerV2(
            status=status,
            answer=answer_text,
            signals=signals,
            citations=rag_answer.citations,
            uncertainties=[*rag_answer.uncertainties, *uncertainties],
            clarification_question=clarification_question,
            image_extractions=extractions,
            visual_findings=findings,
            duplicate_candidates=duplicates,
            trace=PipelineTraceV2(
                ocr_ms=ocr_ms,
                vlm_calls=vlm_calls,
                vlm_ms=vlm_ms,
                duplicate_checks=duplicate_checks,
            ),
        )

    def _record(self, path: Path) -> ImageRecord:
        resolved = path.resolve()
        for record in self.records:
            if record.path.resolve() == resolved:
                return record
        return ImageRecord(
            image_id=path.stem,
            path=path,
            kind="capture",
            ocr_text="",
            duplicate_group=None,
            use_vlm=False,
            phash=phash(path),
        )

    def _focus(self, question: str, record: ImageRecord) -> str:
        messages = format_messages(self.visual_prompt, focus=f"question : {question} ; type : {record.kind}")
        return messages[-1]["content"]

    def _findings_from_text(self, text: str, fields: dict[str, str], image_id: str) -> list[VisualFindingV2]:
        findings: list[VisualFindingV2] = []
        lowered = text.lower()
        if fields.get("montant") and re.search(r"avant la visite|visite|rencontre", lowered):
            findings.append(
                VisualFindingV2(
                    type="acompte_avant_visite",
                    description=f"Un montant de {fields['montant']} DH est associé à une visite ou une rencontre. À vérifier.",
                    image_ids=[image_id],
                )
            )
        if fields.get("lien") or re.search(r"lien de paiement|lien de livraison", lowered):
            findings.append(
                VisualFindingV2(
                    type="lien_paiement",
                    description="Un lien de paiement ou de livraison est visible. À vérifier avant tout clic.",
                    image_ids=[image_id],
                )
            )
        if re.search(r"virement|preuve de paiement", lowered):
            findings.append(
                VisualFindingV2(
                    type="fausse_preuve_paiement",
                    description="Une référence à un virement ou une preuve de paiement est visible. La capture ne prouve pas l’opération.",
                    image_ids=[image_id],
                )
            )
        if re.search(r"transporteur|à distance|sans rencontre|livraison", lowered):
            findings.append(
                VisualFindingV2(
                    type="faux_vendeur_distance",
                    description="Une organisation à distance ou par transporteur est évoquée. À vérifier.",
                    image_ids=[image_id],
                )
            )
        if fields.get("urgence") or re.search(r"prix[^.]{0,40}urgent|urgent[^.]{0,40}prix", lowered):
            findings.append(
                VisualFindingV2(
                    type="prix_bas_urgence",
                    description="Un prix est associé à une pression de temps. À comparer avec le marché.",
                    image_ids=[image_id],
                )
            )
        if findings:
            return findings
        observation = self._safe_text(text)
        if observation:
            findings.append(
                VisualFindingV2(
                    type="observation_image",
                    description=f"Observation : {observation}",
                    image_ids=[image_id],
                )
            )
        return findings

    def _find_duplicates(self, paths: list[Path]) -> tuple[list[DuplicateCandidateV2], int]:
        candidates: list[DuplicateCandidateV2] = []
        checks = 0
        for path in paths:
            digest = phash(path)
            for record in self.records:
                if record.path.resolve() == path.resolve():
                    continue
                checks += 1
                distance = hamming_distance(digest, record.phash)
                if distance <= DUPLICATE_MAX_DISTANCE:
                    candidates.append(
                        DuplicateCandidateV2(
                            image_id=path.stem,
                            matched_image_id=record.image_id,
                            method="phash",
                            distance=distance,
                            listing_ids=self._listing_ids(record.image_id),
                        )
                    )
        return candidates[:8], checks

    def _listing_ids(self, image_id: str) -> list[str]:
        if self.listing_lookup is None:
            return []
        try:
            return list(dict.fromkeys(self.listing_lookup(image_id)))
        except Exception:
            return []

    @staticmethod
    def _safe_text(text: str) -> str:
        cleaned = re.sub(r"\b\d{1,3}\s*%", "information non exploitable", text)
        cleaned = re.sub(
            r"c['’]est une arnaque|est un escroc|fraude avérée|sans aucun doute",
            "verdict non retenu",
            cleaned,
            flags=re.I,
        )
        return " ".join(cleaned.split())[:180]
