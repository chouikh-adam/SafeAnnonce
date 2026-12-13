"""Configuration centralisée : lecture de .env, chemins et budgets V1."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
load_dotenv(ROOT / ".env")


def _path(name: str, default: str) -> Path:
    value = Path(os.getenv(name, default))
    return value if value.is_absolute() else ROOT / value


def _int(name: str, default: int) -> int:
    return int(os.getenv(name, str(default)))


def _float(name: str, default: float) -> float:
    return float(os.getenv(name, str(default)))


def _bool(name: str, default: bool) -> bool:
    return os.getenv(name, str(default)).strip().lower() in ("1", "true", "yes", "on")

def _required(name: str) -> str:
    value = os.getenv(name, "").strip()
    if not value:
        raise RuntimeError(f"Variable d'environnement obligatoire manquante : {name}")
    return value


@dataclass(frozen=True)
class Settings:
    app_env: str
    api_host: str
    api_port: int
    ollama_host: str
    ollama_model: str
    embedding_model: str
    qdrant_path: Path
    qdrant_url: str
    corpus_dir: Path
    prompt_dir: Path
    log_path: Path
    index_meta_path: Path
    api_key_user: str
    api_key_moderator: str
    max_question_chars: int
    max_model_calls: int
    request_timeout_s: int
    ollama_num_ctx: int
    ollama_num_predict: int
    retrieval_top_k: int
    min_retrieval_score: float
    use_model_evidence_check: bool
    image_dir: Path
    image_index_meta_path: Path
    clip_model: str
    clip_image_model: str
    clip_text_model: str
    tesseract_path: Path
    tessdata_dir: Path
    visual_max_side: int
    visual_num_predict: int
    visual_request_timeout_s: int
    max_vlm_calls: int
    reranker_mode: str
    reranker_base_model: str
    reranker_ft_path: Path
    reranker_candidate_k: int
    reranker_max_length: int
    reranker_batch_size: int
    use_image_rrf: bool
    mcp_identity_secret: str
    mcp_approval_secret: str
    drafts_db_path: Path
    checkpoint_db_path: Path
    max_mcp_calls: int
    max_graph_steps: int

    @property
    def api_keys(self) -> dict[str, str]:
        return {
            self.api_key_user: "user",
            self.api_key_moderator: "moderator",
        }


def get_settings() -> Settings:
    return Settings(
        app_env=os.getenv("APP_ENV", "dev"),
        api_host=os.getenv("API_HOST", "127.0.0.1"),
        api_port=_int("API_PORT", 8000),
        ollama_host=os.getenv("OLLAMA_HOST", "http://127.0.0.1:11434"),
        ollama_model=os.getenv("OLLAMA_MODEL", "qwen2.5vl:3b"),
        embedding_model=os.getenv("EMBEDDING_MODEL", "BAAI/bge-m3"),
        qdrant_path=_path("QDRANT_LOCAL_PATH", "./data/qdrant"),
        qdrant_url=os.getenv("QDRANT_URL", "").strip(),
        corpus_dir=ROOT / "corpus",
        prompt_dir=ROOT / "prompts",
        log_path=_path("LOG_PATH", "./logs/runs.jsonl"),
        index_meta_path=_path("INDEX_META_PATH", "./data/index_meta.json"),
        api_key_user=_required("API_KEY_USER"),
        api_key_moderator=_required("API_KEY_MODERATOR"),
        max_question_chars=_int("MAX_QUESTION_CHARS", 600),
        max_model_calls=_int("MAX_MODEL_CALLS", 6),
        request_timeout_s=_int("REQUEST_TIMEOUT_S", 60),
        ollama_num_ctx=_int("OLLAMA_NUM_CTX", 768),
        ollama_num_predict=_int("OLLAMA_NUM_PREDICT", 120),
        retrieval_top_k=_int("RETRIEVAL_TOP_K", 8),
        min_retrieval_score=_float("MIN_RETRIEVAL_SCORE", 0.45),
        use_model_evidence_check=_bool("USE_MODEL_EVIDENCE_CHECK", False),
        image_dir=_path("IMAGE_DIR", "./data/images"),
        image_index_meta_path=_path("IMAGE_INDEX_META_PATH", "./data/image_index_meta.json"),
        clip_model=os.getenv("CLIP_MODEL", "sentence-transformers/clip-ViT-B-32"),
        clip_image_model=os.getenv("CLIP_IMAGE_MODEL", "sentence-transformers/clip-ViT-B-32"),
        clip_text_model=os.getenv("CLIP_TEXT_MODEL", "sentence-transformers/clip-ViT-B-32-multilingual-v1"),
        tesseract_path=_path("TESSERACT_PATH", r"C:\Program Files\Tesseract-OCR\tesseract.exe"),
        tessdata_dir=_path("TESSDATA_DIR", r"C:\Program Files\Tesseract-OCR\tessdata"),
        visual_max_side=_int("VISUAL_MAX_SIDE", 512),
        visual_num_predict=_int("VISUAL_NUM_PREDICT", 120),
        visual_request_timeout_s=_int("VISUAL_REQUEST_TIMEOUT_S", 150),
        max_vlm_calls=_int("MAX_VLM_CALLS", 1),
        reranker_mode=os.getenv("RERANKER_MODE", "none").strip().lower(),
        reranker_base_model=os.getenv(
            "RERANKER_BASE_MODEL", "cross-encoder/mmarco-mMiniLMv2-L12-H384-v1"
        ),
        reranker_ft_path=_path("RERANKER_FT_PATH", "./models/reranker_ft_v1"),
        reranker_candidate_k=_int("RERANKER_CANDIDATE_K", 20),
        reranker_max_length=_int("RERANKER_MAX_LENGTH", 256),
        reranker_batch_size=_int("RERANKER_BATCH_SIZE", 16),
        use_image_rrf=_bool("USE_IMAGE_RRF", True),
        mcp_identity_secret=_required("MCP_IDENTITY_SECRET"),
        mcp_approval_secret=_required("MCP_APPROVAL_SECRET"),
        drafts_db_path=_path("V3_DRAFTS_DB_PATH", "./data/sqlite/safeannonce_v3.db"),
        checkpoint_db_path=_path("V3_CHECKPOINT_DB_PATH", "./data/sqlite/safeannonce_checkpoints.db"),
        max_mcp_calls=_int("MAX_MCP_CALLS", 3),
        max_graph_steps=_int("MAX_GRAPH_STEPS", 20),
    )
