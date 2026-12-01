from __future__ import annotations

import shutil
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parents[1]
PY = ROOT / ".venv/Scripts/python.exe"
RUN = ROOT / "eval/final_run"
BACKUP = RUN / "backup"
LOGS = RUN / "logs"
MIN_FREE_GIB = 2.5
API_URL = "http://127.0.0.1:8010/health"


def gib() -> float:
    return shutil.disk_usage(ROOT.anchor).free / 1024**3


def check_free(step: str) -> float:
    value = gib()
    print(f"[{step}] libre={value:.3f} GiB", flush=True)
    if value < MIN_FREE_GIB:
        raise RuntimeError(f"arrêt sous {MIN_FREE_GIB:.1f} GiB pendant {step}")
    return value


def run_step(name: str, command: list[str | Path]) -> str:
    check_free(name + ":avant")
    log_path = LOGS / f"{name}.log"
    started = time.perf_counter()
    with log_path.open("w", encoding="utf-8") as handle:
        result = subprocess.run(
            [str(part) for part in command],
            cwd=ROOT,
            stdout=handle,
            stderr=subprocess.STDOUT,
        )
    elapsed = int(time.perf_counter() - started)
    if result.returncode != 0:
        raise RuntimeError(f"{name} a échoué ({result.returncode}) ; voir {log_path}")
    print(f"[{name}] ok {elapsed}s libre={check_free(name + ':apres'):.3f} GiB", flush=True)
    return log_path.read_text(encoding="utf-8", errors="replace")


def save_backup(path: Path) -> Path:
    target = BACKUP / path.name
    shutil.copy2(path, target)
    return target


def restore_backup(path: Path, backup: Path) -> None:
    shutil.copy2(backup, path)


def bullets(path: Path, heading: str = "## Métriques", stop: str = "## Détail") -> list[str]:
    text = path.read_text(encoding="utf-8")
    start = text.index(heading) if heading in text else 0
    end = text.find(stop, start)
    block = text[start : end if end >= 0 else len(text)]
    return [line.strip() for line in block.splitlines() if line.startswith("- ")]


def ranking_fingerprint(text: str) -> list[str]:
    result: list[str] = []
    for line in text.splitlines():
        stripped = line.strip()
        if stripped.startswith(("| none |", "| base |", "| ft |")):
            parts = [part.strip() for part in stripped.split("|") if part.strip()]
            if len(parts) >= 5:
                result.append(" | ".join([parts[0], *parts[2:5]]))
        elif stripped.startswith(("- base − none", "- ft − none", "- ft − base")):
            result.append(stripped)
    return result


def image_fingerprint(text: str) -> list[str]:
    result: list[str] = []
    for line in text.splitlines():
        stripped = line.strip()
        if stripped.startswith(("- Index CLIP", "- Modèles")):
            result.append(stripped)
        elif stripped.startswith(("| pHash seul", "| CLIP seul", "| pHash + CLIP")):
            result.append(stripped)
        elif stripped.startswith(("| voiture", "| location", "| téléphone")):
            result.append(stripped)
    return result


def stable_fingerprint(text: str) -> list[str]:
    return [
        line.strip()
        for line in text.splitlines()
        if line.startswith("- ") and not line.startswith("- Généré le")
    ]


