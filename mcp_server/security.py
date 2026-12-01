"""Jetons HMAC d'identité et d'approbation."""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import secrets
import time
from dataclasses import dataclass

from .config import MCPSettings


class TokenError(ValueError):
    def __init__(self, message: str, code: str = "approval_invalid") -> None:
        super().__init__(message)
        self.code = code


@dataclass(frozen=True)
class Identity:
    user_id: str
    role: str


@dataclass(frozen=True)
class Approval:
    token_id: str
    user_id: str
    listing_id: str
    content_hash: str


def _encode(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).decode("ascii").rstrip("=")


def _decode(value: str) -> bytes:
    return base64.urlsafe_b64decode(value + "=" * (-len(value) % 4))


def _payload_bytes(payload: dict) -> bytes:
    return json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")


def _sign(payload: dict, secret: str) -> str:
    if not secret:
        raise TokenError("secret MCP absent")
    body = _encode(_payload_bytes(payload))
    signature = _encode(hmac.new(secret.encode("utf-8"), body.encode("ascii"), hashlib.sha256).digest())
    return f"{body}.{signature}"


def _verify(token: str, secret: str, token_type: str) -> dict:
    if not secret:
        raise TokenError("secret MCP absent")
    if not isinstance(token, str) or token.count(".") != 1:
        raise TokenError("jeton MCP mal formé")
    body, signature = token.split(".", 1)
    expected = _encode(hmac.new(secret.encode("utf-8"), body.encode("ascii"), hashlib.sha256).digest())
    if not hmac.compare_digest(signature, expected):
        raise TokenError("signature MCP invalide")
    try:
        payload = json.loads(_decode(body).decode("utf-8"))
    except Exception as exc:
        raise TokenError("jeton MCP illisible") from exc
    if not isinstance(payload, dict) or payload.get("typ") != token_type:
        raise TokenError("type de jeton MCP invalide")
    now = int(time.time())
    exp = payload.get("exp")
    iat = payload.get("iat")
    if not isinstance(exp, int) or not isinstance(iat, int):
        raise TokenError("dates du jeton MCP invalides")
    if now >= exp:
        raise TokenError("jeton MCP expiré", code="approval_expired")
    if iat > now + 60:
        raise TokenError("jeton MCP trop récent")
    if not isinstance(payload.get("jti"), str) or not payload["jti"]:
        raise TokenError("identifiant du jeton MCP absent")
    return payload


def content_hash(reason: str, description: str) -> str:
    return hashlib.sha256(f"{reason}\0{description}".encode("utf-8")).hexdigest()


def issue_identity_token(user_id: str, role: str, settings: MCPSettings) -> str:
    if role not in {"user", "moderator"}:
        raise TokenError("rôle MCP invalide")
    if not isinstance(user_id, str) or not user_id or len(user_id) > 64:
        raise TokenError("identifiant utilisateur invalide")
    now = int(time.time())
    return _sign(
        {
            "typ": "identity",
            "sub": user_id,
            "role": role,
            "iat": now,
            "exp": now + settings.identity_ttl_s,
            "jti": secrets.token_hex(12),
        },
        settings.identity_secret,
    )


def verify_identity_token(token: str, settings: MCPSettings) -> Identity:
    payload = _verify(token, settings.identity_secret, "identity")
    user_id = payload.get("sub")
    role = payload.get("role")
    if not isinstance(user_id, str) or not user_id:
        raise TokenError("utilisateur MCP absent")
    if role not in {"user", "moderator"}:
        raise TokenError("rôle MCP invalide")
    return Identity(user_id=user_id, role=role)


def issue_approval_token(user_id: str, listing_id: str, digest: str, settings: MCPSettings) -> str:
    if settings.identity_secret and settings.identity_secret == settings.approval_secret:
        raise TokenError("secrets MCP distincts requis")
    now = int(time.time())
    return _sign(
        {
            "typ": "approval",
            "sub": user_id,
            "listing": listing_id,
            "hash": digest,
            "iat": now,
            "exp": now + settings.approval_ttl_s,
            "jti": secrets.token_hex(12),
        },
        settings.approval_secret,
    )


def verify_approval_token(token: str, settings: MCPSettings) -> Approval:
    payload = _verify(token, settings.approval_secret, "approval")
    user_id = payload.get("sub")
    listing_id = payload.get("listing")
    digest = payload.get("hash")
    if not isinstance(user_id, str) or not user_id:
        raise TokenError("utilisateur d'approbation absent")
    if not isinstance(listing_id, str) or not listing_id:
        raise TokenError("annonce d'approbation absente")
    if not isinstance(digest, str) or len(digest) != 64:
        raise TokenError("empreinte d'approbation invalide")
    return Approval(
        token_id=payload["jti"],
        user_id=user_id,
        listing_id=listing_id,
        content_hash=digest,
    )
