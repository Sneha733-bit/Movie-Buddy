"""Phase 3 vector database & FastEmbed verification tests."""

from pathlib import Path
import time

from src.vector_store import DEFAULT_CHROMA_DIR, get_collection, query_similar


def test_chroma_persisted_in_data_chroma():
    assert DEFAULT_CHROMA_DIR.is_dir(), "Data/chroma directory must exist"
    assert (DEFAULT_CHROMA_DIR / "chroma.sqlite3").is_file(), "ChromaDB sqlite file missing"


def test_collection_count_is_3000():
    col = get_collection()
    assert col.count() == 3000


def test_semantic_query_and_metadata_filter():
    # Warm model first, then measure query latency
    _ = query_similar("warm up", n_results=1)
    t0 = time.perf_counter()
    res = query_similar(
        "cozy college friendship movie",
        n_results=5,
        where={"type": "Movie"},
    )
    elapsed_ms = (time.perf_counter() - t0) * 1000
    assert len(res["ids"][0]) == 5
    assert all(m["type"] == "Movie" for m in res["metadatas"][0])
    assert elapsed_ms < 500, f"Query too slow: {elapsed_ms:.1f} ms"

