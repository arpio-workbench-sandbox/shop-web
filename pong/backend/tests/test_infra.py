"""Checks on the CloudFormation template and the local-table script built from it."""

import shutil
import subprocess
import sys
from pathlib import Path

import boto3
import pytest
import yaml

from leaderboard.store import LeaderboardStore
from scripts.local_table import TEMPLATE, _CfnLoader, create_local_table, table_spec


@pytest.fixture(scope="module")
def template():
    with open(TEMPLATE) as f:
        return yaml.load(f, Loader=_CfnLoader)  # noqa: S506


def test_template_passes_cfn_lint():
    # cfn-lint installs a console script next to the interpreter (requirements-dev.txt).
    cfn_lint = shutil.which("cfn-lint", path=str(Path(sys.executable).parent)) or shutil.which("cfn-lint")
    assert cfn_lint, "cfn-lint is not installed; pip install -r requirements-dev.txt"
    result = subprocess.run([cfn_lint, str(TEMPLATE)], capture_output=True, text=True)
    assert result.returncode == 0, result.stdout + result.stderr


def test_table_has_no_fixed_name_and_is_retained(template):
    table = template["Resources"]["LeaderboardTable"]
    # No TableName: CloudFormation generates a unique one, so we never adopt someone else's table.
    assert "TableName" not in table["Properties"]
    assert table["DeletionPolicy"] == "Retain"
    assert table["UpdateReplacePolicy"] == "Retain"


def test_table_schema_matches_what_the_store_writes():
    spec = table_spec()
    assert spec["KeySchema"] == [
        {"AttributeName": "pk", "KeyType": "HASH"},
        {"AttributeName": "sk", "KeyType": "RANGE"},
    ]
    assert spec["TimeToLiveSpecification"] == {"AttributeName": "expires_at", "Enabled": True}


def test_lambda_gets_the_generated_table_name(template):
    env = template["Resources"]["ApiFunction"]["Properties"]["Environment"]["Variables"]
    assert env["LEADERBOARD_TABLE"] == {"!Ref": "LeaderboardTable"}


def test_lambda_role_can_only_query_and_put(template):
    policies = template["Resources"]["ApiFunctionRole"]["Properties"]["Policies"]
    statements = [s for p in policies for s in p["PolicyDocument"]["Statement"]]
    assert statements == [
        {
            "Effect": "Allow",
            "Action": ["dynamodb:Query", "dynamodb:PutItem"],
            "Resource": {"!GetAtt": "LeaderboardTable.Arn"},
        }
    ]


def test_api_routes_match_the_app(template):
    from leaderboard.app import app

    routed = {
        r["Properties"]["RouteKey"]
        for r in template["Resources"].values()
        if r["Type"] == "AWS::ApiGatewayV2::Route"
    }
    app_routes = {
        f"{m} {r.path}" for r in app.routes if r.path.startswith("/api/") for m in r.methods
    }
    assert routed == app_routes


def test_local_table_is_safe_to_rerun(table):
    LeaderboardStore(table).add_score("keep", 3)
    again = create_local_table(boto3.resource("dynamodb"), table.name)
    assert again.name == table.name
    assert [i["player"] for i in again.scan()["Items"]] == ["keep"]
    ttl = boto3.client("dynamodb").describe_time_to_live(TableName=table.name)
    assert ttl["TimeToLiveDescription"]["TimeToLiveStatus"] == "ENABLED"


def test_local_table_refuses_to_run_against_aws(monkeypatch):
    monkeypatch.delenv("DYNAMODB_ENDPOINT_URL", raising=False)
    with pytest.raises(SystemExit, match="CloudFormation"):
        create_local_table()


def test_template_path_points_at_infra():
    assert TEMPLATE == Path(__file__).resolve().parents[2] / "infra" / "template.yaml"
