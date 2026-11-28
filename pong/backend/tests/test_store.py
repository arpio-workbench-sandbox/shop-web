from datetime import datetime, timedelta, timezone

import boto3

from leaderboard.store import LeaderboardStore, create_table


class Clock:
    def __init__(self, start):
        self.t = start

    def __call__(self):
        return self.t


NOW = datetime(2026, 11, 28, 12, 0, tzinfo=timezone.utc)


def test_returns_top_10_sorted_by_score(table):
    store = LeaderboardStore(table, now=Clock(NOW))
    for i in range(15):
        store.add_score(f"p{i}", i)
    top = store.top_scores()
    assert [e.score for e in top] == list(range(14, 4, -1))
    assert len(top) == 10


def test_excludes_scores_older_than_7_days(table):
    clock = Clock(NOW - timedelta(days=7, minutes=1))
    store = LeaderboardStore(table, now=clock)
    store.add_score("old", 999)
    clock.t = NOW - timedelta(days=6, hours=23)
    store.add_score("recent", 5)
    clock.t = NOW
    assert [e.player for e in store.top_scores()] == ["recent"]


def test_ties_rank_earliest_first(table):
    clock = Clock(NOW - timedelta(hours=2))
    store = LeaderboardStore(table, now=clock)
    store.add_score("first", 10)
    clock.t = NOW - timedelta(hours=1)
    store.add_score("second", 10)
    clock.t = NOW
    assert [e.player for e in store.top_scores()] == ["first", "second"]


def test_sets_ttl_one_day_past_window(table):
    store = LeaderboardStore(table, now=Clock(NOW))
    store.add_score("p", 1)
    item = table.scan()["Items"][0]
    assert int(item["expires_at"]) == int((NOW + timedelta(days=8)).timestamp())


def test_paginates_through_large_windows(table):
    store = LeaderboardStore(table, now=Clock(NOW))
    big_name = "x" * 20
    for i in range(300):
        store.add_score(big_name, i % 50)
    # Force tiny pages to exercise LastEvaluatedKey handling.
    original = table.query
    table_query_calls = []

    def small_pages(**kw):
        table_query_calls.append(kw)
        return original(Limit=7, **kw)

    store.table = type("T", (), {"query": staticmethod(small_pages)})()
    top = store.top_scores()
    assert len(table_query_calls) > 1
    assert [e.score for e in top] == [49] * 6 + [48] * 4


def test_create_table_is_safe_to_rerun(table):
    LeaderboardStore(table, now=Clock(NOW)).add_score("keep", 3)
    again = create_table(boto3.resource("dynamodb"), table.name)
    assert again.name == table.name
    assert [i["player"] for i in again.scan()["Items"]] == ["keep"]
    ttl = boto3.client("dynamodb").describe_time_to_live(TableName=table.name)
    assert ttl["TimeToLiveDescription"]["TimeToLiveStatus"] == "ENABLED"
