from __future__ import annotations

import shutil
import subprocess
import time
from pathlib import Path

import httpx

from evaluate_final import (
    API_URL,
    LOGS,
    PY,
    ROOT,
    RUN,
    bullets,
    check_free,
    image_fingerprint,
    ranking_fingerprint,
    run_step,
    write_final_report,
)

COMMANDS = [
    "& .\\.venv\\Scripts\\python.exe scripts\\evaluate.py --questions eval\\v1_questions.yaml --out eval\\final_run\\results_v1.md",
    "& .\\.venv\\Scripts\\python.exe scripts\\evaluate.py --questions eval\\heldout_questions.yaml --out eval\\final_run\\results_heldout.md",
    "& .\\.venv\\Scripts\\python.exe scripts\\evaluate_v2a.py --out eval\\final_run\\results_v2a.md",
    "& .\\.venv\\Scripts\\python.exe scripts\\evaluate_v2a_real.py",
    "& .\\.venv\\Scripts\\python.exe scripts\\evaluate_reranker.py",
    "& .\\.venv\\Scripts\\python.exe scripts\\evaluate.py --questions eval\\heldout_questions.yaml --out eval\\final_run\\results_v2b_heldout_none.md --reranker none",
    "& .\\.venv\\Scripts\\python.exe scripts\\evaluate.py --questions eval\\heldout_questions.yaml --out eval\\final_run\\results_v2b_heldout_base.md --reranker base",
    "& .\\.venv\\Scripts\\python.exe scripts\\evaluate.py --questions eval\\heldout_questions.yaml --out eval\\final_run\\results_v2b_heldout_ft.md --reranker ft",
    "& .\\.venv\\Scripts\\python.exe scripts\\evaluate_image_similarity.py",
    "& .\\.venv\\Scripts\\python.exe scripts\\evaluate_clip_similarity.py",
    "& .\\.venv\\Scripts\\python.exe scripts\\seed_mcp_db.py --force",
    "& .\\.venv\\Scripts\\python.exe scripts\\replay_v3_demo.py",
]


def main() -> None:
    free_before = check_free("reprise:avant")
    ranking_equal = ranking_fingerprint(
        (RUN / "results_v2b_ranking_run.md").read_text(encoding="utf-8")
    ) == ranking_fingerprint((ROOT / "eval/results_v2b_ranking.md").read_text(encoding="utf-8"))
    image_equal = image_fingerprint(
        (RUN / "image_similarity_clip.md").read_text(encoding="utf-8")
    ) == image_fingerprint((ROOT / "docs/image_similarity.md").read_text(encoding="utf-8"))
    failures = [
        "pytest: suite factice/déterministe conservée comme référence, aucun test rouge attendu.",
        "V2A vrai VLM : chaque image dépasse largement l'objectif 60 s ; chemin non conforme au budget.",
        "V2B classement : none reste supérieur à base et ft ; le fine-tuning n'apporte pas de gain."
        if ranking_equal
        else "V2B classement : empreinte avant/après différente ; à examiner sans ajuster le reranker.",
        "V2B image : identique à la référence."
        if image_equal
        else "V2B image : empreinte avant/après différente ; aucun seuil recalibré.",
    ]
    for mode in ("none", "base", "ft"):
        original = ROOT / f"eval/results_v2b_heldout_{mode}.md"
        current = RUN / f"results_v2b_heldout_{mode}.md"
        if bullets(original) != bullets(current):
            failures.append(
                f"V2B held-out {mode} : métriques différentes de la référence ; variation du modèle réel, aucun seuil modifié."
            )

    api_process = None
    try:
        run_step("mcp_seed_reprise", [PY, "scripts/seed_mcp_db.py", "--force"])
        with (LOGS / "api_reprise.log").open("w", encoding="utf-8") as api_log:
            api_process = subprocess.Popen(
                [str(PY), "-m", "uvicorn", "src.api:app", "--host", "127.0.0.1", "--port", "8010"],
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
            raise RuntimeError(f"API indisponible ; voir {LOGS / 'api_reprise.log'}")
        log = run_step("v3_reprise", [PY, "scripts/replay_v3_demo.py"])
        if "ok=16" not in log:
            failures.append("V3 démo : moins de 16 observations conformes lors du rejeu réel.")
        v3_text = (RUN / "results_v3_demo.md").read_text(encoding="utf-8")
        for line in v3_text.splitlines():
            if line.startswith("| ") and line.rstrip().endswith("| non |"):
                failures.append(f"V3 démo non conforme : {line}")
        free_after = check_free("reprise:apres")
        write_final_report(
            free_before, free_after, COMMANDS, {}, ranking_equal, image_equal, failures
        )
        print(f"FINAL out=eval/results_final.md libre={free_after:.3f} GiB", flush=True)
    finally:
        if api_process is not None and api_process.poll() is None:
            api_process.terminate()
            try:
                api_process.wait(timeout=15)
            except subprocess.TimeoutExpired:
                api_process.kill()


if __name__ == "__main__":
    main()
