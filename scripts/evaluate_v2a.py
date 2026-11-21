"""Évalue le pipeline V2A avec texte réel et backend visuel factice."""

from __future__ import annotations

import argparse
import math
import sys
import time
from collections import Counter
from datetime import datetime
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.config import get_settings
from src.multimodal import MultimodalService
from src.rag import load_prompt
from src.visual_backend import BudgetedVisualBackend, FakeVisualBackend

RESERVED = {"mod_grille_priorisation", "mod_proc_traitement_signalements"}


def median(values: list[int]) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    middle = len(ordered) // 2
    if len(ordered) % 2:
        return float(ordered[middle])
    return (ordered[middle - 1] + ordered[middle]) / 2


def percentile(values: list[int], fraction: float) -> int:
    if not values:
        return 0
    ordered = sorted(values)
    return ordered[max(0, math.ceil(fraction * len(ordered)) - 1)]


def load_questions(path: Path) -> list[dict]:
    return list(yaml.safe_load(path.read_text(encoding="utf-8"))["questions"])


def visual_response(name: str) -> str:
    responses = {
        "photo_compteur.jpg": "Compteur lisible : 123456 km.",
        "photo_voiture.jpg": "Voiture violette sans texte lisible.",
        "photo_appartement.jpg": "Appartement avec porte et escaliers, aucun texte lisible.",
    }
    return responses.get(name, "Observation courte sans texte lisible.")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--questions", type=Path, default=Path("eval/v2a_questions.yaml"))
    parser.add_argument("--out", type=Path, default=Path("eval/results_v2a.md"))
    parser.add_argument("--limit", type=int, default=0)
    args = parser.parse_args()

    settings = get_settings()
    questions = load_questions(args.questions)
    if args.limit:
        questions = questions[: args.limit]
    _, answer_version = load_prompt(settings, "answer_v1.yaml")
    _, evidence_version = load_prompt(settings, "evidence_check_v1.yaml")
    _, visual_version = load_prompt(settings, "visual_analysis_v1.yaml")
    api_key = settings.api_key_user
    service = MultimodalService(settings=settings)
    records: list[dict] = []

    for index, item in enumerate(questions, start=1):
        started = time.perf_counter()
        try:
            paths = [settings.image_dir / name for name in item["images"]]
            backend = FakeVisualBackend([visual_response(path.name) for path in paths])
            service.counter.calls = 0
            service.visual_backend = BudgetedVisualBackend(backend, service.counter)
            result = service.answer(item["question"], paths, api_key)
            model_calls = service.counter.calls
            latency_ms = int((time.perf_counter() - started) * 1000)
            types = {finding.type for finding in result.visual_findings}
            duplicates = {candidate.matched_image_id for candidate in result.duplicate_candidates}
            expected_types = set(item.get("expected_visual_types", []))
            expected_duplicates = set(item.get("expected_duplicate_ids", []))
            expected_ok = expected_types <= types and expected_duplicates <= duplicates
            haystack = f"{result.answer} {' '.join(extraction.text for extraction in result.image_extractions)}".lower()
            keywords = item.get("expected_keywords", [])
            keyword_rate = sum(word.lower() in haystack for word in keywords) / len(keywords) if keywords else None
            citations_valid = all(
                citation.document_id not in RESERVED and citation.element_id and citation.page >= 1
                for citation in result.citations
            )
            records.append(
                {
                    "id": item["id"],
                    "status": result.status,
                    "expected_status": item.get("expected_status"),
                    "expected_ok": expected_ok,
                    "visual_types": sorted(types),
                    "duplicates": sorted(duplicates),
                    "keyword_rate": keyword_rate,
                    "citations_valid": citations_valid,
                    "vlm_calls": result.trace.vlm_calls,
                    "model_calls": model_calls,
                    "latency_ms": latency_ms,
                    "ocr_ms": result.trace.ocr_ms,
                    "vlm_ms": result.trace.vlm_ms,
                }
            )
        except Exception as exc:
            records.append(
                {
                    "id": item["id"],
                    "status": f"error:{type(exc).__name__}",
                    "error": str(exc),
                    "expected_status": item.get("expected_status"),
                    "expected_ok": False,
                    "visual_types": [],
                    "duplicates": [],
                    "keyword_rate": None,
                    "citations_valid": False,
                    "vlm_calls": 0,
                    "model_calls": 0,
                    "latency_ms": int((time.perf_counter() - started) * 1000),
                    "ocr_ms": 0,
                    "vlm_ms": 0,
                }
            )
        print(f"[{index:02d}/{len(questions)}] {item['id']} {records[-1]['status']}", flush=True)

    status_ok = [item["status"] == item["expected_status"] for item in records]
    visual_ok = [item["expected_ok"] for item in records]
    keywords = [item["keyword_rate"] for item in records if item["keyword_rate"] is not None]
    latencies = [item["latency_ms"] for item in records]
    statuses = Counter(item["status"] for item in records)
    lines = [
        "# Résultats V2A — multimodal local",
        "",
        f"- Généré le : {datetime.now().strftime('%Y-%m-%d %H:%M')}",
        f"- Questions : {len(records)} | modèle texte : `{settings.ollama_model}` | vision : `FakeVisualBackend`",
        f"- Prompts : answer `{answer_version}` / evidence `{evidence_version}` / visual `{visual_version}`",
        f"- Appels modèle max observés : {max((item['model_calls'] for item in records), default=0)}/6 | appels VLM max : {max((item['vlm_calls'] for item in records), default=0)}/1",
        "",
        "## Métriques",
        "",
        f"- Statuts attendus respectés : **{sum(status_ok)/len(status_ok):.0%}**.",
        f"- Signaux visuels et doublons attendus présents : **{sum(visual_ok)/len(visual_ok):.0%}**.",
        f"- Mots-clés présents dans la réponse ou l’OCR : **{sum(keywords)/len(keywords):.0%}** sur {len(keywords)} questions avec mots-clés.",
        f"- Citations valides et sans document réservé : **{sum(1 for item in records if item['citations_valid'])/len(records):.0%}**.",
        f"- Latence de bout en bout : médiane **{int(median(latencies))} ms** | p95 **{percentile(latencies, 0.95)} ms** | max **{max(latencies, default=0)} ms**.",
        f"- OCR cumulé médian : **{int(median([item['ocr_ms'] for item in records]))} ms** ; VLM factice exclu du temps réel.",
        f"- Statuts : {', '.join(f'{key}={value}' for key, value in sorted(statuses.items()))}.",
        "",
        "## Détail",
        "",
        "| # | Statut | Visuel attendu | VLM | ms |",
        "|---|---|---|---:|---:|",
    ]
    for item in records:
        lines.append(
            f"| {item['id']} | {item['status']} | {'OK' if item['expected_ok'] else 'MANQUE'} | {item['vlm_calls']} | {item['latency_ms']} |"
        )
    lines.extend(
        [
            "",
            "## Limites",
            "",
            "- Le backend VLM est factice ici pour respecter le budget 60 s ; les latences réelles sont dans `docs/vlm_latency.md`.",
            "- Le chemin VLM réel reste mesuré à 116–138 s sur CPU : l’objectif global 60 s n’est pas respecté pour ce chemin.",
            "- CLIP n’a pas été téléchargé dans la limite impartie ; index CLIP, recherche texte→image et fusion pHash+CLIP restent non testés.",
            "- Le seuil pHash est calibré sur 11 images synthétiques, sans garantie sur des captures réelles.",
            "",
        ]
    )
    args.out.write_text("\n".join(lines), encoding="utf-8")
    print(f"Rapport écrit : {args.out}", flush=True)


if __name__ == "__main__":
    main()
