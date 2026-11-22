import json
import sys
import time
from dataclasses import replace
from datetime import datetime
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.config import get_settings
from src.ingestion import extract_chunks
from src.reranker import get_reranker, reranker_version
from src.retrieval import Passage

ROOT = Path(__file__).resolve().parents[1]
DATASET = ROOT / "data/reranker/dataset_v2b.json"
SPLITS = ROOT / "data/reranker/splits_v2b.json"
REPORT = ROOT / "eval/results_v2b_ranking.md"
BOOTSTRAP = 1000
BOOTSTRAP_SEED = 20261121
RESERVED_IDS = {"mod_grille_priorisation", "mod_proc_traitement_signalements"}


def ndcg_at_k(ranking: list[str], positive: str, k: int) -> float:
    if positive not in ranking[:k]:
        return 0.0
    rank = ranking.index(positive) + 1
    return 1.0 / np.log2(rank + 1)


def mrr_at_k(ranking: list[str], positive: str, k: int) -> float:
    if positive not in ranking[:k]:
        return 0.0
    return 1.0 / (ranking.index(positive) + 1)


def recall_at_k(ranking: list[str], positive: str, k: int) -> float:
    return float(positive in ranking[:k])


def bootstrap_ci(values: np.ndarray, indices: np.ndarray) -> tuple[float, float]:
    samples = values[indices].mean(axis=1)
    return tuple(float(value) for value in np.percentile(samples, [2.5, 97.5]))


def mean_ci(values: np.ndarray, indices: np.ndarray) -> tuple[float, float, float]:
    return float(values.mean()), *bootstrap_ci(values, indices)


