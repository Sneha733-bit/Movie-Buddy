"""Phase 4 hybrid retrieval verification tests."""

from src.retriever import compare_picks, more_like_this, retrieve_titles, surprise_me


def test_hindi_comedy_under_150_min():
    res = retrieve_titles(
        "feel-good comedy about friends or family",
        filters={"type": "Movie", "language": "Hindi", "max_runtime_min": 150},
        n_results=5,
    )
    assert len(res["matches"]) == 5
    for m in res["matches"]:
        r = m["record"]
        assert r["type"] == "Movie"
        assert r["language"] == "Hindi"
        assert 0 < r["runtime_min"] <= 150


def test_free_to_watch_filter():
    res = retrieve_titles(
        "suspenseful mystery thriller",
        filters={"free_to_watch": True},
        n_results=5,
    )
    assert len(res["matches"]) > 0
    assert all(m["record"]["free_to_watch"] is True for m in res["matches"])


def test_zero_match_returns_relax_suggestions():
    res = retrieve_titles(
        "light comedy",
        filters={
            "type": "Movie",
            "language": "Kannada",
            "free_to_watch": True,
            "max_runtime_min": 60,
            "platform_group": "Netflix",
        },
        n_results=5,
    )
    assert res["matches"] == []
    assert "No titles" in res["message"]
    assert len(res["relax_suggestions"]) > 0


def test_more_like_this_excludes_seed():
    res = more_like_this("m_1726", n_results=5)
    assert len(res["matches"]) == 5
    assert all(m["title_id"] != "m_1726" for m in res["matches"])


def test_surprise_me_and_compare_picks():
    s = surprise_me(filters={"type": "Movie", "language": "English"}, seed=42)
    assert len(s["matches"]) == 1
    assert s["matches"][0]["record"]["language"] == "English"

    comp = compare_picks(["m_1726", "m_38365", "tv_1434", "m_639"])
    assert len(comp) == 3

