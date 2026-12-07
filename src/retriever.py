"""Phase 4: Two-stage hybrid retrieval (ChromaDB where + Python post-filtering, no LLM)."""

from __future__ import annotations

import json
import random
from functools import lru_cache
from pathlib import Path
from typing import Any

from src.vector_store import DEFAULT_CHROMA_DIR, get_collection, get_embedding_model

ROOT_DIR = Path(__file__).resolve().parent.parent
DEFAULT_TITLES_JSON = ROOT_DIR / "Data" / "processed" / "titles_clean.json"


@lru_cache(maxsize=1)
def load_titles_lookup(titles_json_path: Path = DEFAULT_TITLES_JSON) -> dict[str, dict[str, Any]]:
    """Load cleaned joined titles keyed by title_id."""
    with titles_json_path.open("r", encoding="utf-8") as f:
        records = json.load(f)
    return {r["title_id"]: r for r in records}


def _build_chroma_where(filters: dict[str, Any]) -> dict[str, Any] | None:
    """Build ChromaDB scalar `where` clause for facts, free_to_watch, and runtime."""
    clauses: list[dict[str, Any]] = []

    for key in ["type", "language", "industry", "era", "intensity", "certification_in"]:
        val = filters.get(key)
        if val:
            clauses.append({key: val})

    if filters.get("free_to_watch") is True:
        clauses.append({"free_to_watch": True})

    if filters.get("min_year") is not None:
        clauses.append({"release_year": {"$gte": int(filters["min_year"])}})
    if filters.get("max_year") is not None:
        clauses.append({"release_year": {"$lte": int(filters["max_year"])}})

    if filters.get("max_runtime_min") is not None:
        clauses.append({"runtime_min": {"$gt": 0}})
        clauses.append({"runtime_min": {"$lte": int(filters["max_runtime_min"])}})

    if filters.get("max_binge_hours") is not None:
        clauses.append({"binge_hours": {"$gt": 0.0}})
        clauses.append({"binge_hours": {"$lte": float(filters["max_binge_hours"])}})

    if not clauses:
        return None
    if len(clauses) == 1:
        return clauses[0]
    return {"$and": clauses}


def _passes_post_filters(meta: dict[str, Any], filters: dict[str, Any]) -> bool:
    """Apply multi-value and safety post-filters in Python."""
    platform_group = filters.get("platform_group")
    if platform_group:
        if f"|{platform_group}|" not in meta.get("platform_groups", ""):
            return False

    access_type = filters.get("access_type")
    if access_type:
        if f"|{access_type}|" not in meta.get("access_types", ""):
            return False

    if filters.get("strict_family_safe"):
        cert = meta.get("certification_in", "Unknown")
        if cert not in {"U", "U/A 7+"}:
            return False

    excluded_notes = filters.get("exclude_content_notes") or []
    if excluded_notes:
        notes_lower = meta.get("content_notes", "").lower()
        for note in excluded_notes:
            if note.lower() in notes_lower:
                return False

    return True


def _run_hybrid_search(
    query_vec: list[float],
    filters: dict[str, Any],
    n_results: int = 5,
    exclude_ids: set[str] | None = None,
    chroma_dir: Path = DEFAULT_CHROMA_DIR,
) -> list[dict[str, Any]]:
    """Execute Stage 1 ChromaDB query + Stage 2 Python post-filtering."""
    collection = get_collection(chroma_dir)
    where = _build_chroma_where(filters)
    kwargs: dict[str, Any] = {
        "query_embeddings": [query_vec],
        "n_results": max(30, n_results * 6),
        "include": ["metadatas", "distances"],
    }
    if where:
        kwargs["where"] = where

    res = collection.query(**kwargs)
    ids = res["ids"][0] if res["ids"] else []
    metas = res["metadatas"][0] if res["metadatas"] else []
    dists = res["distances"][0] if res["distances"] else []

    by_id = load_titles_lookup()
    matches: list[dict[str, Any]] = []
    for tid, meta, dist in zip(ids, metas, dists):
        if exclude_ids and tid in exclude_ids:
            continue
        if not _passes_post_filters(meta, filters):
            continue
        record = by_id.get(tid)
        if not record:
            continue
        matches.append(
            {
                "title_id": tid,
                "score": round(1.0 - float(dist), 4),
                "distance": round(float(dist), 4),
                "record": record,
            }
        )
        if len(matches) >= n_results:
            break

    return matches


