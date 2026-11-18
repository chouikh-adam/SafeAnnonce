from dataclasses import replace

from qdrant_client import QdrantClient
from qdrant_client.models import Distance, VectorParams

from src.backend import FakeBackend
from src.ingestion import COLLECTION, VECTOR_SIZE
from src.rag import RAGService
from conftest import HashEmbedder


def test_abstention_when_no_source(settings):
    settings = replace(settings, min_retrieval_score=0.3)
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
    result = service.answer("Quelle est la recette secrète du chef fictif pour ce plat imaginaire ?", settings.api_key_user)
    assert result.answer.status == "abstained"
    assert result.answer.citations == []
    assert result.model_calls == 0
