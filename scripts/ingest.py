"""CLI script for Phase 3: Embed all 3,000 chunks into Data/chroma/ and run sanity query."""

from pathlib import Path
import sys
import time

ROOT_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT_DIR))

from src.vector_store import ingest_chunks, query_similar


def main() -> None:
    print("Starting Phase 3 ingestion (FastEmbed BAAI/bge-small-en-v1.5 -> Data/chroma)...")
    stats = ingest_chunks()
    print("Ingestion complete:", stats)

    t0 = time.perf_counter()
    res = query_similar("cozy college friendship movie", n_results=5)
    q_ms = round((time.perf_counter() - t0) * 1000, 1)
    print(f"\nSanity query ('cozy college friendship movie') in {q_ms} ms:")
    for tid, meta, dist in zip(
        res["ids"][0], res["metadatas"][0], res["distances"][0]
    ):
        print(
            f"  - {tid}: {meta['title']} ({meta['release_year']}, {meta['language']}, "
            f"{meta['type']}, dist={dist:.4f})"
        )


if __name__ == "__main__":
    main()

