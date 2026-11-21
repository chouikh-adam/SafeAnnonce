"""Interface de génération de texte remplaçable (V1 : Ollama local)."""

from __future__ import annotations

import json
import urllib.request
from typing import Protocol, runtime_checkable

from .config import Settings


class BudgetExceeded(RuntimeError):
    """Levée quand le budget d'appels modèle est épuisé."""


class CallCounter:
    def __init__(self, max_calls: int) -> None:
        self.max_calls = max_calls
        self.calls = 0

    def consume(self) -> None:
        if self.calls >= self.max_calls:
            raise BudgetExceeded(f"budget modèle dépassé : {self.calls}/{self.max_calls}")
        self.calls += 1


@runtime_checkable
class TextBackend(Protocol):
    name: str

    def generate(self, messages: list[dict[str, str]], options: dict) -> str:
        ...


class OllamaBackend:
    name = "ollama"

    def __init__(self, settings: Settings) -> None:
        self.host = settings.ollama_host.rstrip("/")
        self.model = settings.ollama_model
        self.timeout = settings.request_timeout_s

    def generate(self, messages: list[dict[str, str]], options: dict) -> str:
        payload = {
            "model": self.model,
            "messages": messages,
            "stream": False,
            "format": "json",
            "options": options,
        }
        request = urllib.request.Request(
            f"{self.host}/api/chat",
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(request, timeout=self.timeout) as response:
            body = json.loads(response.read().decode("utf-8"))
        return body["message"]["content"]


class FakeBackend:
    """Backend déterministe pour les tests : aucune dépendance au réseau."""

    name = "fake"

    def __init__(self, responses: list[str]) -> None:
        self.responses = list(responses)
        self.calls: list[list[dict[str, str]]] = []

    def generate(self, messages: list[dict[str, str]], options: dict) -> str:
        self.calls.append(messages)
        if not self.responses:
            raise AssertionError("FakeBackend a épuisé ses réponses")
        return self.responses.pop(0)


class BudgetedBackend:
    """Décorateur qui compte et limite les appels modèle par demande."""

    def __init__(self, backend: TextBackend, max_calls: int, counter: CallCounter | None = None) -> None:
        self.backend = backend
        self.counter = counter or CallCounter(max_calls)

    @property
    def calls(self) -> int:
        return self.counter.calls

    @property
    def name(self) -> str:
        return self.backend.name

    def generate(self, messages: list[dict[str, str]], options: dict) -> str:
        self.counter.consume()
        return self.backend.generate(messages, options)
