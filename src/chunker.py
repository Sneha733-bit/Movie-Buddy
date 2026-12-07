"""Phase 2: Entity-level chunking (1 title = 1 atomic chunk) for ChromaDB."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

ROOT_DIR = Path(__file__).resolve().parent.parent
DEFAULT_TITLES_JSON = ROOT_DIR / "Data" / "processed" / "titles_clean.json"
DEFAULT_CHUNKS_JSON = ROOT_DIR / "Data" / "processed" / "chunks.json"


def _pipe_join(values: list[str] | None) -> str:
    """Wrap values in pipes (e.g., '|Netflix|JioHotstar|') for exact substring matching."""
    cleaned = [v.strip() for v in (values or []) if v and v.strip()]
    if not cleaned:
        return ""
    return "|" + "|".join(cleaned) + "|"


def build_chunk(record: dict[str, Any]) -> dict[str, Any]:
    """Convert a cleaned title record into one atomic chunk with ChromaDB-safe metadata."""
    document = (record.get("search_text") or "").strip()
    if not document:
        document = (
            f"{record.get('title', '')} ({record.get('release_year') or ''}). "
            f"{record.get('language', '')} {record.get('type', '')}. "
            f"Genres: {record.get('genres', '')}. Keywords: {record.get('keywords', '')}. "
            f"{record.get('hook', '')} {record.get('overview', '')}"
        ).strip()

    metadata: dict[str, str | int | float | bool] = {
        "title_id": str(record["title_id"]),
        "type": str(record.get("type") or ""),
        "title": str(record.get("title") or ""),
        "language": str(record.get("language") or ""),
        "industry": str(record.get("industry") or ""),
        "release_year": int(record["release_year"]) if record.get("release_year") is not None else 0,
        "era": str(record.get("era") or ""),
        "runtime_min": int(record["runtime_min"]) if record.get("runtime_min") is not None else 0,
        "length_bucket": str(record.get("length_bucket") or ""),
        "seasons": int(record["seasons"]) if record.get("seasons") is not None else 0,
        "episodes": int(record["episodes"]) if record.get("episodes") is not None else 0,
        "binge_hours": float(record["binge_hours"]) if record.get("binge_hours") is not None else 0.0,
        "certification_in": str(record.get("certification_in") or "Unknown"),
        "genres": str(record.get("genres") or ""),
        "mood": str(record.get("mood") or ""),
        "themes": str(record.get("themes") or ""),
        "intensity": str(record.get("intensity") or ""),
        "watch_with": str(record.get("watch_with") or ""),
        "content_notes": str(record.get("content_notes") or ""),
        "free_to_watch": bool(record.get("free_to_watch", False)),
        "rating": float(record["rating"]) if record.get("rating") is not None else 0.0,
        "vote_count": int(record["vote_count"]) if record.get("vote_count") is not None else 0,
        "popularity": float(record["popularity"]) if record.get("popularity") is not None else 0.0,
        "platform_groups": _pipe_join(record.get("platform_groups")),
        "access_types": _pipe_join(record.get("access_types")),
        "data_as_of": str(record.get("data_as_of") or ""),
    }

    return {
        "id": str(record["title_id"]),
        "document": document,
        "metadata": metadata,
    }


def run_phase2_chunking(
    titles_json_path: Path = DEFAULT_TITLES_JSON,
    output_chunks_path: Path = DEFAULT_CHUNKS_JSON,
) -> list[dict[str, Any]]:
    """Build 3,000 atomic chunks from titles_clean.json and save to data/processed/chunks.json."""
    with titles_json_path.open("r", encoding="utf-8") as f:
        records = json.load(f)

    chunks = [build_chunk(rec) for rec in records]
    output_chunks_path.parent.mkdir(parents=True, exist_ok=True)
    with output_chunks_path.open("w", encoding="utf-8") as f:
        json.dump(chunks, f, ensure_ascii=False, indent=2)

    return chunks

