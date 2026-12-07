"""CLI script for Phase 2: Build atomic chunks and display sample chunks."""

import json
from pathlib import Path
import sys

ROOT_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT_DIR))

from src.chunker import run_phase2_chunking


def main() -> None:
    chunks = run_phase2_chunking()
    print(f"Total chunks created: {len(chunks)}")

    # Show 1 Movie sample and 1 Series sample
    movie_sample = next(c for c in chunks if c["metadata"]["type"] == "Movie")
    series_sample = next(c for c in chunks if c["metadata"]["type"] == "Series")

    print("\n=== Sample Chunk 1 (Movie) ===")
    print(json.dumps(movie_sample, ensure_ascii=False, indent=2))

    print("\n=== Sample Chunk 2 (Series) ===")
    print(json.dumps(series_sample, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()

