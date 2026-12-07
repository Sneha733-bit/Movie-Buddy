"""CLI script for Phase 5: Test 2 scenarios with Groq generation (or safe fallback)."""

from pathlib import Path
import sys

ROOT_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT_DIR))

from src.llm_groq import generate_recommendation_response
from src.retriever import retrieve_titles


def main() -> None:
    scenarios = [
        (
            "Scenario 1: Matching Hindi feel-good comedy under 150 mins",
            "feel-good comedy about friends or family",
            {"type": "Movie", "language": "Hindi", "max_runtime_min": 150},
        ),
        (
            "Scenario 2: Zero-match over-constrained query",
            "light comedy",
            {
                "type": "Movie",
                "language": "Kannada",
                "free_to_watch": True,
                "max_runtime_min": 60,
                "platform_group": "Netflix",
            },
        ),
    ]

    for title, query, filters in scenarios:
        print("=" * 72)
        print(title)
        ret = retrieve_titles(query, filters=filters, n_results=5)
        gen = generate_recommendation_response(query, ret)
        print(f"Model: {gen['model']} | temp={gen['temperature']} | max_tokens={gen['max_tokens']}")
        print(gen["response"])
        print()


if __name__ == "__main__":
    main()

