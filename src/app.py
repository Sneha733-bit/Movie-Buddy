"""Phase 7: Lightweight FastAPI server connecting Ui/index.html to Phases 4-6."""

from __future__ import annotations

import os
import re
from pathlib import Path
from typing import Any

from fastapi import FastAPI
from fastapi.responses import FileResponse
from pydantic import BaseModel

from src.guardrails import check_input_guardrail, check_output_guardrail
from src.llm_groq import generate_recommendation_response
from src.retriever import more_like_this, retrieve_titles, surprise_me

ROOT_DIR = Path(__file__).resolve().parent.parent
UI_INDEX_PATH = ROOT_DIR / "Ui" / "index.html"

app = FastAPI(title="Movie Buddy", version="1.0.0")


class RecommendRequest(BaseModel):
    query: str = ""
    moods: list[str] = []
    watch_time: str = "any"
    exclusions: list[str] = []
    group_mode: bool = False
    mode: str = "search"  # search | surprise | more_like_this
    seed_title_id: str | None = None


def _parse_query_filters(req: RecommendRequest) -> dict[str, Any]:
    """Extract lightweight metadata filters from query text and UI controls."""
    q = (req.query or "").lower()
    filters: dict[str, Any] = {}

    lang_map = {
        "hindi": "Hindi",
        "bollywood": "Hindi",
        "kannada": "Kannada",
        "sandalwood": "Kannada",
        "tamil": "Tamil",
        "kollywood": "Tamil",
        "telugu": "Telugu",
        "tollywood": "Telugu",
        "malayalam": "Malayalam",
        "mollywood": "Malayalam",
        "english": "English",
        "korean": "Korean",
        "japanese": "Japanese",
        "spanish": "Spanish",
        "french": "French",
    }
    for kw, lang in lang_map.items():
        if kw in q:
            filters["language"] = lang
            break

    if re.search(r"\bmovies?\b|\bfilms?\b", q):
        filters["type"] = "Movie"
    elif re.search(r"\bseries\b|\bshows?\b|\bbinge\b", q):
        filters["type"] = "Series"

    if "free" in q:
        filters["free_to_watch"] = True

    platform_map = {
        "jiohotstar": "JioHotstar",
        "hotstar": "JioHotstar",
        "netflix": "Netflix",
        "prime": "Amazon Prime Video",
        "zee5": "ZEE5",
        "sonyliv": "SonyLIV",
        "youtube": "YouTube",
    }
    for kw, pgroup in platform_map.items():
        if kw in q:
            filters["platform_group"] = pgroup
            break

    # Watch-time from UI dropdown or query text
    if req.watch_time == "under90":
        filters["max_runtime_min"] = 90
    elif req.watch_time == "under120":
        filters["max_runtime_min"] = 120
    elif req.watch_time == "under150":
        filters["max_runtime_min"] = 150
    elif "2.5 hr" in q or "150 min" in q:
        filters["max_runtime_min"] = 150
    elif "2 hr" in q or "120 min" in q:
        filters["max_runtime_min"] = 120

    if req.exclusions:
        filters["exclude_content_notes"] = req.exclusions

    return filters


def _record_to_card(match: dict[str, Any]) -> dict[str, Any]:
    """Map a retrieved dataset record to the card format expected by Ui/index.html."""
    r = match["record"]
    is_movie = r.get("type") == "Movie"
    if is_movie:
        rt = r.get("runtime_min")
        runtime_str = f"{rt} min" if rt else "Runtime N/A"
    else:
        seasons = r.get("seasons") or 1
        episodes = r.get("episodes")
        runtime_str = f"{seasons} Season(s)" + (f" · {episodes} Ep" if episodes else "")

    streaming = [
        f"{w['platform_group']} · {w['access_type']}"
        for w in r.get("where_to_watch", [])[:3]
    ] or ["Check TMDB watch page"]

    moods_list = [m.strip() for m in (r.get("mood") or "").split(",") if m.strip()]
    notes_list = [n.strip() for n in (r.get("content_notes") or "").split(",") if n.strip()]

    return {
        "id": r["title_id"],
        "title": r["title"],
        "type": r["type"],
        "year": r.get("release_year") or "",
        "language": r.get("language") or "",
        "runtimeMin": r.get("runtime_min") or 0,
        "runtimeOrSeries": runtime_str,
        "certificate": r.get("certification_in") or "Unknown",
        "rating": r.get("rating") or 0.0,
        "hook": r.get("hook") or "",
        "whyMatches": f"Mood: {r.get('mood') or 'Curated pick'} · Themes: {r.get('themes') or r.get('genres') or 'General'}",
        "streaming": streaming,
        "checkedDate": r.get("data_as_of") or "2026-11-21",
        "tmdbUrl": r.get("tmdb_url") or "https://www.themoviedb.org",
        "poster": r.get("poster_url") or "",
        "notes": notes_list,
        "moods": moods_list,
    }


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/")
def serve_ui() -> FileResponse:
    return FileResponse(UI_INDEX_PATH)


@app.post("/api/recommend")
def recommend(req: RecommendRequest) -> dict[str, Any]:
    if req.mode != "surprise" and req.mode != "more_like_this":
        guard = check_input_guardrail(req.query)
        if not guard["allowed"]:
            return {
                "blocked": True,
                "answer": guard["message"],
                "cards": [],
                "vibe_dna": {
                    "mood": "—",
                    "themes": "Guardrail Active",
                    "language": "—",
                    "intensity": "—",
                },
            }

    filters = _parse_query_filters(req)
    search_query = req.query.strip()
    if req.moods and req.mode == "search":
        mood_str = " ".join(req.moods)
        search_query = f"{search_query} {mood_str}".strip()

    if req.mode == "surprise":
        ret = surprise_me(filters=filters)
        effective_query = "Surprise me with a dataset pick"
    elif req.mode == "more_like_this" and req.seed_title_id:
        ret = more_like_this(req.seed_title_id, filters=filters, n_results=5)
        effective_query = f"More like {req.query or req.seed_title_id}"
    else:
        ret = retrieve_titles(search_query or "feel-good movie", filters=filters, n_results=5)
        effective_query = req.query or "feel-good movie"

    gen = generate_recommendation_response(effective_query, ret)
    out_guard = check_output_guardrail(gen["response"], ret.get("matches", []))

    cards = [_record_to_card(m) for m in ret.get("matches", [])[:5]]
    vibe_dna = {
        "mood": " · ".join(req.moods[:2]) if req.moods else "Curated",
        "themes": "Group Watch" if req.group_mode else (filters.get("type") or "Movie & Series"),
        "language": filters.get("language") or "All Languages",
        "intensity": filters.get("intensity") or "Matched",
    }

    return {
        "blocked": False,
        "answer": out_guard["response"],
        "cards": cards,
        "vibe_dna": vibe_dna,
    }


if __name__ == "__main__":
    import uvicorn

    port = int(os.getenv("PORT", "8000"))
    uvicorn.run("src.app:app", host="0.0.0.0", port=port)

