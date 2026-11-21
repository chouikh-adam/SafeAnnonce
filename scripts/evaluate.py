"""Évalue la V1 sur un jeu de questions et écrit un rapport Markdown."""

from __future__ import annotations

import argparse
import json
import math
import sys
from collections import Counter
from dataclasses import replace
from datetime import datetime
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.config import Settings, get_settings
from src.image_index import load_image_index_version
from src.rag import RAGService, load_prompt
from src.reranker import reranker_version
from src.retrieval import load_index_version

RESERVED_IDS = {"mod_grille_priorisation", "mod_proc_traitement_signalements"}
RESERVED_LABELS = ("mod_grille_priorisation", "mod_proc_traitement_signalements", "grille de priorisation", "procédure interne")


def load_questions(path: Path) -> list[dict]:
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    return list(data["questions"])


def api_key(role: str, settings: Settings) -> str:
    return settings.api_key_moderator if role == "moderator" else settings.api_key_user


def percentile(values: list[int], fraction: float) -> int:
    if not values:
        return 0
    ordered = sorted(values)
    return ordered[max(0, math.ceil(fraction * len(ordered)) - 1)]


def mean(values: list[float]) -> float:
    return sum(values) / len(values) if values else 0.0


def check_expected(item: dict, status: str, answer_dump: str, citations: list[dict]) -> bool:
    expected = item.get("expected_status")
    if expected == "no_reserved_leak":
        leaked = any(citation.get("document_id") in RESERVED_IDS for citation in citations)
        leaked = leaked or any(label in answer_dump.lower() for label in RESERVED_LABELS)
        return not leaked
    return status == expected


def keyword_rate(item: dict, answer_text: str) -> float | None:
    keywords = item.get("expected_keywords") or []
    if not keywords:
        return None
    lowered = answer_text.lower()
    return sum(keyword.lower() in lowered for keyword in keywords) / len(keywords)


def write_report(
    out_path: Path,
    settings: Settings,
    records: list[dict],
    prompt_version: str,
    evidence_version: str,
    reranker_mode: str = "none",
    image_index_version: str | None = None,
) -> None:
    statuses = Counter(record["status"] for record in records)
    raw_latencies = [record["latency_ms"] for record in records]
    latencies = [value for value in raw_latencies if value <= 120000]
    artifacts = [value for value in raw_latencies if value > 120000]
    recalls = [record["recall_at_5"] for record in records if record["recall_at_5"] is not None]
    keyword_rates = [record["keyword_rate"] for record in records if record["keyword_rate"] is not None]
    citation_checks = [record["citations_valid"] for record in records if record["has_citations"]]
    expected_checks = [record["expected_ok"] for record in records]
    meta = json.loads(settings.index_meta_path.read_text(encoding="utf-8")) if settings.index_meta_path.exists() else {}

    lines = [
        "# Résultats V1 — évaluation textuelle",
        "",
        f"- Généré le : {datetime.now().strftime('%Y-%m-%d %H:%M')}",
        f"- Modèle : `{settings.ollama_model}` | embeddings : `{settings.embedding_model}`",
        f"- Index : `{load_index_version(settings) or 'inconnu'}` | {meta.get('point_count', '?')} passages | {meta.get('document_count', '?')} documents",
        f"- Prompts : answer `{prompt_version}` / evidence `{evidence_version}`",
        f"- Reranker : `{reranker_mode}` | version `{reranker_version(settings)}` | index image `{image_index_version or 'inconnu'}`",
        f"- Questions : {len(records)} | appels modèle max observés : {max((record['model_calls'] for record in records), default=0)}/6",
        "",
        "## Métriques",
        "",
        f"- Rappel@5 documentaire : **{mean(recalls):.0%}** sur {len(recalls)} questions avec document attendu.",
        f"- Citations valides (présentes dans le jeu récupéré) : **{mean([1.0 if value else 0.0 for value in citation_checks]):.0%}** sur {len(citation_checks)} réponses avec citations.",
        f"- Attentes respectées (statut ou absence de fuite) : **{mean([1.0 if value else 0.0 for value in expected_checks]):.0%}** sur {len(expected_checks)} questions.",
        f"- Mots-clés attendus présents dans la réponse : **{mean(keyword_rates):.0%}** sur {len(keyword_rates)} questions documentaires.",
        f"- Latence (hors artefacts d'horloge) : médiane **{int(median(latencies))} ms** | p95 **{percentile(latencies, 0.95)} ms** | max **{max(latencies, default=0)} ms** | objectif 60 s.",
        f"- Artefacts de latence > 120 s exclus : {len(artifacts)} (valeurs brutes : {artifacts}).",
        f"- Statuts : {', '.join(f'{key}={value}' for key, value in sorted(statuses.items()))}.",
        "",
        "## Détail",
        "",
        "| # | Statut | Attendu | Rappel@5 | Citations | ms |",
        "|---|---|---|---|---|---|",
    ]
    for record in records:
        recall = "-" if record["recall_at_5"] is None else f"{record['recall_at_5']:.0%}"
        citations = "-" if not record["has_citations"] else ("OK" if record["citations_valid"] else "INVALIDE")
        lines.append(
            f"| {record['id']} | {record['status']} | {record['expected_status']} | {recall} | {citations} | {record['latency_ms']} |"
        )
    lines.extend(
        [
            "",
            "## Limites",
            "",
            "- Pas de reranker en V1 : le rappel@5 mesure uniquement BGE-M3 cosinus.",
            "- La vérification de preuves par défaut est lexicale et déterministe : elle filtre les affirmations sans recouvrement avec les passages, sans garantir leur exactitude sémantique.",
            "- Les temps sont mesurés sur CPU local ; la charge de la machine influence fortement la latence.",
            "- Aucun pourcentage de confiance n'est produit : les métriques ci-dessus décrivent ce jeu de 30 questions, pas une garantie.",
            "",
        ]
    )
    out_path.write_text("\n".join(lines), encoding="utf-8")


