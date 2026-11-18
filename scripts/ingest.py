"""Lance l'ingestion idempotente du corpus dans Qdrant local."""

from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.config import get_settings
from src.ingestion import build_index


def main() -> None:
    meta = build_index(get_settings())
    print(json.dumps(meta, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
