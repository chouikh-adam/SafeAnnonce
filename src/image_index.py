import hashlib
import json
import uuid
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import yaml
from PIL import Image
from qdrant_client.models import Distance, PointStruct, VectorParams

from .config import Settings, get_settings
from .ingestion import make_client

IMAGE_COLLECTION = "safeannonce_v2_images"
HASH_SIZE = 16
HIGHFREQ_FACTOR = 4
DUPLICATE_MAX_DISTANCE = 17


@dataclass(frozen=True)
class ImageRecord:
    image_id: str
    path: Path
    kind: str
    ocr_text: str
    duplicate_group: str | None
    use_vlm: bool
    phash: str


def _dct_matrix(size: int) -> np.ndarray:
    values = np.arange(size)
    matrix = np.cos((np.pi / size) * (values[:, None] + 0.5) * values[None, :])
    matrix[0] *= 1 / np.sqrt(2)
    return matrix * np.sqrt(2 / size)


def phash(path: Path | str, hash_size: int = HASH_SIZE, highfreq_factor: int = HIGHFREQ_FACTOR) -> str:
    with Image.open(path) as image:
        side = hash_size * highfreq_factor
        pixels = np.asarray(
            image.convert("L").resize((side, side), Image.Resampling.LANCZOS),
            dtype=np.float32,
        )
    matrix = _dct_matrix(side)
    low = (matrix @ pixels @ matrix.T)[:hash_size, :hash_size]
    bits = (low > np.median(low[1:])).flatten()
    packed = 0
    for bit in bits:
        packed = (packed << 1) | int(bit)
    return f"{packed:0{hash_size * hash_size // 4}x}"


def hamming_distance(left: str, right: str) -> int:
    if len(left) != len(right):
        raise ValueError("phash de tailles différentes")
    return (int(left, 16) ^ int(right, 16)).bit_count()


def load_annotations(settings: Settings | None = None) -> dict:
    settings = settings or get_settings()
    path = settings.image_dir / "annotations.yaml"
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def load_image_records(settings: Settings | None = None) -> list[ImageRecord]:
    settings = settings or get_settings()
    annotations = load_annotations(settings)
    records = []
    for item in annotations["images"]:
        path = settings.image_dir / item["file"]
        records.append(
            ImageRecord(
                image_id=item["id"],
                path=path,
                kind=item["kind"],
                ocr_text=item.get("ocr_text", ""),
                duplicate_group=item.get("duplicate_group"),
                use_vlm=bool(item.get("use_vlm", False)),
                phash=phash(path),
            )
        )
    return records


def find_duplicate_pairs(records: list[ImageRecord], max_distance: int = DUPLICATE_MAX_DISTANCE) -> list[dict]:
    pairs = []
    for index, left in enumerate(records):
        for right in records[index + 1 :]:
            distance = hamming_distance(left.phash, right.phash)
            if distance <= max_distance:
                pairs.append(
                    {
                        "left": left.image_id,
                        "right": right.image_id,
                        "distance": distance,
                        "same_group": left.duplicate_group is not None
                        and left.duplicate_group == right.duplicate_group,
                    }
                )
    return pairs


def get_clip_encoder(settings: Settings | None = None):
    return get_clip_image_encoder(settings)


def get_clip_image_encoder(settings: Settings | None = None):
    settings = settings or get_settings()
    from sentence_transformers import SentenceTransformer

    return SentenceTransformer(settings.clip_image_model)


def get_clip_text_encoder(settings: Settings | None = None):
    settings = settings or get_settings()
    from sentence_transformers import SentenceTransformer

    return SentenceTransformer(settings.clip_text_model)


def build_image_index(
    settings: Settings | None = None,
    encoder=None,
    client=None,
) -> dict:
    settings = settings or get_settings()
    records = load_image_records(settings)
    model = encoder or get_clip_image_encoder(settings)
    images = []
    for record in records:
        with Image.open(record.path) as image:
            images.append(image.convert("RGB"))
    vectors = model.encode(images, batch_size=16, convert_to_numpy=True, show_progress_bar=False)
    client = client or make_client(settings)
    if client.collection_exists(IMAGE_COLLECTION):
        client.delete_collection(IMAGE_COLLECTION)
    client.create_collection(
        IMAGE_COLLECTION,
        vectors_config=VectorParams(size=len(vectors[0]), distance=Distance.COSINE),
    )
    namespace = uuid.uuid5(uuid.NAMESPACE_URL, "https://safeannonce.local/image")
    for record, vector in zip(records, vectors):
        client.upsert(
            IMAGE_COLLECTION,
            points=[
                PointStruct(
                    id=str(uuid.uuid5(namespace, record.image_id)),
                    vector=[float(value) for value in vector],
                    payload={
                        "image_id": record.image_id,
                        "file": record.path.name,
                        "kind": record.kind,
                        "ocr_text": record.ocr_text,
                        "duplicate_group": record.duplicate_group,
                        "use_vlm": record.use_vlm,
                        "phash": record.phash,
                    },
                )
            ],
            wait=True,
        )
    digest = hashlib.sha256()
    for record in records:
        digest.update(record.image_id.encode("utf-8"))
        digest.update(record.phash.encode("utf-8"))
    digest.update(settings.clip_image_model.encode("utf-8"))
    digest.update(settings.clip_text_model.encode("utf-8"))
    meta = {
        "index_version": digest.hexdigest(),
        "collection": IMAGE_COLLECTION,
        "clip_model": settings.clip_image_model,
        "clip_image_model": settings.clip_image_model,
        "clip_text_model": settings.clip_text_model,
        "image_count": len(records),
    }
    settings.image_index_meta_path.parent.mkdir(parents=True, exist_ok=True)
    settings.image_index_meta_path.write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
    return meta


def load_image_index_version(settings: Settings | None = None) -> str | None:
    settings = settings or get_settings()
    if not settings.image_index_meta_path.exists():
        return None
    return json.loads(settings.image_index_meta_path.read_text(encoding="utf-8")).get("index_version")
