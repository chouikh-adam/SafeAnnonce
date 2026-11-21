import logging
import time
from pathlib import Path

from huggingface_hub import snapshot_download

ROOT = Path(__file__).resolve().parents[1]
LOG = ROOT / "logs" / "clip_download.log"
MODELS = [
    "sentence-transformers/clip-ViT-B-32",
    "sentence-transformers/clip-ViT-B-32-multilingual-v1",
]

LOG.parent.mkdir(parents=True, exist_ok=True)
logging.basicConfig(
    filename=LOG,
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(message)s",
    encoding="utf-8",
)
logger = logging.getLogger("clip_download")


def main() -> None:
    logger.info("Démarrage du téléchargement résumable de %d modèles", len(MODELS))
    failed = []
    for name in MODELS:
        for attempt in range(1, 4):
            try:
                logger.info("%s tentative %d/3", name, attempt)
                path = snapshot_download(repo_id=name, resume_download=True, max_workers=4)
                logger.info("%s terminé: %s", name, path)
                break
            except Exception as exc:
                logger.exception("%s échec tentative %d/3: %s", name, attempt, exc)
                if attempt == 3:
                    failed.append(name)
                else:
                    time.sleep(10 * attempt)
    if failed:
        logger.error("Échec définitif après 3 relances: %s", ", ".join(failed))
    else:
        logger.info("Les deux modèles CLIP sont disponibles")


if __name__ == "__main__":
    main()
