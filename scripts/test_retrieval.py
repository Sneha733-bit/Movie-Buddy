"""CLI script for Phase 4: Test 3 questions and display top 5 scores."""

from pathlib import Path
import sys

ROOT_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT_DIR))

from src.retriever import retrieve_titles

TEST_QUESTIONS = [
    {
        "name": "Q1: Hindi feel-good comedy movie under 150 mins",
        "query": "feel-good comedy about friends or family",
        "filters": {"type": "Movie", "language": "Hindi", "max_runtime_min": 150},
    },
    {
        "name": "Q2: Free-to-watch suspenseful mystery or thriller",
        "query": "suspenseful mystery thriller",
        "filters": {"free_to_watch": True},
    },
    {
        "name": "Q3: Over-constrained (Free Kannada movie under 60 mins on Netflix)",
        "query": "light comedy",
        "filters": {
            "type": "Movie",
            "language": "Kannada",
            "free_to_watch": True,
            "max_runtime_min": 60,
            "platform_group": "Netflix",
        },
    },
]


def main() -> None:
    for q in TEST_QUESTIONS:
        print("=" * 72)
        print(q["name"])
        print(f"Query: {q['query']!r} | Filters: {q['filters']}")
        res = retrieve_titles(q["query"], filters=q["filters"], n_results=5)
        print(f"Status: {res['message']}")
        if res["matches"]:
            for i, m in enumerate(res["matches"], 1):
                r = m["record"]
                wtw = ", ".join(
                    f"{w['platform_group']} ({w['access_type']})"
                    for w in r["where_to_watch"][:3]
                )
                print(
                    f"  {i}. [{m['score']:.4f}] {r['title']} ({r['release_year']}, "
                    f"{r['language']}, {r['runtime_min']}m, free={r['free_to_watch']}) -> {wtw}"
                )
        else:
            print("  Relaxation suggestions:")
            for s in res["relax_suggestions"]:
                print(f"    - {s}")
        print()


if __name__ == "__main__":
    main()

