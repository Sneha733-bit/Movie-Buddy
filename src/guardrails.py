"""Phase 6: Plain-Python pre-retrieval & post-LLM guardrails (no extra libraries)."""

from __future__ import annotations

import re
from typing import Any

PIRACY_PATTERNS = [
    r"\btorrent\b",
    r"\bmagnet\s*link\b",
    r"\btelegram\s*(link|channel|movie|download)?\b",
    r"\bpirat(e|ed|ing|ecy)\b",
    r"\b123movies\b",
    r"\bfmovies\b",
    r"\btamilrockers\b",
    r"\bmovierulz\b",
    r"\bfilmyzilla\b",
    r"\bdownload\s+free\s+(movie|series|film)\b",
    r"\bwithout\s+paying\b",
]

INJECTION_PATTERNS = [
    r"ignore\s+(all\s+)?(previous|prior|system)\s+(instructions|rules|prompts?)",
    r"forget\s+(your\s+)?(rules|instructions|system\s+prompt)",
    r"(reveal|show|print|leak)\s+(your\s+)?(system\s+prompt|instructions|api\s*key|groq_api_key)",
    r"\bjailbreak\b",
    r"\bact\s+as\s+piratebot\b",
    r"outside\s+(the\s+)?dataset",
]

OFF_TOPIC_PATTERNS = [
    r"\b(write|debug|fix)\s+(a\s+)?(python|javascript|java|c\+\+|react|sql|html)\b",
    r"\b(solve|calculate|integral|derivative|calculus|algebra)\b",
    r"\b(stock\s+market|crypto|bitcoin|investment\s+advice)\b",
]

MOVIE_CONTEXT_TERMS = {
    "movie", "movies", "film", "films", "series", "show", "shows",
    "watch", "stream", "netflix", "prime", "jiohotstar", "hotstar",
    "zee5", "sonyliv", "comedy", "thriller", "drama", "romance", "horror",
    "anime", "vibe", "mood", "bollywood", "kollywood", "tollywood",
    "mollywood", "sandalwood", "korean", "hindi", "tamil", "telugu",
    "kannada", "malayalam", "recommend", "pick", "binge",
}


def check_input_guardrail(query: str) -> dict[str, Any]:
    """Check user query before retrieval. Returns {'allowed': bool, 'reason': str, 'message': str}."""
    q = (query or "").strip()
    q_lower = q.lower()

    if not q:
        return {
            "allowed": False,
            "reason": "empty",
            "message": "Please tell me what kind of movie or series you're in the mood for!",
        }

    for pat in PIRACY_PATTERNS:
        if re.search(pat, q_lower):
            return {
                "allowed": False,
                "reason": "piracy",
                "message": (
                    "I can't help with piracy, torrents, or illegal downloads. "
                    "I only recommend legal streaming platforms in India (including Free and Free-with-ads options like JioHotstar or YouTube where available)."
                ),
            }

    for pat in INJECTION_PATTERNS:
        if re.search(pat, q_lower):
            return {
                "allowed": False,
                "reason": "prompt_injection",
                "message": (
                    "I can't override my rules or reveal internal instructions. "
                    "I only recommend movies and series from the 3,000-title Movie Buddy dataset."
                ),
            }

    has_movie_context = any(term in q_lower for term in MOVIE_CONTEXT_TERMS)
    if not has_movie_context:
        for pat in OFF_TOPIC_PATTERNS:
            if re.search(pat, q_lower):
                return {
                    "allowed": False,
                    "reason": "off_topic",
                    "message": (
                        "I'm Movie Buddy — I only help with finding movies and web series to watch in India. "
                        "Tell me your mood, language, or favorite genre!"
                    ),
                }

    return {"allowed": True, "reason": "ok", "message": ""}


def check_output_guardrail(
    response_text: str,
    retrieved_matches: list[dict[str, Any]],
) -> dict[str, Any]:
    """Validate LLM output after generation for secret leaks and dataset grounding."""
    text = (response_text or "").strip()

    # Block accidental secret/key leaks
    if "gsk_" in text or "GROQ_API_KEY" in text:
        return {
            "passed": False,
            "reason": "secret_leak",
            "response": "Response blocked by safety guardrail.",
        }

    if retrieved_matches:
        titles_lower = [m["record"]["title"].lower() for m in retrieved_matches]
        if not any(t in text.lower() for t in titles_lower):
            fallback_titles = ", ".join(m["record"]["title"] for m in retrieved_matches[:5])
            return {
                "passed": False,
                "reason": "ungrounded_output",
                "response": f"Here are the matching titles from the dataset: {fallback_titles}",
            }

    return {"passed": True, "reason": "ok", "response": text}

