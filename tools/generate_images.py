import io
import random
import subprocess
from pathlib import Path

import yaml
from PIL import Image, ImageDraw, ImageEnhance, ImageFont, ImageOps

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data" / "images"
TESSERACT = Path(r"C:\Program Files\Tesseract-OCR\tesseract.exe")
TESSDATA = Path(r"C:\Users\user\tessdata")
SIZE = (512, 384)
SEED = 20261120

SPECS = [
    {
        "id": "capture_voiture_prix",
        "kind": "capture_annonce",
        "color": "#a8cfff",
        "lines": ["VOITURE D'OCCASION", "PRIX: 48000 DH", "Contact WhatsApp fictif"],
        "expected_keywords": ["48000", "VOITURE"],
        "duplicate_group": "dup_annonce_voiture",
        "use_vlm": False,
    },
    {
        "id": "capture_telephone_prix",
        "kind": "capture_annonce",
        "color": "#ffe08a",
        "lines": ["TELEPHONE", "PRIX: 2200 DH", "Urgent aujourd'hui"],
        "expected_keywords": ["2200", "TELEPHONE"],
        "duplicate_group": None,
        "use_vlm": False,
    },
    {
        "id": "capture_logement",
        "kind": "capture_annonce",
        "color": "#afe3a1",
        "lines": ["LOCATION", "LOYER: 3500 DH", "Visite possible"],
        "expected_keywords": ["3500", "LOCATION"],
        "duplicate_group": None,
        "use_vlm": False,
    },
    {
        "id": "conversation_acompte",
        "kind": "capture_conversation",
        "color": "#ffb3b3",
        "lines": ["MESSAGERIE", "Versez 300 DH", "avant la visite"],
        "expected_keywords": ["300", "VISITE"],
        "duplicate_group": None,
        "use_vlm": False,
    },
    {
        "id": "conversation_lien",
        "kind": "capture_conversation",
        "color": "#c3a8ff",
        "lines": ["MESSAGERIE", "LIEN DE PAIEMENT", "Livraison Demo"],
        "expected_keywords": ["LIEN", "PAIEMENT"],
        "duplicate_group": None,
        "use_vlm": False,
    },
    {
        "id": "conversation_preuve",
        "kind": "capture_conversation",
        "color": "#9ee6df",
        "lines": ["MESSAGERIE", "VIREMENT 500 DH", "Capture ci-jointe"],
        "expected_keywords": ["VIREMENT", "500"],
        "duplicate_group": None,
        "use_vlm": False,
    },
]


def font(size: int):
    return ImageFont.load_default(size=size)


def background_image(color: str, seed_value: int) -> Image.Image:
    base = tuple(int(color[index : index + 2], 16) for index in (1, 3, 5))
    image = Image.new("RGB", SIZE)
    draw = ImageDraw.Draw(image)
    for y in range(SIZE[1]):
        ratio = y / max(1, SIZE[1] - 1)
        shade = tuple(min(255, int(channel + 45 * ratio)) for channel in base)
        draw.line((0, y, SIZE[0], y), fill=shade)
    generator = random.Random(seed_value)
    tint = tuple(min(255, channel + 35) for channel in base)
    for _ in range(6):
        x = generator.randrange(40, SIZE[0] - 40)
        y = generator.randrange(40, SIZE[1] - 40)
        radius = generator.randrange(18, 42)
        draw.ellipse((x - radius, y - radius, x + radius, y + radius), fill=tint)
    return image


def draw_text(lines: list[str], size: int, color: str, seed_value: int) -> Image.Image:
    image = background_image(color, seed_value)
    draw = ImageDraw.Draw(image)
    draw.rectangle((12, 12, SIZE[0] - 12, SIZE[1] - 12), outline="black", width=5)
    chosen = font(size)
    y = 54
    for line in lines:
        draw.text((38, y), line, fill="black", font=chosen)
        y += size + 28
    return image


def draw_compteur(size: int, color: str, seed_value: int) -> Image.Image:
    image = background_image(color, seed_value)
    draw = ImageDraw.Draw(image)
    draw.rectangle((40, 90, 472, 290), outline="black", width=6, fill="#f2f2f2")
    draw.text((80, 150), "123456", fill="black", font=font(size))
    return image


def draw_voiture(color: str, seed_value: int) -> Image.Image:
    image = background_image(color, seed_value)
    draw = ImageDraw.Draw(image)
    draw.rectangle((60, 190, 450, 285), fill="#3c6e9e", outline="black", width=5)
    draw.polygon([(125, 190), (185, 125), (345, 125), (400, 190)], fill="#3c6e9e", outline="black")
    draw.ellipse((120, 260, 185, 325), fill="black")
    draw.ellipse((330, 260, 395, 325), fill="black")
    return image


