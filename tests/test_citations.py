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
