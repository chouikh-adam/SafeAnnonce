"""Remise a zero reproductible des bases de demonstration locales."""

from __future__ import annotations

import argparse
import socket
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from mcp_server.config import get_settings as get_mcp_settings
from mcp_server.db import connect as connect_mcp
from mcp_server.db import ensure_seeded, reset_db

from src.config import get_settings
from src.drafts import DraftStore

PORTS = (8010, 8510, 8766)


def _port_open(port: int) -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.settimeout(0.4)
        return sock.connect_ex(("127.0.0.1", port)) == 0


def _remove_sqlite(path: Path) -> None:
    for suffix in ("", "-wal", "-shm"):
        Path(f"{path}{suffix}").unlink(missing_ok=True)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--yes", action="store_true", help="ne pas demander de confirmation")
    args = parser.parse_args()
    if not args.yes:
        answer = input("Effacer les bases MCP, brouillons et checkpoints ? [y/N] ").strip().lower()
        if answer not in {"y", "yes", "o", "oui"}:
            print("annule")
            return
    active = [port for port in PORTS if _port_open(port)]
    if active:
        raise SystemExit(f"application encore active sur {active} ; arretez-la avant le reset")

    app_settings = get_settings()
    mcp_settings = get_mcp_settings()

    reset_db(mcp_settings)
    with connect_mcp(mcp_settings) as connection:
        ensure_seeded(connection, mcp_settings.seed)

    _remove_sqlite(app_settings.drafts_db_path)
    _remove_sqlite(app_settings.checkpoint_db_path)
    DraftStore(app_settings)

    with connect_mcp(mcp_settings) as connection:
        counts = {
            "sellers": connection.execute("SELECT COUNT(*) FROM sellers").fetchone()[0],
            "listings": connection.execute("SELECT COUNT(*) FROM listings").fetchone()[0],
            "reports": connection.execute("SELECT COUNT(*) FROM reports").fetchone()[0],
            "approvals": connection.execute("SELECT COUNT(*) FROM approval_tokens").fetchone()[0],
        }
    print(
        "bases de demonstration remises a zero : "
        + ", ".join(f"{name}={value}" for name, value in counts.items())
        + f" ; drafts={app_settings.drafts_db_path} ; checkpoints={app_settings.checkpoint_db_path}"
    )


if __name__ == "__main__":
    main()
