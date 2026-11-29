"""End-to-end through the Lambda entry point with API Gateway HTTP API (v2) events.

Uses the real get_store() wiring: the table name comes from LEADERBOARD_TABLE, as in AWS.
"""

import base64
import json

import pytest

from leaderboard.app import get_store
from leaderboard.lambda_handler import handler


def http_event(method, path, body=None):
    return {
        "version": "2.0",
        "routeKey": f"{method} {path}",
        "rawPath": path,
        "rawQueryString": "",
        "headers": {"host": "abc123.execute-api.us-east-1.amazonaws.com",
                    "content-type": "application/json"},
        "requestContext": {
            "accountId": "123456789012",
            "apiId": "abc123",
            "domainName": "abc123.execute-api.us-east-1.amazonaws.com",
            "http": {"method": method, "path": path, "protocol": "HTTP/1.1",
                     "sourceIp": "203.0.113.1", "userAgent": "pytest"},
            "requestId": "req",
            "routeKey": f"{method} {path}",
            "stage": "$default",
            "time": "29/Nov/2026:00:00:00 +0000",
            "timeEpoch": 0,
        },
        "body": json.dumps(body) if body is not None else None,
        "isBase64Encoded": False,
    }


def response_json(resp):
    body = resp["body"]
    if resp.get("isBase64Encoded"):
        body = base64.b64decode(body).decode()
    return json.loads(body)


@pytest.fixture
def lambda_env(table, monkeypatch):
    monkeypatch.setenv("LEADERBOARD_TABLE", table.name)
    get_store.cache_clear()
    yield
    get_store.cache_clear()


def test_post_then_get_through_lambda(lambda_env):
    created = handler(http_event("POST", "/api/scores", {"player": "Ada", "score": 4}), None)
    assert created["statusCode"] == 201
    assert response_json(created)["player"] == "Ada"

    board = handler(http_event("GET", "/api/leaderboard"), None)
    assert board["statusCode"] == 200
    assert [(s["player"], s["score"]) for s in response_json(board)["scores"]] == [("Ada", 4)]


def test_invalid_score_is_422_through_lambda(lambda_env):
    resp = handler(http_event("POST", "/api/scores", {"player": "", "score": 4}), None)
    assert resp["statusCode"] == 422