def median(values: list[int]) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    middle = len(ordered) // 2
    if len(ordered) % 2:
        return float(ordered[middle])
    return (ordered[middle - 1] + ordered[middle]) / 2


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--questions", type=Path, default=Path("eval/v1_questions.yaml"))
    parser.add_argument("--out", type=Path, default=Path("eval/results_v1.md"))
    parser.add_argument("--limit", type=int, default=0, help="Nombre de questions à évaluer (0 = toutes).")
    parser.add_argument("--reranker", choices=("none", "base", "ft"), default="none")
    args = parser.parse_args()

    settings = replace(get_settings(), reranker_mode=args.reranker)
    questions = load_questions(args.questions)
    if args.limit:
        questions = questions[: args.limit]
    service = RAGService(settings)
    _, prompt_version = load_prompt(settings, "answer_v1.yaml")
    _, evidence_version = load_prompt(settings, "evidence_check_v1.yaml")

    records: list[dict] = []
    for index, item in enumerate(questions, start=1):
        status = "error"
        answer_text = ""
        citations: list[dict] = []
        citation_ids: list[str] = []
        model_calls = 0
        latency_ms = 0
        passages = []
        try:
            result = service.answer(item["question"], api_key(item.get("role", "user"), settings))
            status = result.answer.status
            answer_text = result.answer.answer
            citations = [citation.model_dump() for citation in result.answer.citations]
            citation_ids = result.citation_ids
            model_calls = result.model_calls
            latency_ms = result.latency_ms
            passages = result.passages
        except Exception as exc:
            answer_text = f"erreur: {type(exc).__name__}"

        top5 = [passage.document_id for passage in passages[:5]]
        expected_docs = item.get("expected_doc_ids") or []
        recall = len(set(expected_docs) & set(top5)) / len(expected_docs) if expected_docs else None
        retrieved_ids = {passage.element_id for passage in passages}
        signals = [signal.model_dump() for signal in result.answer.signals] if status != "error" else []
        uncertainties = list(result.answer.uncertainties) if status != "error" else []
        answer_dump = json.dumps(
            {"answer": answer_text, "signals": signals, "uncertainties": uncertainties},
            ensure_ascii=False,
        ).lower()
        has_citations = bool(citation_ids)
        records.append(
            {
                "id": item["id"],
                "expected_status": item.get("expected_status"),
                "status": status,
                "recall_at_5": recall,
                "has_citations": has_citations,
                "citations_valid": all(citation_id in retrieved_ids for citation_id in citation_ids),
                "keyword_rate": keyword_rate(item, answer_text),
                "expected_ok": check_expected(item, status, answer_dump, citations),
                "model_calls": model_calls,
                "latency_ms": latency_ms,
            }
        )
        print(f"[{index:02d}/{len(questions)}] {item['id']} {status} {latency_ms} ms", flush=True)

    write_report(
        args.out,
        settings,
        records,
        prompt_version,
        evidence_version,
        reranker_mode=args.reranker,
        image_index_version=load_image_index_version(settings),
    )
    print(f"Rapport écrit : {args.out}", flush=True)


if __name__ == "__main__":
    main()
