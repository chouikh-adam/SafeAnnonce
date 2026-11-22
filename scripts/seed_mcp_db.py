"""Initialisation reproductible de la base MCP."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from mcp_server.config import get_settings
from mcp_server.db import connect, ensure_seeded, reset_db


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
