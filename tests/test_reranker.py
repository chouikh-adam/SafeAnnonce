import json
from dataclasses import replace

from src.backend import FakeBackend
from src.rag import RAGService
from src.retrieval import Passage, retrieve, rrf_merge


def answer_json(text: str, element_id: str) -> str:
    return json.dumps(
        {"status": "answered", "claims": [{"text": text, "citation_ids": [element_id]}], "uncertainties": []},
        ensure_ascii=False,
    )


def evidence_json() -> str:
    return json.dumps({"verdicts": [{"claim_index": 0, "verdict": "SUPPORTED"}]})


class FakeReranker:
    version = "fake-reranker-v1"
    mode = "ft"

    def rerank(self, question, passages, top_n):
        scored = []
        for index, passage in enumerate(passages):
            scored.append(replace(passage, rerank_score=float(len(passages) - index)))
        return sorted(scored, key=lambda item: item.rerank_score, reverse=True)[:top_n]


def make_passage(element_id: str, score: float) -> Passage:
    return Passage(
        element_id=element_id,
        document_id="doc",
        page=1,
        section="Section",
        text="Texte",
        score=score,
    )


def test_rrf_merge_combines_rankings_without_duplicates():
    left = [make_passage("a", 0.9), make_passage("b", 0.8)]
    right = [make_passage("b", 0.95), make_passage("c", 0.7)]
    merged = rrf_merge([left, right], k=0)
    ids = [passage.element_id for passage in merged]
    assert ids[:2] == ["b", "a"]
    assert len(ids) == 3
    assert merged[0].score == 0.95


def test_retrieve_uses_injected_reranker(indexed):
    settings, client, embedder = indexed
    settings = replace(settings, retrieval_top_k=3, reranker_candidate_k=20)
    passages = retrieve(
        "Un acompte est demandé avant la visite de la voiture.",
        "user",
        settings,
        client,
        embedder,
        reranker=FakeReranker(),
    )
    assert len(passages) == 3
    assert all(passage.rerank_score is not None for passage in passages)
    assert [passage.rerank_score for passage in passages] == sorted(
        [passage.rerank_score for passage in passages], reverse=True
    )


def test_log_records_reranker_and_image_versions(indexed):
    settings, client, embedder = indexed
    settings = replace(settings, reranker_mode="ft")
    passage = retrieve("Un acompte est demandé avant la visite.", "user", settings, client, embedder)[0]
    service = RAGService(
        settings=settings,
        backend=FakeBackend([answer_json("Un acompte est un signal.", passage.element_id), evidence_json()]),
        client=client,
        embedder=embedder,
        enable_logging=True,
        reranker=FakeReranker(),
    )
    service.answer("Un acompte est demandé avant la visite.", settings.api_key_user)
    record = json.loads(settings.log_path.read_text(encoding="utf-8").splitlines()[-1])
    assert record["reranker_mode"] == "ft"
    assert record["reranker_version"] == "fake-reranker-v1"
    assert "image_index_version" in record
