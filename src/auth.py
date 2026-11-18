"""Résolution du rôle à partir de la clé d'API fournie en en-tête."""

from __future__ import annotations

from .config import Settings


class InvalidApiKey(ValueError):
    pass


def resolve_role(api_key: str | None, settings: Settings) -> str:
    if not api_key:
        raise InvalidApiKey("clé d'API absente")
    role = settings.api_keys.get(api_key)
    if role is None:
        raise InvalidApiKey("clé d'API invalide")
    return role
