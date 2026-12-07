"""Phase 3: Local CPU FastEmbed (BAAI/bge-small-en-v1.5 ONNX) + persistent ChromaDB."""

from __future__ import annotations

import json
import os
import time
from functools import lru_cache
from pathlib import Path
from typing import Any

import chromadb
from dotenv import load_dotenv
from fastembed import TextEmbedding

load_dotenv()

ROOT_DIR = Path(__file__).resolve().parent.parent
DEFAULT_CHUNKS_PATH = ROOT_DIR / "Data" / "processed" / "chunks.json"

_chroma_env = os.getenv("CHROMA_DIR", "").strip()
DEFAULT_CHROMA_DIR = (
    (Path(_chroma_env) if Path(_chroma_env).is_absolute() else ROOT_DIR / _chroma_env)
    if _chroma_env
    else ROOT_DIR / "Data" / "chroma"
)
COLLECTION_NAME = os.getenv("CHROMA_COLLECTION", "movie_buddy_titles").strip() or "movie_buddy_titles"
EMBEDDING_MODEL = os.getenv("EMBEDDING_MODEL", "BAAI/bge-small-en-v1.5").strip() or "BAAI/bge-small-en-v1.5"


@lru_cache(maxsize=1)
def get_embedding_model() -> TextEmbedding:
    """Load FastEmbed ONNX model once as a singleton (CPU, no PyTorch)."""
    return TextEmbedding(model_name=EMBEDDING_MODEL)


def get_chroma_client(chroma_dir: Path = DEFAULT_CHROMA_DIR) -> chromadb.PersistentClient:
    """Return a persistent ChromaDB client stored under Data/chroma/."""
    chroma_dir.mkdir(parents=True, exist_ok=True)
    return chromadb.PersistentClient(path=str(chroma_dir))


def get_collection(chroma_dir: Path = DEFAULT_CHROMA_DIR):
    """Get or create the movie_buddy_titles collection with cosine similarity."""
    client = get_chroma_client(chroma_dir)
    return client.get_or_create_collection(
        name=COLLECTION_NAME,
        metadata={"hnsw:space": "cosine"},
    )


def ingest_chunks(
    chunks_path: Path = DEFAULT_CHUNKS_PATH,
    chroma_dir: Path = DEFAULT_CHROMA_DIR,
    batch_size: int = 128,
) -> dict[str, Any]:
    """Embed all chunks from chunks.json and upsert into local ChromaDB."""
    t0 = time.perf_counter()
    with chunks_path.open("r", encoding="utf-8") as f:
        chunks = json.load(f)

    model = get_embedding_model()
    collection = get_collection(chroma_dir)

    total = len(chunks)
    for start in range(0, total, batch_size):
        batch = chunks[start : start + batch_size]
        ids = [c["id"] for c in batch]
        docs = [c["document"] for c in batch]
        metas = [c["metadata"] for c in batch]
        embeddings = [vec.tolist() for vec in model.embed(docs)]
        collection.upsert(
            ids=ids,
            embeddings=embeddings,
            documents=docs,
            metadatas=metas,
        )

    elapsed = round(time.perf_counter() - t0, 2)
    return {
        "total_ingested": total,
        "collection_count": collection.count(),
        "chroma_dir": str(chroma_dir),
        "elapsed_seconds": elapsed,
    }


def query_similar(
    query_text: str,
    n_results: int = 5,
    where: dict[str, Any] | None = None,
    chroma_dir: Path = DEFAULT_CHROMA_DIR,
) -> dict[str, Any]:
    """Embed a query string with FastEmbed and query ChromaDB."""
    model = get_embedding_model()
    collection = get_collection(chroma_dir)
    query_vec = next(model.embed([query_text])).tolist()
    kwargs: dict[str, Any] = {
        "query_embeddings": [query_vec],
        "n_results": n_results,
        "include": ["documents", "metadatas", "distances"],
    }
    if where:
        kwargs["where"] = where
    return collection.query(**kwargs)