def _suggest_relaxations(
    query_vec: list[float],
    filters: dict[str, Any],
    chroma_dir: Path = DEFAULT_CHROMA_DIR,
) -> list[str]:
    """Test dropping one active filter at a time to suggest relaxations."""
    relax_candidates = [
        ("platform_group", "streaming platform"),
        ("access_type", "access type"),
        ("free_to_watch", "free-only requirement"),
        ("max_runtime_min", "runtime limit"),
        ("max_binge_hours", "binge-hours limit"),
        ("era", "era"),
        ("min_year", "minimum release year"),
        ("max_year", "maximum release year"),
        ("certification_in", "certificate"),
        ("intensity", "intensity"),
        ("language", "language"),
        ("type", "Movie/Series type"),
    ]
    suggestions: list[str] = []
    for key, label in relax_candidates:
        if filters.get(key) not in (None, False, ""):
            relaxed = {k: v for k, v in filters.items() if k != key}
            if _run_hybrid_search(query_vec, relaxed, n_results=1, chroma_dir=chroma_dir):
                suggestions.append(f"Relax {label} ({key}={filters[key]})")
    return suggestions


def retrieve_titles(
    query_text: str,
    filters: dict[str, Any] | None = None,
    n_results: int = 5,
    chroma_dir: Path = DEFAULT_CHROMA_DIR,
) -> dict[str, Any]:
    """Two-stage hybrid retrieval with zero-match relaxation (no LLM)."""
    filters = dict(filters or {})
    model = get_embedding_model()
    query_vec = next(model.embed([query_text])).tolist()

    matches = _run_hybrid_search(
        query_vec=query_vec,
        filters=filters,
        n_results=n_results,
        chroma_dir=chroma_dir,
    )
    if matches:
        return {
            "matches": matches,
            "message": f"Found {len(matches)} matching title(s).",
            "relax_suggestions": [],
        }

    suggestions = _suggest_relaxations(query_vec, filters, chroma_dir=chroma_dir)
    return {
        "matches": [],
        "message": "No titles in the 3,000-title dataset matched all of your filters.",
        "relax_suggestions": suggestions,
    }


def more_like_this(
    seed_title_id: str,
    filters: dict[str, Any] | None = None,
    n_results: int = 5,
    chroma_dir: Path = DEFAULT_CHROMA_DIR,
) -> dict[str, Any]:
    """Find similar titles using the seed title's stored embedding, excluding the seed."""
    collection = get_collection(chroma_dir)
    got = collection.get(ids=[seed_title_id], include=["embeddings"])
    embeddings = got.get("embeddings")
    if embeddings is None or len(embeddings) == 0:
        return {
            "matches": [],
            "message": f"Title '{seed_title_id}' was not found in the 3,000-title dataset.",
            "relax_suggestions": [],
        }

    seed_vec = list(embeddings[0])
    matches = _run_hybrid_search(
        query_vec=seed_vec,
        filters=dict(filters or {}),
        n_results=n_results,
        exclude_ids={seed_title_id},
        chroma_dir=chroma_dir,
    )
    return {
        "matches": matches,
        "message": f"Found {len(matches)} similar title(s)." if matches else "No similar titles matched your filters.",
        "relax_suggestions": [],
    }


def surprise_me(
    filters: dict[str, Any] | None = None,
    seed: int | None = None,
) -> dict[str, Any]:
    """Randomly select 1 suitable title matching active filters."""
    filters = dict(filters or {})
    by_id = load_titles_lookup()
    pool = []
    for rec in by_id.values():
        meta = {
            "platform_groups": "|" + "|".join(rec.get("platform_groups", [])) + "|",
            "access_types": "|" + "|".join(rec.get("access_types", [])) + "|",
            "certification_in": rec.get("certification_in", "Unknown"),
            "content_notes": rec.get("content_notes", ""),
        }
        if filters.get("type") and rec.get("type") != filters["type"]:
            continue
        if filters.get("language") and rec.get("language") != filters["language"]:
            continue
        if filters.get("free_to_watch") and not rec.get("free_to_watch"):
            continue
        if filters.get("max_runtime_min") is not None:
            rt = rec.get("runtime_min") or 0
            if rt <= 0 or rt > int(filters["max_runtime_min"]):
                continue
        if not _passes_post_filters(meta, filters):
            continue
        pool.append(rec)

    if not pool:
        return {
            "matches": [],
            "message": "No titles matched your active filters for Surprise Me.",
            "relax_suggestions": ["Clear some filters to pick a random title."],
        }

    rng = random.Random(seed)
    pick = rng.choice(pool)
    return {
        "matches": [{"title_id": pick["title_id"], "score": 1.0, "distance": 0.0, "record": pick}],
        "message": "Here is a random pick from the dataset!",
        "relax_suggestions": [],
    }


def compare_picks(title_ids: list[str]) -> list[dict[str, Any]]:
    """Direct lookup of up to 3 title_ids for side-by-side comparison."""
    by_id = load_titles_lookup()
    return [by_id[tid] for tid in title_ids[:3] if tid in by_id]

