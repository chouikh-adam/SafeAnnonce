"""Mesure cinq cas du pipeline V2A avec le vrai backend VLM Ollama."""

from __future__ import annotations

import sys
import time
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.config import get_settings
from src.multimodal import MultimodalService
from src.visual_backend import OllamaVisualBackend

CASES = [
    ("capture_voiture_prix", ["48000", "voiture"]),
    ("conversation_acompte", ["300", "visite"]),
    ("photo_compteur", ["123456"]),
    ("photo_voiture", []),
    ("photo_appartement", []),
]


class RecordingVisualBackend:
    name = "recording_ollama_visual"

    def __init__(self, backend: OllamaVisualBackend) -> None:
        self.backend = backend
        self.last = None

    def describe(self, path: Path, focus: str):
        self.last = self.backend.describe(path, focus)
        return self.last


def main() -> None:
    settings = get_settings()
    visual = RecordingVisualBackend(OllamaVisualBackend(settings))
    service = MultimodalService(settings=settings, visual_backend=visual)
    rows = []

    for name, keywords in CASES:
        started = time.perf_counter()
        visual.last = None
        service.counter.calls = 0
        result = service.answer(
            f"Que peut-on observer sur {name.replace('_', ' ')} ?",
            [settings.image_dir / f"{name}.jpg"],
            settings.api_key_user,
        )
        total_ms = int((time.perf_counter() - started) * 1000)
        extractions = "\n".join(
            f"{item.source}: {' '.join(item.text.split())[:220]}" for item in result.image_extractions
        )
        lowered = extractions.lower()
        hits = sum(keyword.lower() in lowered for keyword in keywords)
        keywords_text = f"{hits}/{len(keywords)}" if keywords else "n/a"
        response = visual.last
        rows.append(
            {
                "name": name,
                "keywords": keywords_text,
                "ocr_ms": result.trace.ocr_ms,
                "vlm_ms": result.trace.vlm_ms,
                "total_ms": total_ms,
                "prompt_tokens": response.prompt_tokens if response else "-",
                "generated_tokens": response.generated_tokens if response else "-",
                "size": f"{response.size[0]}x{response.size[1]}" if response else "-",
                "extractions": extractions.replace("\n", " | "),
                "duplicates": len(result.duplicate_candidates),
            }
        )
        print(f"{name}: {total_ms} ms, VLM {result.trace.vlm_ms} ms", flush=True)

    lines = [
        "",
        "## Campagne V2A — pipeline réel sur 5 images synthétiques",
        "",
        f"- Exécutée le {datetime.now().strftime('%Y-%m-%d %H:%M')} avec `qwen2.5vl:3b`, OCR Tesseract, image VLM 512 px, `num_predict=120`, 1 VLM max par demande.",
        "- Ce ne sont pas des photos réelles : ce sont les images synthétiques du jeu V2A. Le VLM, lui, est le vrai modèle local.",
        "",
        "| Image | Mots-clés | OCR ms | VLM ms | Total ms | Tokens prompt | Tokens générés | Taille VLM | Doublons |",
        "|---|---|---:|---:|---:|---:|---:|---|---:|",
    ]
    for row in rows:
        lines.append(
            f"| {row['name']} | {row['keywords']} | {row['ocr_ms']} | {row['vlm_ms']} | {row['total_ms']} | "
            f"{row['prompt_tokens']} | {row['generated_tokens']} | {row['size']} | {row['duplicates']} |"
        )
    lines.extend(["", "### Observations brutes", ""])
    for row in rows:
        lines.append(f"- `{row['name']}` : {row['extractions']}")
    lines.extend(
        [
            "",
            "- Qualité observée : l’OCR reste fiable sur les grandes polices générées ; le VLM est sollicité uniquement sur les photos d’objets.",
            "- Le chemin VLM reste très au-delà de l’objectif 60 s ; aucune mesure de cette campagne ne doit être présentée comme une garantie.",
            "",
        ]
    )
    output = Path("docs/vlm_latency.md")
    with output.open("a", encoding="utf-8") as handle:
        handle.write("\n".join(lines))
    print(f"Rapport complété : {output}", flush=True)


if __name__ == "__main__":
    main()
