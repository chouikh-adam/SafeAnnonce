from dataclasses import replace
from pathlib import Path

import pytest
from pydantic import ValidationError

from conftest import answer_json, evidence_json, first_public_passage, make_service
from src.backend import BudgetExceeded, CallCounter
from src.config import get_settings
from src.image_index import load_image_records
from src.models_v2 import AnswerV2, PipelineTraceV2
from src.multimodal import MAX_IMAGE_BYTES, MultimodalService, validate_image_paths
from src.ocr import analyze_image, should_use_vlm
from src.visual_backend import FakeVisualBackend


def _image(name: str) -> Path:
    return get_settings().image_dir / name


def test_ocr_extracts_price_and_advance():
    result = analyze_image(_image("conversation_acompte.jpg"))
    assert result.fields.get("montant") == "300"
    assert "visite" in result.text.lower()


def test_should_use_vlm_is_selective():
    capture = analyze_image(_image("capture_voiture_prix.jpg"))
    photo = analyze_image(_image("photo_compteur.jpg"))
    assert should_use_vlm("capture_annonce", capture) is False
    assert should_use_vlm("photo_objet", photo) is True


def test_answer_v2_rejects_invented_confidence_and_verdict():
    trace = PipelineTraceV2(ocr_ms=10, vlm_calls=0, vlm_ms=0, duplicate_checks=0)
    with pytest.raises(ValidationError):
        AnswerV2(status="answered", answer="Risque de 90 %.", trace=trace)
    with pytest.raises(ValidationError):
        AnswerV2(status="answered", answer="C'est une arnaque.", trace=trace)


def test_shared_counter_blocks_extra_model_calls():
    counter = CallCounter(2)
    counter.consume()
    counter.consume()
    with pytest.raises(BudgetExceeded):
        counter.consume()


def test_multimodal_uses_ocr_without_vlm(indexed):
    passage = first_public_passage(indexed)
    rag = make_service(indexed, [answer_json(passage.brief, passage.element_id), evidence_json()])
    visual = FakeVisualBackend()
    service = MultimodalService(
        settings=indexed[0],
        rag_service=rag,
        visual_backend=visual,
        image_records=load_image_records(indexed[0]),
    )
    result = service.answer(
        "Quels signaux de risque pour cette annonce de voiture ?",
        [_image("capture_voiture_prix.jpg")],
        next(iter(indexed[0].api_keys)),
    )
    assert result.trace.vlm_calls == 0
    assert visual.paths == []
    assert result.image_extractions[0].source == "ocr"
    assert any(item.matched_image_id == "duplicate_capture_voiture" for item in result.duplicate_candidates)
    assert "%" not in result.answer


def test_multimodal_calls_vlm_at_most_once(indexed):
    passage = first_public_passage(indexed)
    rag = make_service(indexed, [answer_json(passage.brief, passage.element_id), evidence_json()])
    visual = FakeVisualBackend(["Compteur lisible : 123456 km."])
    service = MultimodalService(
        settings=indexed[0],
        rag_service=rag,
        visual_backend=visual,
        image_records=load_image_records(indexed[0]),
    )
    result = service.answer(
        "Que montre la photo du compteur ?",
        [_image("photo_compteur.jpg"), _image("photo_voiture.jpg")],
        next(iter(indexed[0].api_keys)),
    )
    assert result.trace.vlm_calls == 1
    assert len(visual.paths) == 1
    assert any("un seul appel VLM" in item for item in result.uncertainties)


def test_blurry_image_requests_clarification(indexed):
    passage = first_public_passage(indexed)
    rag = make_service(indexed, [answer_json(passage.brief, passage.element_id), evidence_json()])
    visual = FakeVisualBackend(["Je ne peux pas voir la photo, elle est illisible."])
    service = MultimodalService(
        settings=indexed[0],
        rag_service=rag,
        visual_backend=visual,
        image_records=load_image_records(indexed[0]),
    )
    result = service.answer(
        "Que montre cette capture ?",
        [_image("floue_photo_objet.jpg")],
        next(iter(indexed[0].api_keys)),
    )

    assert result.status == "needs_clarification"
    assert result.clarification_question
    assert result.trace.vlm_calls == 1


def test_duplicate_candidate_carries_listing_ids(indexed):
    passage = first_public_passage(indexed)
    rag = make_service(indexed, [answer_json(passage.brief, passage.element_id), evidence_json()])
    service = MultimodalService(
        settings=indexed[0],
        rag_service=rag,
        visual_backend=FakeVisualBackend(),
        image_records=load_image_records(indexed[0]),
        listing_lookup=lambda image_id: ["listing_001"] if image_id == "duplicate_capture_voiture" else [],
    )
    result = service.answer(
        "Quels signaux pour cette annonce de voiture ?",
        [_image("capture_voiture_prix.jpg")],
        next(iter(indexed[0].api_keys)),
    )

    assert any(
        item.matched_image_id == "duplicate_capture_voiture" and item.listing_ids == ["listing_001"]
        for item in result.duplicate_candidates
    )
    assert all(
        signal.origin in {"documentaire", "observation_visuelle", "hypothese_non_confirmee"}
        for signal in result.signals
    )


def test_image_validation_rejects_unauthorized_type_and_size(tmp_path):
    settings = replace(get_settings(), image_dir=tmp_path)
    bad = tmp_path / "capture.txt"
    bad.write_text("pas une image", encoding="utf-8")
    with pytest.raises(ValueError):
        validate_image_paths([str(bad)], settings)

    big = tmp_path / "capture.jpg"
    big.write_bytes(b"0" * (MAX_IMAGE_BYTES + 1))
    with pytest.raises(ValueError):
        validate_image_paths([str(big)], settings)

    outside = Path(settings.image_dir).parent / "hors_dossier.jpg"
    outside.write_bytes(b"0")
    with pytest.raises(ValueError):
        validate_image_paths([str(outside)], settings)
