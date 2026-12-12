from decimal import Decimal

import boto3
import pytest
from moto import mock_aws

from portal.store import CARD_INDEX, DecisionStore, plain

REGION = "us-east-1"


@pytest.fixture
def store(monkeypatch):
    monkeypatch.setenv("AWS_DEFAULT_REGION", REGION)
    monkeypatch.setenv("AWS_ACCESS_KEY_ID", "testing")
    monkeypatch.setenv("AWS_SECRET_ACCESS_KEY", "testing")
    with mock_aws():
        db = boto3.resource("dynamodb", region_name=REGION)
        decisions = db.create_table(
            TableName="decisions",
            KeySchema=[{"AttributeName": "payment_id", "KeyType": "HASH"}],
            AttributeDefinitions=[
                {"AttributeName": "payment_id", "AttributeType": "S"},
                {"AttributeName": "card_id", "AttributeType": "S"},
                {"AttributeName": "decided_at", "AttributeType": "S"},
            ],
            GlobalSecondaryIndexes=[
                {
                    "IndexName": CARD_INDEX,
                    "KeySchema": [
                        {"AttributeName": "card_id", "KeyType": "HASH"},
                        {"AttributeName": "decided_at", "KeyType": "RANGE"},
                    ],
                    "Projection": {"ProjectionType": "ALL"},
                }
            ],
            BillingMode="PAY_PER_REQUEST",
        )
        profiles = db.create_table(
            TableName="profiles",
            KeySchema=[{"AttributeName": "card_id", "KeyType": "HASH"}],
            AttributeDefinitions=[{"AttributeName": "card_id", "AttributeType": "S"}],
            BillingMode="PAY_PER_REQUEST",
        )
        with decisions.batch_writer() as w:
            for i in range(30):
                w.put_item(
                    Item={
                        "payment_id": f"p{i:03d}",
                        "card_id": "card-a" if i < 3 else f"card-{i}",
                        "decided_at": f"2026-12-11T17:{i:02d}:00Z",
                        "decision": "APPROVE",
                        "amount": Decimal("12.50"),
                        "risk_score": Decimal("0"),
                        "pad": "x" * 40_000,  # big items force several scan pages
                    }
                )
        profiles.put_item(
            Item={"card_id": "card-a", "payment_count": Decimal(3), "avg_amount": Decimal("12.5")}
        )
        monkeypatch.setenv("DECISIONS_TABLE", "decisions")
        monkeypatch.setenv("PROFILES_TABLE", "profiles")
        yield DecisionStore.from_env()


def test_all_decisions_follows_every_page(store):
    items = store.all_decisions()
    assert len(items) == 30
    assert items[0]["amount"] == 12.5  # Decimal converted


def test_all_decisions_stops_at_the_limit(store):
    assert len(store.all_decisions(max_items=5)) == 5


def test_card_history_newest_first(store):
    history = store.card_history("card-a")
    assert [h["payment_id"] for h in history] == ["p002", "p001", "p000"]


def test_card_profile_known_and_unknown(store):
    assert store.card_profile("card-a") == {
        "card_id": "card-a",
        "payment_count": 3,
        "avg_amount": 12.5,
    }
    assert store.card_profile("card-zzz") is None


def test_from_env_needs_both_tables(monkeypatch):
    monkeypatch.delenv("DECISIONS_TABLE", raising=False)
    monkeypatch.setenv("PROFILES_TABLE", "profiles")
    with pytest.raises(RuntimeError, match="DECISIONS_TABLE"):
        DecisionStore.from_env()


def test_plain_converts_nested_decimals():
    assert plain({"a": [Decimal("1"), Decimal("0.45")], "b": "x"}) == {"a": [1, 0.45], "b": "x"}
