import base64
import io
import json
import time
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol, runtime_checkable

from PIL import Image

from .backend import CallCounter
from .config import Settings, get_settings


@dataclass(frozen=True)
class VisualResponse:
    text: str
    latency_ms: int
    prompt_tokens: int | None
    generated_tokens: int | None
    size: tuple[int, int]


@runtime_checkable
class VisualBackend(Protocol):
    name: str

    def describe(self, path: Path, focus: str) -> VisualResponse:
        ...


class OllamaVisualBackend:
    name = "ollama_visual"

    def __init__(self, settings: Settings | None = None) -> None:
        self.settings = settings or get_settings()
        self.host = self.settings.ollama_host.rstrip("/")

    def describe(self, path: Path, focus: str) -> VisualResponse:
        with Image.open(path) as image:
            prepared = image.convert("RGB")
            prepared.thumbnail((self.settings.visual_max_side, self.settings.visual_max_side), Image.Resampling.LANCZOS)
            size = prepared.size
            buffer = io.BytesIO()
            prepared.save(buffer, format="JPEG", quality=90)
        encoded = base64.b64encode(buffer.getvalue()).decode("ascii")
        payload = {
            "model": self.settings.ollama_model,
            "messages": [
                {
                    "role": "user",
                    "content": focus,
                    "images": [encoded],
                }
            ],
            "stream": False,
            "keep_alive": "5m",
            "options": {
                "temperature": 0,
                "num_ctx": self.settings.ollama_num_ctx,
                "num_predict": self.settings.visual_num_predict,
            },
        }
        request = urllib.request.Request(
            f"{self.host}/api/chat",
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        started = time.perf_counter()
        with urllib.request.urlopen(request, timeout=self.settings.visual_request_timeout_s) as response:
            body = json.loads(response.read().decode("utf-8"))
        return VisualResponse(
            text=body["message"]["content"].strip(),
            latency_ms=int((time.perf_counter() - started) * 1000),
            prompt_tokens=body.get("prompt_eval_count"),
            generated_tokens=body.get("eval_count"),
            size=size,
        )


class FakeVisualBackend:
    name = "fake_visual"
    fallback = "Une voiture bleue est visible. Le compteur affiche 123456."

    def __init__(self, responses: list[str] | None = None) -> None:
        self.responses = list(responses or [self.fallback])
        self.paths: list[Path] = []

    def describe(self, path: Path, focus: str) -> VisualResponse:
        self.paths.append(path)
        text = self.responses.pop(0) if self.responses else self.fallback
        return VisualResponse(
            text=text,
            latency_ms=1,
            prompt_tokens=0,
            generated_tokens=0,
            size=(self._width(path), self._height(path)),
        )

    @staticmethod
    def _width(path: Path) -> int:
        with Image.open(path) as image:
            return image.width

    @staticmethod
    def _height(path: Path) -> int:
        with Image.open(path) as image:
            return image.height


class BudgetedVisualBackend:
    name = "budgeted_visual"

    def __init__(self, backend: VisualBackend, counter: CallCounter) -> None:
        self.backend = backend
        self.counter = counter

    def describe(self, path: Path, focus: str) -> VisualResponse:
        self.counter.consume()
        return self.backend.describe(path, focus)
