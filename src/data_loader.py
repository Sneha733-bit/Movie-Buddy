"""Phase 1: Load and clean Movie Buddy Excel workbook according to the Data dictionary."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pandas as pd

ROOT_DIR = Path(__file__).resolve().parent.parent
DEFAULT_XLSX_PATH = ROOT_DIR / "Data" / "movie_buddy_starter_3000.xlsx"
DEFAULT_PROCESSED_DIR = ROOT_DIR / "Data" / "processed"

INT_COLUMNS = ["release_year", "runtime_min", "seasons", "episodes", "vote_count"]
FLOAT_COLUMNS = ["binge_hours", "rating", "popularity"]
BOOL_COLUMNS = ["free_to_watch", "has_plot"]


def _clean_str(val: Any) -> str:
    if pd.isna(val):
        return ""
    return str(val).strip()


def _to_bool(val: Any) -> bool:
    if pd.isna(val):
        return False
    if isinstance(val, bool):
        return val
    s = str(val).strip().lower()
    return s in {"1", "true", "yes", "1.0"}


def _to_int_or_none(val: Any) -> int | None:
    if pd.isna(val) or str(val).strip() == "":
        return None
    return int(round(float(val)))


def _to_float_or_none(val: Any) -> float | None:
    if pd.isna(val) or str(val).strip() == "":
        return None
    return float(val)


def clean_titles_df(df: pd.DataFrame) -> pd.DataFrame:
    """Clean and normalize the Titles sheet per the Data dictionary."""
    df = df.copy()
    df.columns = [str(c).strip() for c in df.columns]

    for col in df.columns:
        if col not in INT_COLUMNS + FLOAT_COLUMNS + BOOL_COLUMNS:
            df[col] = df[col].apply(_clean_str)

    # Empty certification_in must be 'Unknown', never assumed safe or unsafe; strip whitespace.
    df["certification_in"] = df["certification_in"].apply(
        lambda v: _clean_str(v) or "Unknown"
    )

    for col in INT_COLUMNS:
        if col in df.columns:
            df[col] = pd.array([_to_int_or_none(v) for v in df[col]], dtype="Int64")

    for col in FLOAT_COLUMNS:
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors="coerce")

    for col in BOOL_COLUMNS:
        if col in df.columns:
            df[col] = df[col].apply(_to_bool)

    # Defensive fallbacks for hook and search_text
    if "hook" in df.columns and "overview" in df.columns:
        df["hook"] = df.apply(
            lambda r: r["hook"] if r["hook"] else r["overview"].split(".")[0].strip(),
            axis=1,
        )
    if "search_text" in df.columns:
        df["search_text"] = df.apply(
            lambda r: r["search_text"]
            if r["search_text"]
            else f"{r['title']} ({r['release_year']}). {r['language']} {r['type']}. "
            f"Genres: {r['genres']}. Keywords: {r['keywords']}. {r['hook']} {r['overview']}",
            axis=1,
        )

    return df


def clean_where_to_watch_df(df: pd.DataFrame) -> pd.DataFrame:
    """Clean and normalize the Where to watch sheet per the Data dictionary."""
    df = df.copy()
    df.columns = [str(c).strip() for c in df.columns]

    for col in df.columns:
        df[col] = df[col].apply(_clean_str)

    # Ensure platform_group is always populated for clean platform filtering
    df["platform_group"] = df.apply(
        lambda r: r["platform_group"] if r["platform_group"] else r["platform"],
        axis=1,
    )
    return df


def clean_reference_sheet_df(df: pd.DataFrame) -> pd.DataFrame:
    """Clean Data dictionary and Sources and credits sheets."""
    df = df.copy()
    df.columns = [str(c).strip() for c in df.columns]
    for col in df.columns:
        df[col] = df[col].apply(_clean_str)
    return df.dropna(how="all")


def build_joined_records(
    titles_df: pd.DataFrame, wtw_df: pd.DataFrame
) -> list[dict[str, Any]]:
    """Join cleaned Titles with grouped Where to watch availability by title_id."""
    wtw_grouped: dict[str, list[dict[str, str]]] = {}
    for _, row in wtw_df.iterrows():
        tid = row["title_id"]
        entry = {
            "platform_group": row["platform_group"],
            "platform": row["platform"],
            "access_type": row["access_type"],
            "region": row["region"],
            "as_of": row["as_of"],
        }
        wtw_grouped.setdefault(tid, []).append(entry)

    records: list[dict[str, Any]] = []
    for _, row in titles_df.iterrows():
        rec: dict[str, Any] = {}
        for col in titles_df.columns:
            val = row[col]
            if pd.isna(val):
                rec[col] = None
            elif col in INT_COLUMNS:
                rec[col] = int(val)
            elif col in FLOAT_COLUMNS:
                rec[col] = round(float(val), 4)
            elif col in BOOL_COLUMNS:
                rec[col] = bool(val)
            else:
                rec[col] = val

        availability = wtw_grouped.get(rec["title_id"], [])
        rec["where_to_watch"] = availability
        rec["platform_groups"] = sorted({a["platform_group"] for a in availability if a["platform_group"]})
        rec["access_types"] = sorted({a["access_type"] for a in availability if a["access_type"]})
        records.append(rec)

    return records


def run_phase1_pipeline(
    xlsx_path: Path = DEFAULT_XLSX_PATH,
    output_dir: Path = DEFAULT_PROCESSED_DIR,
) -> dict[str, Any]:
    """Load all 4 sheets from the Excel workbook, clean them, and save to data/processed."""
    output_dir.mkdir(parents=True, exist_ok=True)

    sheets = pd.read_excel(xlsx_path, sheet_name=None, dtype=str, engine="openpyxl")

    titles_df = clean_titles_df(sheets["Titles"])
    wtw_df = clean_where_to_watch_df(sheets["Where to watch"])
    dict_df = clean_reference_sheet_df(sheets["Data dictionary"])
    sources_df = clean_reference_sheet_df(sheets["Sources and credits"])

    joined_records = build_joined_records(titles_df, wtw_df)

    titles_df.to_csv(output_dir / "titles_clean.csv", index=False, encoding="utf-8")
    wtw_df.to_csv(output_dir / "where_to_watch_clean.csv", index=False, encoding="utf-8")
    dict_df.to_csv(output_dir / "data_dictionary.csv", index=False, encoding="utf-8")
    sources_df.to_csv(output_dir / "sources_and_credits.csv", index=False, encoding="utf-8")

    with (output_dir / "titles_clean.json").open("w", encoding="utf-8") as f:
        json.dump(joined_records, f, ensure_ascii=False, indent=2)

    return {
        "counts": {
            "Titles": len(titles_df),
            "Where to watch": len(wtw_df),
            "Data dictionary": len(dict_df),
            "Sources and credits": len(sources_df),
            "Joined JSON records": len(joined_records),
        },
        "titles_df": titles_df,
        "wtw_df": wtw_df,
        "dict_df": dict_df,
        "sources_df": sources_df,
        "joined_records": joined_records,
    }

