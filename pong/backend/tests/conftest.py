import os
import sys
from pathlib import Path

import boto3
import pytest
from moto import mock_aws

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from leaderboard.store import create_table  # noqa: E402


@pytest.fixture
def table():
    os.environ.update(
        AWS_ACCESS_KEY_ID="test", AWS_SECRET_ACCESS_KEY="test", AWS_DEFAULT_REGION="us-east-1"
    )
    os.environ.pop("DYNAMODB_ENDPOINT_URL", None)
    with mock_aws():
        yield create_table(boto3.resource("dynamodb"), "TestLeaderboard")
