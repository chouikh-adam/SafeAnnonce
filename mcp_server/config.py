"""Configuration locale du serveur MCP de modération."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
load_dotenv(ROOT / ".env")


def _path(name: str, default: str) -> Path:
    value = Path(os.getenv(name, default))
    return value if value.is_absolute() else ROOT / value


def _int(name: str, default: int) -> int:
    return int(os.getenv(name, str(default)))

def _required(name: str) -> str:
    value = os.getenv(name, "").strip()
    if not value:
        raise RuntimeError(f"Variable d'environnement obligatoire manquante : {name}")
    return value


@dataclass(frozen=True)
class MCPSettings:
    db_path: Path
    audit_path: Path
    identity_secret: str
    approval_secret: str
    identity_ttl_s: int
    approval_ttl_s: int
    tool_quota: int
    transport: str
    host: str
    port: int
    url: str
    seed: int


def get_settings() -> MCPSettings:
    return MCPSettings(
        db_path=_path("MCP_DB_PATH", "./data/sqlite/mcp_moderation.db"),
        audit_path=_path("MCP_AUDIT_PATH", "./logs/mcp_calls.jsonl"),
        identity_secret=_required("MCP_IDENTITY_SECRET"),
        approval_secret=_required("MCP_APPROVAL_SECRET"),
        identity_ttl_s=_int("MCP_IDENTITY_TTL_S", 300),
        approval_ttl_s=_int("MCP_APPROVAL_TTL_S", 600),
        tool_quota=_int("MCP_TOOL_QUOTA", 100),
        transport=os.getenv("MCP_TRANSPORT", "stdio").strip().lower(),
        host=os.getenv("MCP_HOST", "127.0.0.1"),
        port=_int("MCP_PORT", 8765),
        url=os.getenv("MCP_URL", "").strip(),
        seed=_int("MCP_SEED", 20261130),
    )
