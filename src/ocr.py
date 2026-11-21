import io
import math
import re
import subprocess
import time
from dataclasses import dataclass
from pathlib import Path

from PIL import Image, ImageEnhance, ImageOps

from .config import Settings, get_settings


@dataclass(frozen=True)
class OcrResult:
    text: str
    fields: dict[str, str]
    quality: str
    latency_ms: int


def _preprocess(path: Path) -> bytes:
    with Image.open(path) as image:
        prepared = ImageOps.grayscale(image)
        prepared = ImageEnhance.Contrast(prepared).enhance(1.8)
        if prepared.width < 900:
            scale = math.ceil(900 / prepared.width)
            prepared = prepared.resize(
                (prepared.width * scale, prepared.height * scale),
                Image.Resampling.LANCZOS,
            )
        buffer = io.BytesIO()
        prepared.save(buffer, format="PNG")
        return buffer.getvalue()


def extract_fields(text: str) -> dict[str, str]:
    fields: dict[str, str] = {}
    price = re.search(r"(?:PRIX|LOYER|MONTANT)[^0-9]{0,12}(\d[\d\s]*)\s*(?:DH|DIRHAMS?)?", text, re.I)
    if price:
        fields["prix"] = re.sub(r"\s+", "", price.group(1))
    advance = re.search(r"(?:VERSEZ|PAIEZ|VIREMENT|AVANCE)[^0-9]{0,12}(\d[\d\s]*)\s*(?:DH|DIRHAMS?)?", text, re.I)
    if advance:
        fields["montant"] = re.sub(r"\s+", "", advance.group(1))
    channel = re.search(r"WHATSAPP|INSTAGRAM|MESSAGERIE|SMS", text, re.I)
    if channel:
        fields["canal"] = channel.group(0).capitalize()
    if re.search(r"URGENT|AUJOURD'HUI|MAINTENANT|DERNIER PRIX|AVANT LA VISITE", text, re.I):
        fields["urgence"] = "oui"
    link = re.search(r"HTTPS?://\S+|[A-Z0-9.-]+\.LOCAL", text, re.I)
    if link:
        fields["lien"] = link.group(0)
    return fields


def analyze_image(path: Path, settings: Settings | None = None) -> OcrResult:
    settings = settings or get_settings()
    started = time.perf_counter()
    process = subprocess.run(
        [
            str(settings.tesseract_path),
            "stdin",
            "stdout",
            "-l",
            "fra+eng",
            "--psm",
            "6",
            "--tessdata-dir",
            str(settings.tessdata_dir),
        ],
        input=_preprocess(path),
        capture_output=True,
        timeout=120,
    )
    text = process.stdout.decode("utf-8", errors="replace").replace("\r", "").strip()
    content_tokens = re.findall(r"\w+", text, flags=re.UNICODE)
    quality = "usable" if len(content_tokens) >= 3 else "low"
    return OcrResult(
        text=text,
        fields=extract_fields(text),
        quality=quality,
        latency_ms=int((time.perf_counter() - started) * 1000),
    )


def should_use_vlm(kind: str, result: OcrResult) -> bool:
    if kind == "photo_objet":
        return True
    if not result.text.strip() or result.quality == "low":
        return True
    return False
