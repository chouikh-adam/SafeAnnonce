"""Outils MCP exposés au workflow."""

from __future__ import annotations

import sqlite3
from contextlib import closing

from mcp.server.fastmcp import Context, FastMCP

from .config import MCPSettings, get_settings
from .db import audit_call, connect, ensure_seeded, enforce_quota
from .security import Identity, TokenError, verify_identity_token
from .service import ToolRuntimeError
from .service import create_report as create_report_service
from .service import get_seller_history as get_seller_history_service
from .service import get_similar_listings as get_similar_listings_service


def _identity_from_context(ctx: Context, settings: MCPSettings) -> Identity:
    meta = ctx.request_context.meta
    token = getattr(meta, "identity_token", None) if meta is not None else None
    if not isinstance(token, str) or not token:
        raise TokenError("identité MCP absente")
    return verify_identity_token(token, settings)


def _execute(settings: MCPSettings, tool_name: str, ctx: Context, action) -> dict:
    identity = None
    try:
        identity = _identity_from_context(ctx, settings)
        with closing(connect(settings)) as connection:
            ensure_seeded(connection, settings.seed)
            enforce_quota(connection, identity.user_id, identity.role, settings.tool_quota)
            result = action(connection, identity)
        audit_call(settings, tool_name, identity.user_id, identity.role, "ok")
        return result
    except Exception as exc:
        user_id = identity.user_id if identity is not None else "anonymous"
        role = identity.role if identity is not None else "none"
        code = getattr(exc, "code", None)
        if isinstance(exc, sqlite3.OperationalError) and (
            "locked" in str(exc).lower() or "busy" in str(exc).lower()
        ):
            code = "database_busy"
        audit_call(settings, tool_name, user_id, role, code or type(exc).__name__)
        if code:
            raise ToolRuntimeError(f"[{code}] {exc}", code=code) from exc
        raise


def register_tools(server: FastMCP, settings: MCPSettings | None = None) -> None:
    config = settings or get_settings()

    @server.tool(name="get_seller_history", description="Résumé synthetique d'un vendeur selon le role authentifie")
    def get_seller_history(seller_id: str, ctx: Context) -> dict:
        return _execute(
            config,
            "get_seller_history",
            ctx,
            lambda connection, identity: get_seller_history_service(connection, seller_id, identity),
        )

    @server.tool(name="get_similar_listings", description="Annonces synthetiques liées a une annonce donnee")
    def get_similar_listings(listing_id: str, ctx: Context) -> dict:
        return _execute(
            config,
            "get_similar_listings",
            ctx,
            lambda connection, identity: get_similar_listings_service(connection, listing_id, identity),
        )

    @server.tool(name="create_report", description="Crée un signalement uniquement avec une approbation valide")
    def create_report(
        listing_id: str,
        reason: str,
        description: str,
        approval_token: str,
        ctx: Context,
    ) -> dict:
        return _execute(
            config,
            "create_report",
            ctx,
            lambda connection, identity: create_report_service(
                connection,
                listing_id,
                reason,
                description,
                approval_token,
                identity,
                config,
            ),
        )
