"""Ingestion idempotente : PDF -> passages -> embeddings -> Qdrant local."""

from __future__ import annotations

import hashlib
import json
import re
import shutil
import unicodedata
import uuid
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

import pymupdf
from qdrant_client import QdrantClient
from qdrant_client.models import Distance, PointStruct, VectorParams

from .config import Settings, get_settings

COLLECTION = "safeannonce_v1"
VECTOR_SIZE = 1024
CHUNK_SIZE = 900
CHUNK_OVERLAP = 150

_embedder = None


@dataclass(frozen=True)
class Chunk:
    text: str
    document_id: str
    page: int
    section: str
    chunk_index: int
    element_id: str
    metadata: dict


def get_embedder(settings: Settings):
    global _embedder
    if _embedder is None:
        from sentence_transformers import SentenceTransformer

        _embedder = SentenceTransformer(settings.embedding_model)
    return _embedder


def slugify(value: str) -> str:
    normalized = unicodedata.normalize("NFKD", value)
    ascii_value = normalized.encode("ascii", "ignore").decode("ascii").lower()
    return re.sub(r"[^a-z0-9]+", "_", ascii_value).strip("_") or "section"


def split_text(text: str, size: int = CHUNK_SIZE, overlap: int = CHUNK_OVERLAP) -> list[str]:
    sentences = [part.strip() for part in re.split(r"(?<=[.!?])\s+", text) if part.strip()]
    chunks: list[str] = []
    current = ""
    for sentence in sentences:
        if len(sentence) > size:
            if current:
                chunks.append(current.strip())
                current = ""
            start = 0
            while start < len(sentence):
                chunks.append(sentence[start : start + size].strip())
                start += size - overlap
            continue
        if len(current) + len(sentence) + 1 <= size:
            current = f"{current} {sentence}".strip()
            continue
        if current:
            chunks.append(current.strip())
            tail_words: list[str] = []
            for word in reversed(current.split()):
                if sum(len(word) + 1 for word in tail_words) + len(word) > overlap:
                    break
                tail_words.insert(0, word)
            current = " ".join(tail_words + [sentence]).strip()
        else:
            current = sentence
    if current:
        chunks.append(current.strip())
    return chunks


def chunk_page(text: str, document_id: str, page: int, metadata: dict) -> list[Chunk]:
    segments: list[tuple[str, list[str]]] = [("Preambule", [])]
    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line:
            continue
        match = re.match(r"^(\d+(?:\.\d+)*\.?)\s+(.+)$", line)
        if match:
            segments.append((f"{match.group(1)} {match.group(2)}", []))
        else:
            segments[-1][1].append(line)

    chunks: list[Chunk] = []
    for section, lines in segments:
        body = " ".join(lines).strip()
        if not body:
            continue
        for index, part in enumerate(split_text(body)):
            long_id = f"{document_id}-p{page:02d}-{slugify(section)}-c{index:02d}"
            element_id = "ev_" + hashlib.sha256(long_id.encode("utf-8")).hexdigest()[:10]
            chunks.append(
                Chunk(
                    text=part,
                    document_id=document_id,
                    page=page,
                    section=section,
                    chunk_index=index,
                    element_id=element_id,
                    metadata={**metadata, "page": page, "section": section},
                )
            )
    return chunks


def compute_index_version(settings: Settings, chunk_params: dict) -> str:
    digest = hashlib.sha256()
    metadata_path = settings.corpus_dir / "metadata.json"
    digest.update(metadata_path.read_bytes())
    for path in sorted((settings.corpus_dir / "src").glob("*.md")):
        digest.update(path.name.encode("utf-8"))
        digest.update(path.read_bytes())
    digest.update(json.dumps(chunk_params, sort_keys=True).encode("utf-8"))
    return digest.hexdigest()


def extract_chunks(settings: Settings) -> tuple[list[Chunk], dict]:
    metadata = {
        item["document_id"]: item
        for item in json.loads((settings.corpus_dir / "metadata.json").read_text(encoding="utf-8"))
    }
    chunks: list[Chunk] = []
    for pdf_path in sorted(settings.corpus_dir.glob("*.pdf")):
        document_id = pdf_path.stem
        info = metadata[document_id]
        with pymupdf.open(pdf_path) as pdf:
            for page_number, page in enumerate(pdf, start=1):
                chunks.extend(
                    chunk_page(
                        page.get_text("text"),
                        document_id,
                        page_number,
                        {
                            "document_id": document_id,
                            "title": info["title"],
                            "version": "v1.0",
                            "categorie": info["categorie"],
                            "type_arnaque": info["type_arnaque"],
                            "groupes_acces_autorises": info["groupes_acces_autorises"],
                            "chunk_index": 0,
                        },
                    )
                )
    params = {
        "chunk_size": CHUNK_SIZE,
        "chunk_overlap": CHUNK_OVERLAP,
        "embedding_model": settings.embedding_model,
        "element_id_scheme": "sha256_10",
    }
    return chunks, params


def make_client(settings: Settings) -> QdrantClient:
    if settings.qdrant_url:
        return QdrantClient(url=settings.qdrant_url)
    settings.qdrant_path.parent.mkdir(parents=True, exist_ok=True)
    return QdrantClient(path=str(settings.qdrant_path))


def build_index(
    settings: Settings | None = None,
    embedder=None,
    client: QdrantClient | None = None,
) -> dict:
    settings = settings or get_settings()
    chunks, params = extract_chunks(settings)
    index_version = compute_index_version(settings, params)
    if client is None:
        if not settings.qdrant_url and settings.qdrant_path.exists():
            shutil.rmtree(settings.qdrant_path)
        client = make_client(settings)
    if client.collection_exists(COLLECTION):
        client.delete_collection(COLLECTION)
    client.create_collection(
        COLLECTION,
        vectors_config=VectorParams(size=VECTOR_SIZE, distance=Distance.COSINE),
    )

    model = embedder or get_embedder(settings)
    texts = [chunk.text for chunk in chunks]
    vectors = model.encode(texts, batch_size=16, show_progress_bar=False)
    namespace = uuid.uuid5(uuid.NAMESPACE_URL, "https://safeannonce.local/chunk")
    points = []
    for chunk, vector in zip(chunks, vectors):
        payload = dict(chunk.metadata)
        payload.update(
            {
                "element_id": chunk.element_id,
                "page": chunk.page,
                "section": chunk.section,
                "text": chunk.text,
                "chunk_index": chunk.chunk_index,
            }
        )
        points.append(
            PointStruct(
                id=str(uuid.uuid5(namespace, chunk.element_id)),
                vector=[float(value) for value in vector],
                payload=payload,
            )
        )
    for start in range(0, len(points), 64):
        client.upsert(COLLECTION, points=points[start : start + 64], wait=True)

    meta = {
        "index_version": index_version,
        "embedding_model": settings.embedding_model,
        "collection": COLLECTION,
        "chunk_size": CHUNK_SIZE,
        "chunk_overlap": CHUNK_OVERLAP,
        "document_count": len({chunk.document_id for chunk in chunks}),
        "point_count": len(points),
        "generated_at": datetime.now(timezone.utc).isoformat(),
    }
    settings.index_meta_path.parent.mkdir(parents=True, exist_ok=True)
    settings.index_meta_path.write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
    return meta
