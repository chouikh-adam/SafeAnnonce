"""Serveur FastMCP local."""

from __future__ import annotations

from .config import MCPSettings, get_settings
from .tools import register_tools


def create_server(settings: MCPSettings | None = None):
    from mcp.server.fastmcp import FastMCP

    config = settings or get_settings()
    server = FastMCP(
        "SafeAnnonce Moderation",
        json_response=True,
        host=config.host,
        port=config.port,
        streamable_http_path="/mcp",
    )
    register_tools(server, config)
    return server


def main() -> None:
    config = get_settings()
    if config.transport not in {"stdio", "streamable-http"}:
        raise ValueError("MCP_TRANSPORT doit etre stdio ou streamable-http")
    create_server(config).run(transport=config.transport)
