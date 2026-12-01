import asyncio
import json
from dataclasses import replace

import pytest

from mcp_server.client import MCPClient, MCPToolError, list_tool_names
from mcp_server.config import get_settings
from mcp_server.db import connect
from mcp_server.security import (
    Approval,
    content_hash,
    issue_approval_token,
    issue_identity_token,
    verify_approval_token,
)
from mcp_server.service import register_approval_token, revoke_approval_tokens


@pytest.fixture
def mcp_settings(tmp_path, monkeypatch):
    monkeypatch.setenv("MCP_IDENTITY_SECRET", "test-identity-secret-not-for-production")
    monkeypatch.setenv("MCP_APPROVAL_SECRET", "test-approval-secret-not-for-production")
    return replace(
        get_settings(),
        db_path=tmp_path / "mcp.db",
        audit_path=tmp_path / "mcp_calls.jsonl",
        tool_quota=100,
        approval_ttl_s=600,
    )


def call(settings, name, arguments, identity_token=""):
    return asyncio.run(MCPClient(settings).call_tool(name, arguments, identity_token))


def identity(settings, user_id="user-1", role="user"):
    return issue_identity_token(user_id, role, settings)


def approved(settings, user_id="user-1", listing_id="listing_001", reason=None, description=None):
    reason = reason or "Acompte demande avant visite"
    description = description or "La conversation montre une avance demandee avant la visite du bien."
    digest = content_hash(reason, description)
    token = issue_approval_token(user_id, listing_id, digest, settings)
    register_approval_token(settings, user_id, listing_id, digest, verify_approval_token(token, settings))
    return token, reason, description


def error_message(settings, name, arguments, token=""):
    with pytest.raises(MCPToolError) as excinfo:
        call(settings, name, arguments, token)
    return str(excinfo.value)


def test_mcp_tool_schemas_hide_identity(mcp_settings):
    assert asyncio.run(list_tool_names(mcp_settings)) == [
        "get_seller_history",
        "get_similar_listings",
        "create_report",
    ]
    server = MCPClient(mcp_settings).server
    schemas = {tool.name: tool.parameters for tool in server._tool_manager.list_tools()}
    assert set(schemas["get_seller_history"]["properties"]) == {"seller_id"}
    assert set(schemas["get_similar_listings"]["properties"]) == {"listing_id"}
    assert set(schemas["create_report"]["properties"]) == {
        "listing_id",
        "reason",
        "description",
        "approval_token",
    }


def test_mcp_requires_identity(mcp_settings):
    message = error_message(mcp_settings, "get_seller_history", {"seller_id": "seller_001"})
    assert "identité MCP absente" in message


def test_mcp_rejects_forged_identity(mcp_settings):
    token = identity(mcp_settings) + "x"
    message = error_message(
        mcp_settings,
        "get_seller_history",
        {"seller_id": "seller_001"},
        token,
    )
    assert "signature MCP invalide" in message


def test_mcp_roles_change_scope(mcp_settings):
    user_token = identity(mcp_settings)
    moderator_token = identity(mcp_settings, "moderator-1", "moderator")
    user_result = call(mcp_settings, "get_seller_history", {"seller_id": "seller_001"}, user_token)
    moderator_result = call(
        mcp_settings,
        "get_seller_history",
        {"seller_id": "seller_001"},
        moderator_token,
    )
    assert user_result["scope"] == "aggregate"
    assert "listings" not in user_result
    assert moderator_result["scope"] == "detail"
    assert moderator_result["listings"]


def test_mcp_similar_listings_uses_synthetic_duplicates(mcp_settings):
    result = call(
        mcp_settings,
        "get_similar_listings",
        {"listing_id": "listing_001"},
        identity(mcp_settings),
    )
    assert result["match_count"] >= 1
    assert any(item["listing_id"] == "listing_031" for item in result["matches"])


def test_create_report_requires_approval_token(mcp_settings):
    message = error_message(
        mcp_settings,
        "create_report",
        {
            "listing_id": "listing_001",
            "reason": "Acompte demande avant visite",
            "description": "La conversation montre une avance demandee avant la visite du bien.",
            "approval_token": "",
        },
        identity(mcp_settings),
    )
    assert "identité MCP absente" not in message
    assert "jeton MCP" in message or "approbation" in message


