from dataclasses import replace

from qdrant_client import QdrantClient
from qdrant_client.models import Distance, VectorParams

from src.backend import FakeBackend
from src.ingestion import COLLECTION, VECTOR_SIZE
from src.rag import RAGService
from src.retrieval import retrieve
from conftest import HashEmbedder, answer_json, make_service


def test_abstention_when_no_source(settings):
    settings = replace(settings, min_retrieval_score=0.45)
    client = QdrantClient(":memory:")
    client.create_collection(
        COLLECTION,
        vectors_config=VectorParams(size=VECTOR_SIZE, distance=Distance.COSINE),
    )
    service = RAGService(
        settings=settings,
        backend=FakeBackend([]),
        client=client,
        embedder=HashEmbedder(),
        enable_logging=False,
    )
    result = service.answer("Quel est le prix de la recette secrète du chef fictif ?", settings.api_key_user)
    assert result.answer.status == "abstained"
    assert result.answer.citations == []
    assert result.model_calls == 0


def test_out_of_corpus_claim_is_not_supported_by_generic_passages(indexed):
    settings, client, embedder = indexed
    question = "Quel est le cours actuel de l'action fictive ExampleCorp ?"
    passage = retrieve(question, "user", settings, client, embedder)[0]
    claim = "Le cours actuel de l'action fictive ExampleCorp n'est pas disponible dans les données fournies."
    service = make_service(indexed, [answer_json(claim, passage.element_id)])
    result = service.answer(question, settings.api_key_user)
    assert result.answer.status == "abstained"
    assert result.answer.citations == []


def test_default_retrieval_threshold_is_conservative():
    from src.config import get_settings

    assert get_settings().min_retrieval_score >= 0.45
