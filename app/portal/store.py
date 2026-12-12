"""Read the fraud team's DynamoDB tables. Read only: the portal never writes.

Tables (owned by payment-fraud-platform, stack fraud-data):
    decisions  key payment_id; index card-decided (card_id, decided_at) for a card's history
    profiles   key card_id; a card's usual behaviour (average amount, devices, country)

Names come from DECISIONS_TABLE and PROFILES_TABLE. In EKS the pod gets its AWS access from
EKS Pod Identity (role pfp-<env>-portal-reader-role); on a laptop, from your own AWS profile.

Scanning every decision is fine for a demo (about 1,000 items, under 1 MB). At real volume
the portal would read pre-computed totals or query Athena instead of scanning.
"""

from __future__ import annotations

import os
from decimal import Decimal
from typing import Any

CARD_INDEX = "card-decided"
MAX_SCAN_ITEMS = 20_000  # safety stop: never pull a whole production table into memory


def plain(value: Any) -> Any:
    """DynamoDB values as plain Python: Decimal becomes int or float, recursively."""
    if isinstance(value, Decimal):
        return int(value) if value == value.to_integral_value() else float(value)
    if isinstance(value, dict):
        return {k: plain(v) for k, v in value.items()}
    if isinstance(value, list):
        return [plain(v) for v in value]
    return value


class DecisionStore:
    def __init__(self, decisions_table: Any, profiles_table: Any) -> None:
        self._decisions = decisions_table  # boto3 DynamoDB Table resources
        self._profiles = profiles_table

    @classmethod
    def from_env(cls) -> DecisionStore:
        """Built from DECISIONS_TABLE and PROFILES_TABLE (and the usual AWS settings)."""
        decisions, profiles = os.environ.get("DECISIONS_TABLE"), os.environ.get("PROFILES_TABLE")
        if not (decisions and profiles):
            raise RuntimeError("Set DECISIONS_TABLE and PROFILES_TABLE")
        import boto3

        dynamodb = boto3.resource("dynamodb")
        return cls(dynamodb.Table(decisions), dynamodb.Table(profiles))

    def all_decisions(self, max_items: int = MAX_SCAN_ITEMS) -> list[dict[str, Any]]:
        """Every decision, following DynamoDB's pages, up to max_items."""
        items: list[dict[str, Any]] = []
        kwargs: dict[str, Any] = {}
        while len(items) < max_items:
            page = self._decisions.scan(**kwargs)
            items.extend(plain(i) for i in page.get("Items", []))
            if "LastEvaluatedKey" not in page:
                break
            kwargs["ExclusiveStartKey"] = page["LastEvaluatedKey"]
        return items[:max_items]

    def card_history(self, card_id: str, limit: int = 50) -> list[dict[str, Any]]:
        """A card's decisions, newest first, through the card-decided index."""
        from boto3.dynamodb.conditions import Key

        page = self._decisions.query(
            IndexName=CARD_INDEX,
            KeyConditionExpression=Key("card_id").eq(card_id),
            ScanIndexForward=False,
            Limit=limit,
        )
        return [plain(i) for i in page.get("Items", [])]

    def card_profile(self, card_id: str) -> dict[str, Any] | None:
        """The card's profile, or None if the card is unknown."""
        item = self._profiles.get_item(Key={"card_id": card_id}).get("Item")
        return plain(item) if item else None
