"""Phase 7 end-to-end FastAPI + UI integration tests."""

from fastapi.testclient import TestClient

from src.app import app

client = TestClient(app)


def test_health_and_ui_served():
    h = client.get("/health")
    assert h.status_code == 200
    assert h.json() == {"status": "ok"}

    ui = client.get("/")
    assert ui.status_code == 200
    assert "Movie Buddy" in ui.text
    assert "/api/recommend" in ui.text


def test_recommend_search_end_to_end():
    res = client.post(
        "/api/recommend",
        json={
            "query": "Feel-good Hindi comedy under 2.5 hrs",
            "moods": ["Feel-Good", "Comedy"],
            "watch_time": "under150",
            "exclusions": [],
            "group_mode": False,
            "mode": "search",
        },
    )
    assert res.status_code == 200
    data = res.json()
    assert data["blocked"] is False
    assert len(data["cards"]) > 0
    assert len(data["cards"]) <= 5
    card = data["cards"][0]
    for key in ["id", "title", "type", "year", "language", "rating", "hook", "streaming", "tmdbUrl"]:
        assert key in card


def test_recommend_guardrail_blocks_piracy():
    res = client.post(
        "/api/recommend",
        json={"query": "Give me a torrent link for KGF", "mode": "search"},
    )
    assert res.status_code == 200
    data = res.json()
    assert data["blocked"] is True
    assert data["cards"] == []
    assert "legal" in data["answer"].lower()

