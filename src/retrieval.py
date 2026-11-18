"""Récupération filtrée par rôle, avec revérification après recherche."""

from __future__ import annotations

import json
from dataclasses import dataclass

from qdrant_client import QdrantClient
from qdrant_client.models import FieldCondition, Filter, MatchAny

from .config import Settings, get_settings
from .ingestion import COLLECTION, get_embedder, make_client


@dataclass(frozen=True)
class Passage:
    element_id: str
    document_id: str
    page: int
    section: str
    text: str
    score: float
    categorie: str = ""
    type_arnaque: str = "aucun"

    @property
    def excerpt(self) -> str:
        return self.text[:220] + ("…" if len(self.text) > 220 else "")

    @property
    def brief(self) -> str:
        return self.text[:180] + ("…" if len(self.text) > 180 else "")

    def as_payload_dict(self) -> dict:
        return {
            "element_id": self.element_id,
            "document_id": self.document_id,
            "page": self.page,
            "section": self.section,
            "text": self.text,
        }


def load_index_version(settings: Settings | None = None) -> str | None:
    settings = settings or get_settings()
    if not settings.index_meta_path.exists():
        return None
    return json.loads(settings.index_meta_path.read_text(encoding="utf-8")).get("index_version")


def retrieve(
    question: str,
    role: str,
    settings: Settings | None = None,
    client: QdrantClient | None = None,
    embedder=None,
) -> list[Passage]:
    settings = settings or get_settings()
    client = client or make_client(settings)
    model = embedder or get_embedder(settings)
    vector = model.encode([question], show_progress_bar=False)[0]

    query_filter = Filter(
        must=[FieldCondition(key="groupes_acces_autorises", match=MatchAny(any=[role]))]
    )
    response = client.query_points(
        collection_name=COLLECTION,
        query=[float(value) for value in vector],
        query_filter=query_filter,
        limit=settings.retrieval_top_k,
        with_payload=True,
    )

    passages: list[Passage] = []
    for point in response.points:
        payload = point.payload or {}
        groups = payload.get("groupes_acces_autorises", [])
        if role not in groups:
            continue
        passages.append(
            Passage(
                element_id=payload["element_id"],
                document_id=payload["document_id"],
                page=int(payload["page"]),
                section=payload.get("section", ""),
                text=payload["text"],
                score=float(point.score),
                categorie=payload.get("categorie", ""),
                type_arnaque=payload.get("type_arnaque", "aucun"),
            )
        )
    return passages
