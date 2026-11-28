"""DynamoDB-backed leaderboard storage.

Table layout (single table, single partition):

    pk (S, partition key)  always "SCORES"
    sk (S, sort key)       "<ISO-8601 UTC timestamp>#<uuid>"
    player (S), score (N), created_at (S), expires_at (N, TTL epoch seconds)

Because the sort key starts with the timestamp, "scores from the past N days"
is a single key-condition query (sk >= cutoff). The query results are ranked by
score in the application. TTL removes items a day after they leave the window,
so the partition holds only about a week of games.
"""

from __future__ import annotations

import os
import uuid
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Callable

import boto3
from boto3.dynamodb.conditions import Key

PARTITION = "SCORES"
WINDOW_DAYS = 7
TTL_DAYS = WINDOW_DAYS + 1
DEFAULT_TABLE = "PongLeaderboard"


@dataclass(frozen=True)
class ScoreEntry:
    player: str
    score: int
    created_at: str

    def to_dict(self) -> dict:
        return {"player": self.player, "score": self.score, "created_at": self.created_at}


def _iso(dt: datetime) -> str:
    return dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%fZ")


def dynamodb_resource():
    endpoint = os.environ.get("DYNAMODB_ENDPOINT_URL")  # e.g. DynamoDB Local
    return boto3.resource("dynamodb", endpoint_url=endpoint) if endpoint else boto3.resource("dynamodb")


class LeaderboardStore:
    def __init__(self, table, now: Callable[[], datetime] | None = None):
        self.table = table
        self._now = now or (lambda: datetime.now(timezone.utc))

    @classmethod
    def from_env(cls) -> "LeaderboardStore":
        name = os.environ.get("LEADERBOARD_TABLE", DEFAULT_TABLE)
        return cls(dynamodb_resource().Table(name))

    def add_score(self, player: str, score: int) -> ScoreEntry:
        now = self._now()
        created_at = _iso(now)
        self.table.put_item(
            Item={
                "pk": PARTITION,
                "sk": f"{created_at}#{uuid.uuid4()}",
                "player": player,
                "score": score,
                "created_at": created_at,
                "expires_at": int((now + timedelta(days=TTL_DAYS)).timestamp()),
            }
        )
        return ScoreEntry(player, score, created_at)

    def top_scores(self, limit: int = 10, days: int = WINDOW_DAYS) -> list[ScoreEntry]:
        cutoff = _iso(self._now() - timedelta(days=days))
        kwargs = {"KeyConditionExpression": Key("pk").eq(PARTITION) & Key("sk").gte(cutoff)}
        entries: list[ScoreEntry] = []
        while True:
            page = self.table.query(**kwargs)
            entries.extend(
                ScoreEntry(i["player"], int(i["score"]), i["created_at"]) for i in page["Items"]
            )
            if "LastEvaluatedKey" not in page:
                break
            kwargs["ExclusiveStartKey"] = page["LastEvaluatedKey"]
        # Highest score first; on a tie, whoever got there first ranks higher.
        entries.sort(key=lambda e: (-e.score, e.created_at))
        return entries[:limit]


def create_table(dynamodb=None, name: str | None = None):
    """Create the leaderboard table and enable TTL. Safe to re-run.

    If the table already exists it is reused as-is (its key schema is not
    checked), and TTL is only turned on if it isn't already.
    """
    dynamodb = dynamodb or dynamodb_resource()
    name = name or os.environ.get("LEADERBOARD_TABLE", DEFAULT_TABLE)
    client = dynamodb.meta.client
    try:
        table = dynamodb.create_table(
            TableName=name,
            KeySchema=[
                {"AttributeName": "pk", "KeyType": "HASH"},
                {"AttributeName": "sk", "KeyType": "RANGE"},
            ],
            AttributeDefinitions=[
                {"AttributeName": "pk", "AttributeType": "S"},
                {"AttributeName": "sk", "AttributeType": "S"},
            ],
            BillingMode="PAY_PER_REQUEST",
        )
    except client.exceptions.ResourceInUseException:
        table = dynamodb.Table(name)
    table.wait_until_exists()

    # Turn on TTL so DynamoDB deletes scores once expires_at passes. Check first:
    # update_time_to_live raises a ValidationException if TTL is already enabled,
    # which would make re-running this setup fail.
    ttl = client.describe_time_to_live(TableName=name)["TimeToLiveDescription"]
    if ttl.get("TimeToLiveStatus") not in ("ENABLED", "ENABLING"):
        client.update_time_to_live(
            TableName=name,
            TimeToLiveSpecification={"Enabled": True, "AttributeName": "expires_at"},
        )
    return table


if __name__ == "__main__":
    t = create_table()
    print(f"Table {t.name} is ready")
