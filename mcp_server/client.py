"""Client MCP local ou réseau pour le workflow et les tests."""

from __future__ import annotations

import re
from typing import Any

from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client
from mcp.shared.memory import create_connected_server_and_client_session

from .config import MCPSettings, get_settings
from .server import create_server


class MCPToolError(RuntimeError):
    def __init__(self, message: str, code: str | None = None) -> None:
        super().__init__(message)
        self.code = code


def _structured_result(result) -> dict:
    if result.isError:
        message = " ".join(
            block.text for block in result.content if hasattr(block, "text") and block.text
        ).strip()
        match = re.search(r"\[([a-z_]+)\]\s*(.*)$", message, re.S)
        if match:
            raise MCPToolError(match.group(2).strip() or message, code=match.group(1))
        raise MCPToolError(message or "erreur outil MCP")
    structured = getattr(result, "structuredContent", None)
    if structured is not None:
        return dict(structured)
    for block in result.content:
        if hasattr(block, "text") and block.text:
            import json

            try:
                value = json.loads(block.text)
            except ValueError:
                continue
            if isinstance(value, dict):
                return value
    raise MCPToolError("réponse MCP structurée absente")


class MCPClient:
    def __init__(self, settings: MCPSettings | None = None) -> None:
        self.settings = settings or get_settings()
        self.server = create_server(self.settings)

    async def call_tool(
        self,
        name: str,
        arguments: dict[str, Any],
        identity_token: str,
    ) -> dict:
        if self.settings.url:
            async with streamable_http_client(self.settings.url) as (read, write, _):
                async with ClientSession(read, write) as session:
                    await session.initialize()
                    result = await session.call_tool(
                        name, arguments, meta={"identity_token": identity_token}
                    )
            return _structured_result(result)
        async with create_connected_server_and_client_session(self.server, raise_exceptions=True) as session:
            result = await session.call_tool(name, arguments, meta={"identity_token": identity_token})
        return _structured_result(result)


async def list_tool_names(settings: MCPSettings | None = None) -> list[str]:
    client = MCPClient(settings)
    async with create_connected_server_and_client_session(client.server, raise_exceptions=True) as session:
        result = await session.list_tools()
    return [tool.name for tool in result.tools]