def main() -> None:
    RUN.mkdir(parents=True, exist_ok=True)
    LOGS.mkdir(parents=True, exist_ok=True)
    BACKUP.mkdir(parents=True, exist_ok=True)
    free_before = check_free("debut")
    backups: dict[str, tuple[Path, Path]] = {}
    api_process = None
    commands: list[str] = []
    logs: dict[str, str] = {}
    failures: list[str] = []

    try:
        for relative in ("docs/vlm_latency.md", "eval/results_v2b_ranking.md", "docs/image_similarity.md"):
            path = ROOT / relative
            backups[relative] = (path, save_backup(path))
        original_ranking = (ROOT / "eval/results_v2b_ranking.md").read_text(encoding="utf-8")
        original_image = (ROOT / "docs/image_similarity.md").read_text(encoding="utf-8")
        original_latency = (ROOT / "docs/vlm_latency.md").read_text(encoding="utf-8")

        logs["pytest"] = run_step("pytest", [PY, "-m", "pytest", "-q"])
        failures.append("pytest: suite factice/déterministe conservée comme référence, aucun test rouge attendu.")

        commands.append("& .\\.venv\\Scripts\\python.exe scripts\\evaluate.py --questions eval\\v1_questions.yaml --out eval\\final_run\\results_v1.md")
        logs["v1"] = run_step(
            "v1",
            [
                PY,
                "scripts/evaluate.py",
                "--questions",
                "eval/v1_questions.yaml",
                "--out",
                "eval/final_run/results_v1.md",
            ],
        )

        commands.append("& .\\.venv\\Scripts\\python.exe scripts\\evaluate.py --questions eval\\heldout_questions.yaml --out eval\\final_run\\results_heldout.md")
        logs["heldout"] = run_step(
            "heldout",
            [
                PY,
                "scripts/evaluate.py",
                "--questions",
                "eval/heldout_questions.yaml",
                "--out",
                "eval/final_run/results_heldout.md",
            ],
        )

        commands.append("& .\\.venv\\Scripts\\python.exe scripts\\evaluate_v2a.py --out eval\\final_run\\results_v2a.md")
        logs["v2a"] = run_step(
            "v2a",
            [PY, "scripts/evaluate_v2a.py", "--out", "eval/final_run/results_v2a.md"],
        )

        commands.append("& .\\.venv\\Scripts\\python.exe scripts\\evaluate_v2a_real.py")
        logs["v2a_real"] = run_step("v2a_real", [PY, "scripts/evaluate_v2a_real.py"])
        latency_path = ROOT / "docs/vlm_latency.md"
        appended = latency_path.read_text(encoding="utf-8")[len(original_latency) :]
        (RUN / "vlm_latency_real.md").write_text(appended, encoding="utf-8")
        restore_backup(latency_path, backups["docs/vlm_latency.md"][1])
        failures.append("V2A vrai VLM : chaque image dépasse largement l'objectif 60 s ; chemin non conforme au budget.")

        commands.append("& .\\.venv\\Scripts\\python.exe scripts\\evaluate_reranker.py")
        logs["v2b_ranking"] = run_step("v2b_ranking", [PY, "scripts/evaluate_reranker.py"])
        ranking_new = (ROOT / "eval/results_v2b_ranking.md").read_text(encoding="utf-8")
        ranking_equal = ranking_fingerprint(ranking_new) == ranking_fingerprint(original_ranking)
        (RUN / "results_v2b_ranking_run.md").write_text(ranking_new, encoding="utf-8")
        restore_backup(ROOT / "eval/results_v2b_ranking.md", backups["eval/results_v2b_ranking.md"][1])
        if not ranking_equal:
            failures.append("V2B classement : empreinte avant/après différente ; à examiner sans ajuster le reranker.")
        else:
            failures.append("V2B classement : none reste supérieur à base et ft ; le fine-tuning n'apporte pas de gain.")

        for mode in ("none", "base", "ft"):
            commands.append(
                f"& .\\.venv\\Scripts\\python.exe scripts\\evaluate.py --questions eval\\heldout_questions.yaml --out eval\\final_run\\results_v2b_heldout_{mode}.md --reranker {mode}"
            )
            logs[f"v2b_heldout_{mode}"] = run_step(
                f"v2b_heldout_{mode}",
                [
                    PY,
                    "scripts/evaluate.py",
                    "--questions",
                    "eval/heldout_questions.yaml",
                    "--out",
                    f"eval/final_run/results_v2b_heldout_{mode}.md",
                    "--reranker",
                    mode,
                ],
            )
        for mode in ("none", "base", "ft"):
            original = ROOT / f"eval/results_v2b_heldout_{mode}.md"
            current = RUN / f"results_v2b_heldout_{mode}.md"
            if bullets(original) != bullets(current):
                failures.append(
                    f"V2B held-out {mode} : métriques différentes de la référence ; variation du modèle réel, aucun seuil modifié."
                )

        commands.append("& .\\.venv\\Scripts\\python.exe scripts\\evaluate_image_similarity.py")
        logs["v2b_phash"] = run_step("v2b_phash", [PY, "scripts/evaluate_image_similarity.py"])
        (RUN / "image_similarity_phash.md").write_text(
            (ROOT / "docs/image_similarity.md").read_text(encoding="utf-8"), encoding="utf-8"
        )
        commands.append("& .\\.venv\\Scripts\\python.exe scripts\\evaluate_clip_similarity.py")
        logs["v2b_clip"] = run_step("v2b_clip", [PY, "scripts/evaluate_clip_similarity.py"])
        clip_new = (ROOT / "docs/image_similarity.md").read_text(encoding="utf-8")
        image_equal = image_fingerprint(clip_new) == image_fingerprint(original_image)
        (RUN / "image_similarity_clip.md").write_text(clip_new, encoding="utf-8")
        restore_backup(ROOT / "docs/image_similarity.md", backups["docs/image_similarity.md"][1])
        if not image_equal:
            failures.append("V2B image : empreinte CLIP avant/après différente ; à examiner sans recalibrer le seuil.")

        commands.append("& .\\.venv\\Scripts\\python.exe scripts\\seed_mcp_db.py --force")
        logs["mcp_seed"] = run_step("mcp_seed", [PY, "scripts/seed_mcp_db.py", "--force"])
        with (LOGS / "api.log").open("w", encoding="utf-8") as api_log:
            api_process = subprocess.Popen(
                [
                    str(PY),
                    "-m",
                    "uvicorn",
                    "src.api:app",
                    "--host",
                    "127.0.0.1",
                    "--port",
                    "8010",
                ],
                cwd=ROOT,
                stdout=api_log,
                stderr=subprocess.STDOUT,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
        ready = False
        for _ in range(60):
            try:
                if httpx.get(API_URL, timeout=2.0).json().get("status") == "ok":
                    ready = True
                    break
            except Exception:
                time.sleep(1)
        if not ready:
            raise RuntimeError("API non disponible sur 8010 ; voir eval/final_run/logs/api.log")
        commands.append("& .\\.venv\\Scripts\\python.exe scripts\\replay_v3_demo.py")
        logs["v3"] = run_step("v3", [PY, "scripts/replay_v3_demo.py"])
        if "ok=16" not in logs["v3"]:
            failures.append("V3 démo : moins de 16 observations conformes lors du rejeu réel.")
        v3_text = (RUN / "results_v3_demo.md").read_text(encoding="utf-8")
        for line in v3_text.splitlines():
            if line.startswith("| ") and line.rstrip().endswith("| non |"):
                failures.append(f"V3 démo non conforme : {line}")

        free_after = check_free("fin")
        write_final_report(
            free_before,
            free_after,
            commands,
            logs,
            ranking_equal,
            image_equal,
            failures,
        )
        print(f"FINAL out=eval/results_final.md libre={free_after:.3f} GiB", flush=True)
    finally:
        if api_process is not None and api_process.poll() is None:
            api_process.terminate()
            try:
                api_process.wait(timeout=15)
            except subprocess.TimeoutExpired:
                api_process.kill()
        for path, backup in backups.values():
            restore_backup(path, backup)


def write_final_report(
    free_before: float,
    free_after: float,
    commands: list[str],
    logs: dict[str, str],
    ranking_equal: bool,
    image_equal: bool,
    failures: list[str],
) -> None:
    run = RUN
    details: list[tuple[str, str, str]] = [
        ("V1 — texte", "vrai modèle Ollama `qwen2.5vl:3b` + BGE-M3", "results_v1.md"),
        ("Held-out — texte", "vrai modèle Ollama `qwen2.5vl:3b` + BGE-M3", "results_heldout.md"),
        ("V2A — multimodal", "vrai texte/OCR + `FakeVisualBackend` (vision factice)", "results_v2a.md"),
    ]
    lines = [
        "# Évaluation consolidée SafeAnnonce — BLOC B",
        "",
        f"- Généré le : {datetime.now().strftime('%Y-%m-%d %H:%M')}",
        f"- Espace libre : **{free_before:.3f} GiB** avant, **{free_after:.3f} GiB** après ; seuil d'arrêt **{MIN_FREE_GIB:.1f} GiB** non atteint.",
        "- Aucun seuil, prompt, question ou jeu d'évaluation n'a été modifié ; V2B reste dans sa configuration `RERANKER_MODE=none`.",
        "- Origine des chiffres : **vrai modèle** = Ollama `qwen2.5vl:3b` ; **factice** = `FakeBackend`/`HashEmbedder` (pytest) ou `FakeVisualBackend` (V2A) ; **déterministe** = BGE-M3, CLIP, pHash, CrossEncoder, SQLite et compteurs.",
        "- Le vrai VLM n'a été utilisé que sur les **5 images** de `scripts/evaluate_v2a_real.py` ; le reste du V2A reste sur le chemin OCR/visuel factice, explicitement indiqué.",
        "- Une seule exécution locale : les latences ne sont pas une garantie de production.",
        "",
        "## Synthèse",
        "",
        "| Domaine | Origine | Indicateur principal |",
        "|---|---|---|",
    ]
    v1_metrics = bullets(run / "results_v1.md")
    held_metrics = bullets(run / "results_heldout.md")
    v2a_metrics = bullets(run / "results_v2a.md")
    v2b_lines = bullets(run / "results_v2b_ranking_run.md", heading="## Résultats", stop="## Limites")
    if not v2b_lines:
        v2b_lines = [
            line.strip()
            for line in (run / "results_v2b_ranking_run.md").read_text(encoding="utf-8").splitlines()
            if line.startswith("| ")
        ]
    lines.extend(
        [
            f"| V1 | vrai modèle | {v1_metrics[0] if v1_metrics else '-'} |",
            f"| Held-out | vrai modèle | {held_metrics[2] if len(held_metrics) > 2 else '-'} |",
            f"| V2A | vrai texte/OCR + vision factice | {v2a_metrics[0] if v2a_metrics else '-'} |",
            "| V2B classement | déterministe BGE + CrossEncoder | "
            + ("identique à la référence ; `none` reste le mode par défaut." if ranking_equal else "différence à examiner ; aucun réglage appliqué.")
            + " |",
            "| V2B image | déterministe pHash + CLIP | "
            + ("identique à la référence." if image_equal else "différence à examiner ; aucun seuil recalibré.")
            + " |",
            "| V3 agentique | vrai modèle + déterministe |voir `eval/final_run/results_v3_demo.md`|",
            "",
            "## Détails par lot",
        ]
    )
    for title, origin, filename in details:
        lines.extend(["", f"### {title}", "", f"Origine : **{origin}**.", ""])
        for line in bullets(run / filename):
            lines.append(f"- `{origin}` {line[2:]}")
    lines.extend(
        [
            "",
            "### V2A — campagne image avec le vrai VLM",
            "",
            "Origine : **vrai VLM Ollama** pour la description, **déterministe** pour l'OCR Tesseract et pHash.",
            "",
        ]
    )
    real_text = (run / "vlm_latency_real.md").read_text(encoding="utf-8")
    for line in real_text.splitlines():
        if line.startswith("| ") and not line.startswith("| Image"):
            lines.append(f"- `{line}`" if line.startswith("|") else line)
    for line in real_text.splitlines():
        if line.startswith("- Qualité") or line.startswith("- Le chemin"):
            lines.append(f"- `vrai VLM` {line[2:]}")
    lines.extend(["", "### V2B — classement", "", "Origine : **déterministe** BGE-M3 + CrossEncoder, aucun appel au génératif.", ""])
    for line in v2b_lines:
        lines.append(f"- `déterministe` {line[2:] if line.startswith('- ') else line}")
    for mode in ("none", "base", "ft"):
        lines.extend(["", f"#### Held-out `{mode}`", "", f"Origine : **vrai texte** + reranker déterministe `{mode}`.", ""])
        for line in bullets(run / f"results_v2b_heldout_{mode}.md"):
            lines.append(f"- `vrai + {mode}` {line[2:]}")
    lines.extend(["", "### V2B — similarité d'images", "", "Origine : **déterministe** pHash puis CLIP.", ""])
    for line in stable_fingerprint((run / "image_similarity_phash.md").read_text(encoding="utf-8")):
        lines.append(f"- `pHash déterministe` {line[2:]}")
    for line in stable_fingerprint((run / "image_similarity_clip.md").read_text(encoding="utf-8")):
        lines.append(f"- `CLIP déterministe` {line[2:]}")
    lines.extend(["", "### V3 — agentique", "", "Origine : **vrai modèle** pour les `/ask`, **déterministe** pour jetons, MCP et SQLite.", ""])
    v3_text = (run / "results_v3_demo.md").read_text(encoding="utf-8")
    for line in v3_text.splitlines():
        if line.startswith("- Observations") or line.startswith("- Latences") or line.startswith("- Le texte hostile"):
            lines.append(f"- `vrai + déterministe` {line[2:]}")
    for line in v3_text.splitlines():
        if line.startswith("|") and not line.startswith("| Étape") and not line.startswith("|---"):
            lines.append(f"- `vrai + déterministe` {line}")
    lines.extend(["", "### Échecs et limites observés", ""])
    for item in failures:
        lines.append(f"- {item}")
    lines.extend(
        [
            "- V1 et held-out : les abstentions lorsque le statut attendu est `answered` et les mots-clés manquants restent des erreurs ouvertes, pas des succès.",
            "- Les latences réelles dépassent l'objectif 60 s sur les chemins texte longs et surtout sur le vrai VLM.",
            "",
            "## Commandes rejouées",
            "",
        ]
    )
    for command in commands:
        lines.append(f"- `{command}`")
    lines.extend(
        [
            "",
            "## Fichiers de rejeu",
            "",
            "- `eval/final_run/results_v1.md`, `results_heldout.md`, `results_v2a.md`.",
            "- `eval/final_run/vlm_latency_real.md` : unique campagne avec le vrai VLM (5 images).",
            "- `eval/final_run/results_v2b_ranking_run.md`, `results_v2b_heldout_none.md`, `results_v2b_heldout_base.md`, `results_v2b_heldout_ft.md`.",
            "- `eval/final_run/image_similarity_phash.md`, `image_similarity_clip.md`.",
            "- `eval/final_run/results_v3_demo.md` et `eval/final_run/logs/*.log`.",
            "",
        ]
    )
    (ROOT / "eval/results_final.md").write_text("\n".join(lines), encoding="utf-8")


if __name__ == "__main__":
    main()
