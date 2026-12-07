"""CLI script for Phase 1: Load, clean, join, and inspect dataset."""

from pathlib import Path
import sys

ROOT_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT_DIR))

from src.data_loader import run_phase1_pipeline


def main() -> None:
    result = run_phase1_pipeline()
    print("=== Phase 1 Row Counts ===")
    for name, count in result["counts"].items():
        print(f"  {name}: {count}")

    print("\n=== Sample Cleaned Titles (First 5 Rows) ===")
    cols = [
        "title_id",
        "type",
        "title",
        "language",
        "release_year",
        "runtime_min",
        "certification_in",
        "intensity",
        "rating",
        "streaming_in",
    ]
    print(result["titles_df"][cols].head(5).to_string(index=False))

    print("\n=== Sample Cleaned Where to Watch (First 5 Rows) ===")
    print(result["wtw_df"].head(5).to_string(index=False))


if __name__ == "__main__":
    main()

