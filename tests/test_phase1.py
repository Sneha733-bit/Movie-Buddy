"""Phase 1 data loading and cleaning verification tests."""

import json
from pathlib import Path
import pandas as pd

ROOT_DIR = Path(__file__).resolve().parent.parent
PROCESSED_DIR = ROOT_DIR / "Data" / "processed"


def test_processed_files_exist():
    for fname in [
        "titles_clean.csv",
        "where_to_watch_clean.csv",
        "data_dictionary.csv",
        "sources_and_credits.csv",
        "titles_clean.json",
    ]:
        assert (PROCESSED_DIR / fname).is_file(), f"Missing processed file: {fname}"


def test_row_counts():
    titles = pd.read_csv(PROCESSED_DIR / "titles_clean.csv")
    wtw = pd.read_csv(PROCESSED_DIR / "where_to_watch_clean.csv")
    assert len(titles) == 3000
    assert (titles["type"] == "Movie").sum() == 2477
    assert (titles["type"] == "Series").sum() == 523
    assert len(wtw) == 8886


def test_certification_normalized():
    titles = pd.read_csv(PROCESSED_DIR / "titles_clean.csv")
    assert titles["certification_in"].isna().sum() == 0
    assert (titles["certification_in"] == "").sum() == 0
    assert (titles["certification_in"] == "Unknown").sum() == 1226
    assert (titles["certification_in"] == "UA ").sum() == 0


def test_joined_json_structure():
    with (PROCESSED_DIR / "titles_clean.json").open("r", encoding="utf-8") as f:
        records = json.load(f)
    assert len(records) == 3000
    sample = records[0]
    for key in [
        "title_id",
        "title",
        "certification_in",
        "where_to_watch",
        "platform_groups",
        "access_types",
        "tmdb_url",
        "data_as_of",
    ]:
        assert key in sample
    assert any(len(r["where_to_watch"]) > 0 for r in records)

