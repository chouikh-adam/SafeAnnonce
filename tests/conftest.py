import hashlib
import math
import os
import re
from dataclasses import replace

import pytest
from qdrant_client import QdrantClient
from qdrant_client.models import Distance, VectorParams

os.environ.setdefault("API_KEY_USER", "test-api-key-user")
os.environ.setdefault("API_KEY_MODERATOR", "test-api-key-moderator")
os.environ.setdefault("MCP_IDENTITY_SECRET", "test-identity-secret")
os.environ.setdefault("MCP_APPROVAL_SECRET", "test-approval-secret")

from src.backend import FakeBackend
from src.config import get_settings
from src.ingestion import COLLECTION, VECTOR_SIZE, build_index
from src.rag import RAGService
from src.retrieval import retrieve

RESERVED = {"mod_grille_priorisation", "mod_proc_traitement_signalements"}


class HashEmbedder:
    """Embedding déterministe et rapide pour les tests (aucun modèle chargé)."""

    def encode(self, texts, **kwargs):
        vectors = []
        for text in texts:
            vector = [0.0] * VECTOR_SIZE
            for token in re.findall(r"\w+", text.lower(), flags=re.UNICODE):
                vector[int.from_bytes(hashlib.sha256(token.encode("utf-8")).digest()[:2], "big") % VECTOR_SIZE] += 1.0
            norm = math.sqrt(sum(value * value for value in vector)) or 1.0
            vectors.append([value / norm for value in vector])
        return vectors


@pytest.fixture
def settings(tmp_path):
    return replace(
        get_settings(),
        qdrant_path=tmp_path / "qdrant",
        index_meta_path=tmp_path / "index_meta.json",
        log_path=tmp_path / "runs.jsonl",
        min_retrieval_score=0.0,
    )


@pytest.fixture
def indexed(settings):
    client = QdrantClient(":memory:")
    embedder = HashEmbedder()
    build_index(settings, embedder=embedder, client=client)
    return settings, client, embedder


def make_service(indexed, responses):
    settings, client, embedder = indexed
    return RAGService(
        settings=settings,
        backend=FakeBackend(responses),
        client=client,
        embedder=embedder,
        enable_logging=False,
    )


def answer_json(text, element_id):
    import json

    return json.dumps(
        {
            "status": "answered",
            "claims": [{"text": text, "citation_ids": [element_id]}],
            "uncertainties": [],
            "clarification_question": None,
        },
        ensure_ascii=False,
    )


def evidence_json(verdict="SUPPORTED"):
    import json

    return json.dumps({"verdicts": [{"claim_index": 0, "verdict": verdict}]})


def first_public_passage(indexed):
    settings, client, embedder = indexed
    passages = retrieve("Un acompte est demandé avant la visite de la voiture.", "user", settings, client, embedder)
    return passages[0]
