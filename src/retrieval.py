"""Récupération filtrée par rôle, fusion RRF optionnelle et reranking."""

from __future__ import annotations

import json
from dataclasses import dataclass

from qdrant_client import QdrantClient
from qdrant_client.models import FieldCondition, Filter, MatchAny

from .config import Settings, get_settings
from .ingestion import COLLECTION, get_embedder, make_client

IMAGE_RRF_K = 60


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
    rerank_score: float | None = None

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


def _query_text_passages(
    question: str,
    role: str,
    settings: Settings,
    client: QdrantClient,
    embedder,
    limit: int,
) -> list[Passage]:
    vector = embedder.encode([question], show_progress_bar=False)[0]
    query_filter = Filter(
        must=[FieldCondition(key="groupes_acces_autorises", match=MatchAny(any=[role]))]
    )
    response = client.query_points(
        collection_name=COLLECTION,
        query=[float(value) for value in vector],
        query_filter=query_filter,
        limit=limit,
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


def _image_text_queries(
    question: str,
    image_queries: list[str] | None,
    settings: Settings,
    client: QdrantClient,
) -> list[str]:
    if not settings.use_image_rrf or not image_queries:
        return []
    if not settings.image_index_meta_path.exists():
        return []
    from .image_index import IMAGE_COLLECTION, get_clip_text_encoder

    if not client.collection_exists(IMAGE_COLLECTION):
        return []
    try:
        encoder = get_clip_text_encoder(settings)
        texts = [question, *[item.strip() for item in image_queries if item.strip()]]
        vectors = encoder.encode(texts, convert_to_numpy=True, show_progress_bar=False)
        found: list[str] = []
        for vector in vectors:
            response = client.query_points(
                collection_name=IMAGE_COLLECTION,
                query=[float(value) for value in vector],
                limit=3,
                with_payload=True,
            )
            for point in response.points:
                text = str((point.payload or {}).get("ocr_text", "")).strip()
                if text and text not in found:
                    found.append(text)
                if len(found) >= 3:
                    return found
        return found
    except Exception:
        return []


def rrf_merge(rankings: list[list[Passage]], k: int = IMAGE_RRF_K) -> list[Passage]:
    scores: dict[str, float] = {}
    best: dict[str, Passage] = {}
    for ranking in rankings:
        for rank, passage in enumerate(ranking, start=1):
            scores[passage.element_id] = scores.get(passage.element_id, 0.0) + 1.0 / (k + rank)
            current = best.get(passage.element_id)
            if current is None or passage.score > current.score:
                best[passage.element_id] = passage
    return sorted(
        [best[element_id] for element_id in scores],
        key=lambda passage: scores[passage.element_id],
        reverse=True,
    )


def retrieve(
    question: str,
    role: str,
    settings: Settings | None = None,
    client: QdrantClient | None = None,
    embedder=None,
    reranker=None,
    image_queries: list[str] | None = None,
) -> list[Passage]:
    settings = settings or get_settings()
    client = client or make_client(settings)
    model = embedder or get_embedder(settings)
    candidate_k = max(settings.reranker_candidate_k, settings.retrieval_top_k)

    rankings = [
        _query_text_passages(question, role, settings, client, model, candidate_k)
    ]
    for image_text in _image_text_queries(question, image_queries, settings, client):
        rankings.append(
            _query_text_passages(
                f"{question} {image_text}".strip(), role, settings, client, model, candidate_k
            )
        )

    if len(rankings) > 1:
        candidates = rrf_merge(rankings)[:candidate_k]
    else:
        candidates = rankings[0]

    if reranker is not None:
        return reranker.rerank(question, candidates, settings.retrieval_top_k)
    return candidates[: settings.retrieval_top_k]