def main() -> None:
    settings = get_settings()
    items = [item for item in json.loads(DATASET.read_text(encoding="utf-8")) if item["split"] == "test"]
    splits = json.loads(SPLITS.read_text(encoding="utf-8"))
    test_docs = set(splits["test"])

    chunks, _ = extract_chunks(settings)
    chunks = [
        chunk for chunk in chunks
        if chunk.document_id in test_docs
        and chunk.document_id not in RESERVED_IDS
        and chunk.section != "Preambule"
        and not chunk.text.startswith("Document pédagogique synthétique")
    ]

    from sentence_transformers import SentenceTransformer

    embedder = SentenceTransformer(settings.embedding_model, local_files_only=True)
    question_vectors = embedder.encode([item["question"] for item in items], batch_size=32, convert_to_numpy=True, show_progress_bar=False)
    chunk_vectors = embedder.encode([chunk.text for chunk in chunks], batch_size=32, convert_to_numpy=True, show_progress_bar=False)
    question_norms = question_vectors / np.linalg.norm(question_vectors, axis=1, keepdims=True)
    chunk_norms = chunk_vectors / np.linalg.norm(chunk_vectors, axis=1, keepdims=True)
    similarities = question_norms @ chunk_norms.T
    candidate_k = max(settings.reranker_candidate_k, settings.retrieval_top_k)

    ranked_candidates = []
    for row in similarities:
        order = np.argsort(-row)[:candidate_k]
        ranked_candidates.append([
            Passage(
                element_id=chunk.element_id,
                document_id=chunk.document_id,
                page=chunk.page,
                section=chunk.section,
                text=chunk.text,
                score=float(row[int(index)]),
                categorie=chunk.metadata.get("categorie", ""),
                type_arnaque=chunk.metadata.get("type_arnaque", "aucun"),
            )
            for index in order
            for chunk in [chunks[int(index)]]
        ])

    modes = ("none", "base", "ft")
    results = {}
    for mode in modes:
        mode_settings = replace(settings, reranker_mode=mode)
        reranker = get_reranker(mode_settings) if mode != "none" else None
        rankings = []
        latencies = []
        for item, candidates in zip(items, ranked_candidates):
            started = time.perf_counter()
            if reranker is None:
                ranking = [passage.element_id for passage in candidates]
            else:
                ranked = reranker.rerank(item["question"], candidates, len(candidates))
                ranking = [passage.element_id for passage in ranked]
            latencies.append(int((time.perf_counter() - started) * 1000))
            rankings.append(ranking)
        ndcg = np.array([ndcg_at_k(ranking, item["element_id_positif"], 5) for ranking, item in zip(rankings, items)])
        mrr = np.array([mrr_at_k(ranking, item["element_id_positif"], 10) for ranking, item in zip(rankings, items)])
        recall = np.array([recall_at_k(ranking, item["element_id_positif"], 5) for ranking, item in zip(rankings, items)])
        results[mode] = {
            "rankings": rankings,
            "ndcg": ndcg,
            "mrr": mrr,
            "recall": recall,
            "latencies": np.array(latencies),
            "version": reranker_version(mode_settings),
        }

    rng = np.random.default_rng(BOOTSTRAP_SEED)
    indices = rng.integers(0, len(items), size=(BOOTSTRAP, len(items)))
    for result in results.values():
        result["ci"] = {
            "ndcg": mean_ci(result["ndcg"], indices),
            "mrr": mean_ci(result["mrr"], indices),
            "recall": mean_ci(result["recall"], indices),
        }

    lines = [
        "# Résultats V2B — comparaison du reranker",
        "",
        f"- Généré le : {datetime.now().strftime('%Y-%m-%d %H:%M')}",
        f"- Questions de test : {len(items)} sur {len(test_docs)} documents : {', '.join(sorted(test_docs))}.",
        f"- Candidats BGE-M3 avant rerank : {candidate_k} par question.",
        f"- Embeddings : `{settings.embedding_model}` ; launch bootstrap : {BOOTSTRAP} rééchantillonnages, graine {BOOTSTRAP_SEED}.",
        "",
        "| Mode | Version | nDCG@5 IC 95 % | MRR@10 IC 95 % | Recall@5 IC 95 % | Latence médiane |",
        "|---|---|---|---|---|---:|",
    ]
    for mode in modes:
        result = results[mode]
        ndcg = result["ci"]["ndcg"]
        mrr = result["ci"]["mrr"]
        recall = result["ci"]["recall"]
        latency = float(np.median(result["latencies"]))
        lines.append(
            f"| {mode} | `{result['version']}` | {ndcg[0]:.3f} [{ndcg[1]:.3f}, {ndcg[2]:.3f}] | "
            f"{mrr[0]:.3f} [{mrr[1]:.3f}, {mrr[2]:.3f}] | {recall[0]:.3f} [{recall[1]:.3f}, {recall[2]:.3f}] | {latency:.0f} ms |"
        )

    lines.extend(["", "## Comparaison appariée", ""])
    for mode in ("base", "ft"):
        diff = results[mode]["ndcg"] - results["none"]["ndcg"]
        lower, upper = bootstrap_ci(diff, indices)
        verdict = "amélioration non distinguée du bruit" if lower <= 0 <= upper else "différence observée hors zéro"
        lines.append(f"- {mode} − none, nDCG@5 : {float(diff.mean()):+.3f} IC 95 % [{lower:+.3f}, {upper:+.3f}] ; {verdict}.")
    diff = results["ft"]["ndcg"] - results["base"]["ndcg"]
    lower, upper = bootstrap_ci(diff, indices)
    verdict = "amélioration non distinguée du bruit" if lower <= 0 <= upper else "différence observée hors zéro"
    lines.append(f"- ft − base, nDCG@5 : {float(diff.mean()):+.3f} IC 95 % [{lower:+.3f}, {upper:+.3f}] ; {verdict}.")

    lines.extend(
        [
            "",
            "## Limites",
            "",
            "- Le jeu de test sert uniquement à la comparaison finale : aucun seuil, prompt ou exemple n’a été ajusté après lecture de ces résultats.",
            "- Une seule pertinence binaire par question : la position du passage positif est mesurée, pas la qualité rédactionnelle de la réponse finale.",
            "- Les latences sont mesurées sur CPU local et ne sont pas une garantie de production.",
            "- Le nombre d’exemples vérifiés par un humain reste 0 tant que `data/reranker/review_sample.md` n’a pas été relu.",
            "",
        ]
    )
    REPORT.parent.mkdir(parents=True, exist_ok=True)
    REPORT.write_text("\n".join(lines), encoding="utf-8")
    print(f"Rapport écrit : {REPORT}")


if __name__ == "__main__":
    main()
