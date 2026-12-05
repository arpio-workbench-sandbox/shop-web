from datetime import datetime, timezone

import pytest
from fastapi.testclient import TestClient

from leaderboard.app import app, get_store
from leaderboard.store import LeaderboardStore


@pytest.fixture
def client(table):
    store = LeaderboardStore(table, now=lambda: datetime(2026, 11, 28, tzinfo=timezone.utc))
    app.dependency_overrides[get_store] = lambda: store
    yield TestClient(app)
    app.dependency_overrides.clear()


def test_submit_then_read_leaderboard(client):
    r = client.post("/api/scores", json={"player": "  Ada   L ", "score": 7})
    assert r.status_code == 201
    assert r.json()["player"] == "Ada L"
    client.post("/api/scores", json={"player": "Bob", "score": 9})
    body = client.get("/api/leaderboard").json()
    assert body["window_days"] == 7
    assert [(s["player"], s["score"]) for s in body["scores"]] == [("Bob", 9), ("Ada L", 7)]


def test_empty_leaderboard(client):
    r = client.get("/api/leaderboard")
    assert r.status_code == 200
    assert r.json() == {"window_days": 7, "scores": []}


def test_name_length_is_checked_after_collapsing_whitespace(client):
    r = client.post("/api/scores", json={"player": "Ada          Lovelace", "score": 3})
    assert r.status_code == 201
    assert r.json()["player"] == "Ada Lovelace"


@pytest.mark.parametrize(
    "payload",
    [
        {"player": "", "score": 1},
        {"player": "   ", "score": 1},
        {"player": "x" * 21, "score": 1},
        {"player": 123, "score": 1},
        {"player": "ok", "score": -1},
        {"player": "ok", "score": 1001},
        {"player": "ok", "score": "lots"},
    ],
)
def test_rejects_invalid_scores(client, payload):
    assert client.post("/api/scores", json=payload).status_code == 422