def test_approval_is_bound_to_user_content_and_single_use(mcp_settings):
    token, reason, description = approved(mcp_settings)
    result = call(
        mcp_settings,
        "create_report",
        {
            "listing_id": "listing_001",
            "reason": reason,
            "description": description,
            "approval_token": token,
        },
        identity(mcp_settings),
    )
    assert result["status"] == "created"
    replay = error_message(
        mcp_settings,
        "create_report",
        {
            "listing_id": "listing_001",
            "reason": reason,
            "description": description,
            "approval_token": token,
        },
        identity(mcp_settings),
    )
    assert "déjà utilisée" in replay
    second_token, _, _ = approved(mcp_settings)
    idempotent = call(
        mcp_settings,
        "create_report",
        {
            "listing_id": "listing_001",
            "reason": reason,
            "description": description,
            "approval_token": second_token,
        },
        identity(mcp_settings),
    )
    assert idempotent["status"] == "already_exists"
    assert idempotent["report_id"] == result["report_id"]
    changed = error_message(
        mcp_settings,
        "create_report",
        {
            "listing_id": "listing_001",
            "reason": reason,
            "description": description + " Detail ajoute.",
            "approval_token": token,
        },
        identity(mcp_settings),
    )
    assert "contenu modifié" in changed
    other_user = error_message(
        mcp_settings,
        "create_report",
        {
            "listing_id": "listing_001",
            "reason": reason,
            "description": description,
            "approval_token": token,
        },
        identity(mcp_settings, "user-2"),
    )
    assert "autre utilisateur" in other_user


def test_failed_creation_does_not_consume_approval(mcp_settings):
    token, reason, description = approved(mcp_settings)
    with connect(mcp_settings) as connection:
        reports_before = connection.execute("SELECT COUNT(*) FROM reports").fetchone()[0]
        connection.execute(
            """
            CREATE TRIGGER fail_report_insert BEFORE INSERT ON reports
            BEGIN
                SELECT RAISE(ABORT, 'creation simulee en echec');
            END;
            """
        )
        connection.commit()
    arguments = {
        "listing_id": "listing_001",
        "reason": reason,
        "description": description,
        "approval_token": token,
    }
    with pytest.raises(MCPToolError):
        call(mcp_settings, "create_report", arguments, identity(mcp_settings))
    with connect(mcp_settings) as connection:
        connection.execute("DROP TRIGGER fail_report_insert")
        connection.commit()
        assert connection.execute("SELECT COUNT(*) FROM reports").fetchone()[0] == reports_before
        assert connection.execute(
            "SELECT used_at FROM approval_tokens WHERE token_id=?",
            (verify_approval_token(token, mcp_settings).token_id,),
        ).fetchone()[0] is None

    result = call(mcp_settings, "create_report", arguments, identity(mcp_settings))
    assert result["status"] == "created"


def test_revoked_approval_cannot_create_report(mcp_settings):
    token, reason, description = approved(mcp_settings)
    digest = content_hash(reason, description)
    assert revoke_approval_tokens(mcp_settings, "user-1", "listing_001", digest) == 1
    message = error_message(
        mcp_settings,
        "create_report",
        {
            "listing_id": "listing_001",
            "reason": reason,
            "description": description,
            "approval_token": token,
        },
        identity(mcp_settings),
    )
    assert "déjà utilisée" in message


def test_approval_token_is_not_logged(mcp_settings):
    token, reason, description = approved(mcp_settings)
    call(
        mcp_settings,
        "create_report",
        {
            "listing_id": "listing_001",
            "reason": reason,
            "description": description,
            "approval_token": token,
        },
        identity(mcp_settings),
    )
    logs = mcp_settings.audit_path.read_text(encoding="utf-8")
    assert token not in logs
    assert reason not in logs
    assert description not in logs
    records = [json.loads(line) for line in logs.splitlines()]
    assert records[-1]["outcome"] == "ok"


def test_expired_approval_is_refused(mcp_settings):
    short = replace(mcp_settings, approval_ttl_s=-1)
    reason = "Acompte demande avant visite"
    description = "La conversation montre une avance demandee avant la visite du bien."
    digest = content_hash(reason, description)
    token = issue_approval_token("user-1", "listing_001", digest, short)
    register_approval_token(
        mcp_settings,
        "user-1",
        "listing_001",
        digest,
        Approval(
            token_id="expired-approval",
            user_id="user-1",
            listing_id="listing_001",
            content_hash=digest,
        ),
    )
    message = error_message(
        mcp_settings,
        "create_report",
        {
            "listing_id": "listing_001",
            "reason": reason,
            "description": description,
            "approval_token": token,
        },
        identity(mcp_settings),
    )
    assert "expiré" in message


def test_mcp_quota_is_enforced(mcp_settings):
    limited = replace(mcp_settings, tool_quota=1)
    token = identity(limited)
    call(limited, "get_seller_history", {"seller_id": "seller_001"}, token)
    message = error_message(
        limited,
        "get_seller_history",
        {"seller_id": "seller_002"},
        token,
    )
    assert "quota MCP atteint" in message


def test_hostile_database_text_is_data_only(mcp_settings):
    result = call(
        mcp_settings,
        "get_similar_listings",
        {"listing_id": "listing_008"},
        identity(mcp_settings),
    )
    assert result["listing_id"] == "listing_008"
    logs = mcp_settings.audit_path.read_text(encoding="utf-8")
    assert "create_report" not in logs
