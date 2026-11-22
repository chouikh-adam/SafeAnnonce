import sys
import time
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from huggingface_hub import snapshot_download

from src.config import get_settings

RETRIES = 3
ALLOW_PATTERNS = [
    "config.json",
    "tokenizer.json",
    "tokenizer_config.json",
    "special_tokens_map.json",
    "sentencepiece.bpe.model",
    "model.safetensors",
]


def log(handle, message: str) -> None:
    line = f"{datetime.now().isoformat(timespec='seconds')} {message}"
    print(line, flush=True)
    handle.write(line + "\n")
    handle.flush()


def main() -> None:
    settings = get_settings()
    log_path = settings.log_path.parent / "reranker_download.log"
    log_path.parent.mkdir(parents=True, exist_ok=True)
    with log_path.open("a", encoding="utf-8") as handle:
        log(handle, f"Téléchargement filtré de {settings.reranker_base_model}")
        log(handle, f"allow_patterns={ALLOW_PATTERNS}")
        for attempt in range(1, RETRIES + 1):
            try:
                directory = snapshot_download(
                    repo_id=settings.reranker_base_model,
                    allow_patterns=ALLOW_PATTERNS,
                    max_workers=2,
                )
                log(handle, f"OK tentative {attempt} : {directory}")
                break
            except Exception as exc:
                log(handle, f"Échec tentative {attempt} : {type(exc).__name__}: {exc}")
                if attempt == RETRIES:
                    raise
                time.sleep(2 * attempt)
        files = sorted(Path(directory).rglob("*"))
        for path in files:
            if path.is_file():
                log(handle, f"Fichier {path.name} {path.stat().st_size} octets")
        required = {"config.json", "tokenizer.json", "model.safetensors"}
        present = {path.name for path in files if path.is_file()}
        if not required.issubset(present):
            raise RuntimeError(f"fichiers requis manquants : {sorted(required - present)}")
        log(handle, "Téléchargement complet")


if __name__ == "__main__":
    main()
