"""HTTP API for the Pong leaderboard.

    GET  /api/leaderboard  -> top 10 scores from the past 7 days
    POST /api/scores       -> {"player": "...", "score": 7}
"""

from __future__ import annotations

from functools import lru_cache

from fastapi import Depends, FastAPI
from pydantic import BaseModel, Field, field_validator

from .store import WINDOW_DAYS, LeaderboardStore

MAX_SCORE = 1000  # sanity bound; the client is trusted otherwise
TOP_N = 10

app = FastAPI(title="Pong Leaderboard")


class ScoreIn(BaseModel):
    # Length limits apply to the cleaned name (see clean_player, which runs first).
    player: str = Field(min_length=1, max_length=20)
    score: int = Field(ge=0, le=MAX_SCORE)

    @field_validator("player", mode="before")
    @classmethod
    def clean_player(cls, v):
        # Collapse runs of whitespace before the length check, so "Ada    Lovelace"
        # is judged as "Ada Lovelace". Non-strings fall through to the str type check.
        return " ".join(v.split()) if isinstance(v, str) else v


@lru_cache
def get_store() -> LeaderboardStore:
    return LeaderboardStore.from_env()


@app.get("/api/leaderboard")
def leaderboard(store: LeaderboardStore = Depends(get_store)):
    scores = store.top_scores(limit=TOP_N, days=WINDOW_DAYS)
    return {"window_days": WINDOW_DAYS, "scores": [e.to_dict() for e in scores]}


@app.post("/api/scores", status_code=201)
def submit_score(body: ScoreIn, store: LeaderboardStore = Depends(get_store)):
    return store.add_score(body.player, body.score).to_dict()
