from __future__ import annotations

import hashlib
import threading
from dataclasses import dataclass, replace

from .config import Settings
from .retrieval import Passage

_MODULES: dict[tuple[str, int], object] = {}
_LOCK = threading.Lock()


def reranker_model_name(settings: Settings) -> str:
    if settings.reranker_mode == "ft":
        return str(settings.reranker_ft_path)
    return settings.reranker_base_model


def reranker_version(settings: Settings) -> str:
    if settings.reranker_mode == "none":
        return "none"
    raw = f"{settings.reranker_mode}:{reranker_model_name(settings)}:{settings.reranker_max_length}"
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:12]


@dataclass
class CrossEncoderReranker:
    model: object
    version: str
    mode: str

    def rerank(self, question: str, passages: list[Passage], top_n: int) -> list[Passage]:
        if not passages:
            return []
        pairs = [(question, passage.text) for passage in passages]
        scores = self.model.predict(
            pairs,
            batch_size=self._batch_size,
            convert_to_numpy=True,
            show_progress_bar=False,
        )
        scored = [
            replace(passage, rerank_score=float(score))
            for passage, score in zip(passages, scores)
        ]
        return sorted(scored, key=lambda item: item.rerank_score, reverse=True)[:top_n]


class Reranker(CrossEncoderReranker):
    def __init__(self, settings: Settings, model: object | None = None) -> None:
        from sentence_transformers import CrossEncoder

        name = reranker_model_name(settings)
        loaded = model or CrossEncoder(name, max_length=settings.reranker_max_length)
        super().__init__(
            model=loaded,
            version=reranker_version(settings),
            mode=settings.reranker_mode,
        )
        self._batch_size = settings.reranker_batch_size


def get_reranker(settings: Settings):
    if settings.reranker_mode not in ("base", "ft"):
        return None
    name = reranker_model_name(settings)
    key = (name, settings.reranker_max_length)
    with _LOCK:
        if key not in _MODULES:
            _MODULES[key] = Reranker(settings)
        return _MODULES[key]
