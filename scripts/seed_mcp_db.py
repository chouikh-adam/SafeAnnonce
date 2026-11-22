"""Initialisation reproductible de la base MCP."""

from __future__ import annotations

import argparse

from .config import get_settings
from .db import connect, ensure_seeded, reset_db


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--force", action="store_true")
    args = parser.parse_args()
    settings = get_settings()
    if args.force:
        reset_db(settings)
        print("base MCP recréée")
        return
    with connect(settings) as connection:
        ensure_seeded(connection, settings.seed)
    print("base MCP prête")


if __name__ == "__main__":
    main()
