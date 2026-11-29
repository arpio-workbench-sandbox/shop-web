"""Create the leaderboard table for local development (DynamoDB Local) and tests.

NOT for AWS: there the table comes from pong/infra/template.yaml via CloudFormation.

The key schema, attribute definitions, billing mode and TTL are read from that template's
LeaderboardTable resource, so the local table can't drift from production.

    DYNAMODB_ENDPOINT_URL=http://localhost:8001 python -m scripts.local_table [table-name]
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

import boto3
import yaml

TEMPLATE = Path(__file__).resolve().parents[2] / "infra" / "template.yaml"
LOCAL_TABLE_NAME = "PongLeaderboard-local"


class _CfnLoader(yaml.SafeLoader):
    """SafeLoader that tolerates CloudFormation short-form tags (!Ref, !Sub, !GetAtt, ...)."""


def _cfn_tag(loader, tag_suffix, node):
    if isinstance(node, yaml.ScalarNode):
        value = loader.construct_scalar(node)
    elif isinstance(node, yaml.SequenceNode):
        value = loader.construct_sequence(node, deep=True)
    else:
        value = loader.construct_mapping(node, deep=True)
    return {f"!{tag_suffix}": value}


_CfnLoader.add_multi_constructor("!", _cfn_tag)


def table_spec(template_path: Path = TEMPLATE) -> dict:
    """The LeaderboardTable resource's Properties from the CloudFormation template."""
    with open(template_path) as f:
        template = yaml.load(f, Loader=_CfnLoader)  # noqa: S506 - SafeLoader subclass
    return template["Resources"]["LeaderboardTable"]["Properties"]


def create_local_table(dynamodb=None, name: str = LOCAL_TABLE_NAME):
    """Create the table if it doesn't exist and make sure TTL is on. Safe to re-run.

    An existing table with this name is reused, so only point this at a local/test endpoint.
    """
    if dynamodb is None:
        endpoint = os.environ.get("DYNAMODB_ENDPOINT_URL")
        if not endpoint:
            raise SystemExit("Set DYNAMODB_ENDPOINT_URL to a DynamoDB Local endpoint; "
                             "AWS tables are created by CloudFormation.")
        dynamodb = boto3.resource("dynamodb", endpoint_url=endpoint)

    spec = table_spec()
    client = dynamodb.meta.client
    try:
        table = dynamodb.create_table(
            TableName=name,
            KeySchema=spec["KeySchema"],
            AttributeDefinitions=spec["AttributeDefinitions"],
            BillingMode=spec["BillingMode"],
        )
    except client.exceptions.ResourceInUseException:
        table = dynamodb.Table(name)
    table.wait_until_exists()

    # Turn on TTL so DynamoDB deletes scores once expires_at passes. Check first:
    # update_time_to_live raises a ValidationException if TTL is already enabled,
    # which would make re-running this setup fail.
    ttl_spec = spec["TimeToLiveSpecification"]
    ttl = client.describe_time_to_live(TableName=name)["TimeToLiveDescription"]
    if ttl.get("TimeToLiveStatus") not in ("ENABLED", "ENABLING"):
        client.update_time_to_live(
            TableName=name,
            TimeToLiveSpecification={
                "Enabled": bool(ttl_spec["Enabled"]),
                "AttributeName": ttl_spec["AttributeName"],
            },
        )
    return table


if __name__ == "__main__":
    t = create_local_table(name=sys.argv[1] if len(sys.argv) > 1 else LOCAL_TABLE_NAME)
    print(f"Table {t.name} is ready. Run the API with LEADERBOARD_TABLE={t.name}")
