"""HTTP API for the Pong leaderboard.

    GET  /api/leaderboard  -> top 10 scores from the past 7 days
    POST /api/scores       -> {"player": "...", "score": 7}
"""

from __future__ import annotations

from functools import lru_cache

from fastapi import Depends, FastAPI
from pydantic import BaseModel, Field, field_validator

from .store import LeaderboardStore

MAX_SCORE = 1000  # sanity bound; the client is trusted otherwise

app = FastAPI(title="Pong Leaderboard")


class ScoreIn(BaseModel):
    player: str = Field(min_length=1, max_length=20)
    score: int = Field(ge=0, le=MAX_SCORE)

    @field_validator("player")
    @classmethod
    def clean_player(cls, v: str) -> str:
        v = " ".join(v.split())
        if not v:
            raise ValueError("player name must not be blank")
        return v


@lru_cache
def get_store() -> LeaderboardStore:
    return LeaderboardStore.from_env()


@app.get("/api/leaderboard")
def leaderboard(store: LeaderboardStore = Depends(get_store)):
    return {"window_days": 7, "scores": [e.to_dict() for e in store.top_scores(limit=10, days=7)]}


@app.post("/api/scores", status_code=201)
def submit_score(body: ScoreIn, store: LeaderboardStore = Depends(get_store)):
    return store.add_score(body.player, body.score).to_dict()
