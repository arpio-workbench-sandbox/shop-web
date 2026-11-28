import sys
from pathlib import Path

import boto3
import pytest
from moto import mock_aws

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from leaderboard.store import create_table  # noqa: E402


@pytest.fixture
def table(monkeypatch):
    # Dummy credentials so nothing can reach real AWS; monkeypatch restores the
    # environment after each test.
    monkeypatch.setenv("AWS_ACCESS_KEY_ID", "test")
    monkeypatch.setenv("AWS_SECRET_ACCESS_KEY", "test")
    monkeypatch.setenv("AWS_DEFAULT_REGION", "us-east-1")
    monkeypatch.delenv("DYNAMODB_ENDPOINT_URL", raising=False)
    with mock_aws():
        yield create_table(boto3.resource("dynamodb"), "TestLeaderboard")
