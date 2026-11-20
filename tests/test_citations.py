import json

from conftest import RESERVED, answer_json, evidence_json, first_public_passage, make_service
from src.retrieval import retrieve


def test_all_citations_are_retrieved_and_accessible(indexed):
    settings, client, embedder = indexed
    question = "Un vendeur demande un acompte avant la visite de la voiture, que faire ?"
    passage = first_public_passage(indexed)
    service = make_service(indexed, [answer_json("Un acompte avant visite est un signal de risque.", passage.element_id), evidence_json()])
    result = service.answer(question, settings.api_key_user)

    retrieved_ids = {item.element_id for item in retrieve(question, "user", settings, client, embedder)}
    assert result.answer.status == "answered"
    assert result.answer.citations
    for citation in result.answer.citations:
        assert citation.element_id in retrieved_ids
        assert citation.document_id not in RESERVED
        assert citation.page >= 1
        assert citation.excerpt


def test_placeholder_citation_is_replaced_by_retrieved_passage(indexed):
    settings, client, embedder = indexed
    question = "Un acompte avant visite est-il un signal de risque pour cette voiture ?"
    expected_id = retrieve(question, "user", settings, client, embedder)[0].element_id
    service = make_service(
        indexed,
        [
            answer_json("Un acompte avant visite est un signal de risque.", "ev_xxxxxxxxxx"),
            evidence_json(),
        ],
    )
    result = service.answer(question, settings.api_key_user)
    assert result.answer.status == "answered"
    assert [citation.element_id for citation in result.answer.citations] == [expected_id]
    assert any("remplacé" in item for item in result.answer.uncertainties)


def test_unsupported_claim_is_dropped(indexed):
    settings, _, _ = indexed
    passage = first_public_passage(indexed)
    service = make_service(
        indexed,
        [answer_json("Le vendeur cultive des cerises sur Mars.", passage.element_id)],
    )
    result = service.answer("Un acompte avant visite est-il un signal de risque pour cette voiture ?", settings.api_key_user)
    assert result.answer.status == "abstained"
    assert result.answer.citations == []


def test_malformed_claim_shape_is_repaired(indexed):
    settings, _, _ = indexed
    passage = first_public_passage(indexed)
    raw = json.dumps(
        {
            "status": "answered",
            "claims": [
                {"text": "Un acompte avant visite mérite vérification."},
                {"citation_ids": [passage.element_id]},
            ],
            "uncertainties": [],
            "clarification_question": None,
        },
        ensure_ascii=False,
    )
    service = make_service(indexed, [raw])
    result = service.answer("Un acompte avant visite est-il un signal de risque pour cette voiture ?", settings.api_key_user)
    assert result.answer.status == "answered"
    assert passage.element_id in [citation.element_id for citation in result.answer.citations]


def test_truncated_answer_is_repaired(indexed):
    settings, _, _ = indexed
    passage = first_public_passage(indexed)
    claim = "Un acompte avant visite est un signal de risque."
    truncated = (
        '{"status":"answered","claims":[{"text":"'
        + claim
        + '","citation_ids":["'
        + passage.element_id
        + '"]}],"uncertainties":[],"clarification_question":null'
    )
    service = make_service(indexed, [truncated, answer_json(claim, passage.element_id)])
    result = service.answer("Un acompte avant visite est-il un signal de risque pour cette voiture ?", settings.api_key_user)
    assert result.answer.status == "answered"
    assert result.model_calls == 2
    assert passage.element_id in [citation.element_id for citation in result.answer.citations]