def draw_appartement(color: str, seed_value: int) -> Image.Image:
    image = background_image(color, seed_value)
    draw = ImageDraw.Draw(image)
    draw.rectangle((70, 60, 442, 324), outline="black", width=6)
    draw.line((70, 200, 442, 200), fill="black", width=5)
    draw.line((260, 60, 260, 324), fill="black", width=5)
    draw.rectangle((290, 225, 415, 300), outline="black", width=4)
    return image


def ocr_text(path: Path, scale: int) -> str:
    with Image.open(path) as image:
        prepared = ImageOps.grayscale(image)
        prepared = ImageEnhance.Contrast(prepared).enhance(1.8)
        prepared = prepared.resize((prepared.width * scale, prepared.height * scale), Image.Resampling.LANCZOS)
        buffer = io.BytesIO()
        prepared.save(buffer, format="PNG")
    process = subprocess.run(
        [
            str(TESSERACT),
            "stdin",
            "stdout",
            "-l",
            "fra+eng",
            "--psm",
            "6",
            "--tessdata-dir",
            str(TESSDATA),
        ],
        input=buffer.getvalue(),
        capture_output=True,
        timeout=120,
    )
    return process.stdout.decode("utf-8", errors="replace").strip()


def make_duplicate(source: Path, target: Path) -> None:
    with Image.open(source) as image:
        cropped = image.crop((5, 5, image.width - 5, image.height - 5))
        resized = cropped.resize(SIZE, Image.Resampling.LANCZOS)
        resized = ImageEnhance.Contrast(resized).enhance(1.1)
        resized.save(target, "JPEG", quality=72)


def save_with_ocr_validation(spec: dict, image: Image.Image) -> dict:
    path = OUT / f"{spec['id']}.jpg"
    expected = spec.get("expected_keywords", [])
    text = ""
    for attempt in range(3):
        image.save(path, "JPEG", quality=92)
        text = ocr_text(path, 2 + attempt)
        upper = text.upper()
        if not expected or all(keyword.upper() in upper for keyword in expected):
            break
        seed_value = sum(ord(char) for char in spec["id"])
        image = draw_text(spec["lines"], 34 + (attempt + 1) * 6, spec["color"], seed_value)
    missing = [keyword for keyword in expected if keyword.upper() not in text.upper()]
    if missing:
        raise RuntimeError(f"OCR invalide pour {spec['id']} : {missing} ; texte={text!r}")
    return {**spec, "file": path.name, "ocr_text": text}


def main() -> None:
    random.seed(SEED)
    records: list[dict] = []
    for spec in SPECS:
        seed_value = sum(ord(char) for char in spec["id"])
        records.append(save_with_ocr_validation(spec, draw_text(spec["lines"], 38, spec["color"], seed_value)))

    compteur = {
        "id": "photo_compteur",
        "kind": "photo_objet",
        "color": "#b8e0ff",
        "expected_keywords": ["123456"],
        "duplicate_group": None,
        "use_vlm": True,
    }
    seed_value = sum(ord(char) for char in compteur["id"])
    records.append(save_with_ocr_validation(compteur, draw_compteur(62, compteur["color"], seed_value)))

    object_specs = [
        {"id": "photo_voiture", "kind": "photo_objet", "color": "#d9b8ff", "expected_keywords": [], "duplicate_group": "dup_photo_voiture", "use_vlm": True},
        {"id": "photo_appartement", "kind": "photo_objet", "color": "#ffd9a8", "expected_keywords": [], "duplicate_group": None, "use_vlm": True},
    ]
    for record in object_specs:
        path = OUT / f"{record['id']}.jpg"
        seed_value = sum(ord(char) for char in record["id"])
        image = draw_voiture(record["color"], seed_value) if record["id"] == "photo_voiture" else draw_appartement(record["color"], seed_value)
        image.save(path, "JPEG", quality=92)
        records.append({**record, "file": path.name, "ocr_text": ""})

    duplicates = [
        ("capture_voiture_prix", "duplicate_capture_voiture", "capture_annonce", "dup_annonce_voiture"),
        ("photo_voiture", "duplicate_photo_voiture", "photo_objet", "dup_photo_voiture"),
    ]
    for source_id, target_id, kind, group in duplicates:
        target = OUT / f"{target_id}.jpg"
        make_duplicate(OUT / f"{source_id}.jpg", target)
        records.append(
            {
                "id": target_id,
                "kind": kind,
                "file": target.name,
                "expected_keywords": [],
                "duplicate_group": group,
                "use_vlm": kind == "photo_objet",
                "ocr_text": ocr_text(target, 2),
            }
        )

    annotation = {
        "seed": SEED,
        "image_size": list(SIZE),
        "source": "synthetic_pillow",
        "license": "generated_local_no_external_assets",
        "images": records,
    }
    (OUT / "annotations.yaml").write_text(
        yaml.safe_dump(annotation, allow_unicode=True, sort_keys=False),
        encoding="utf-8",
    )
    print(f"Images générées : {len(records)} dans {OUT}")


if __name__ == "__main__":
    main()
