"""Turn decisions into the numbers and tables the portal shows. Pure pandas, no AWS."""

from __future__ import annotations

from collections import Counter
from typing import Any

import pandas as pd

DECISIONS = ["APPROVE", "REVIEW", "BLOCK"]
STOPPED = {"REVIEW", "BLOCK"}
VERDICTS = {"APPROVE": "Approved", "REVIEW": "Review", "BLOCK": "Blocked"}  # code: label shown

RULE_LABELS = {
    "new_device": "New device",
    "high_risk_merchant": "High-risk merchant",
    "velocity": "Velocity",
    "amount_spike": "Amount spike",
    "geo_mismatch": "Geo mismatch",
}


def rule_label(rule: str) -> str:
    return RULE_LABELS.get(rule, rule.replace("_", " ").capitalize())


def to_frame(decisions: list[dict[str, Any]]) -> pd.DataFrame:
    """One row per decision, with the columns the page uses (missing ones filled)."""
    columns = [
        "payment_id", "card_id", "decision", "risk_score", "amount", "currency",
        "merchant", "merchant_category", "country", "decided_at", "rules_fired",
        "investigation_status",
    ]  # fmt: skip
    df = pd.DataFrame(decisions, columns=columns)
    df["amount"] = pd.to_numeric(df["amount"], errors="coerce").fillna(0.0)
    df["risk_score"] = pd.to_numeric(df["risk_score"], errors="coerce").fillna(0.0)
    # ISO8601: times with and without milliseconds (pandas would otherwise guess one
    # format from the first row and silently drop the others)
    df["decided_at"] = pd.to_datetime(df["decided_at"], utc=True, format="ISO8601", errors="coerce")
    df["rules_fired"] = df["rules_fired"].apply(lambda r: r if isinstance(r, list) else [])
    return df


def totals(df: pd.DataFrame) -> dict[str, Any]:
    """Counts and shares per decision, and the money in blocked payments."""
    total = len(df)
    counts = {d: int((df["decision"] == d).sum()) for d in DECISIONS}
    share = {d: (counts[d] / total if total else 0.0) for d in DECISIONS}
    blocked_amount = float(df.loc[df["decision"] == "BLOCK", "amount"].sum())
    return {"total": total, "counts": counts, "share": share, "blocked_amount": blocked_amount}


def rule_counts(df: pd.DataFrame) -> pd.DataFrame:
    """How often each rule fired on stopped (review or block) payments, most first."""
    counter: Counter[str] = Counter()
    for rules in df.loc[df["decision"].isin(STOPPED), "rules_fired"]:
        counter.update(r.get("rule", "unknown") for r in rules)
    rows = [{"rule": rule_label(r), "count": n} for r, n in counter.most_common()]
    return pd.DataFrame(rows, columns=["rule", "count"])


def rules_text(rules: list[dict[str, Any]]) -> str:
    """The rules of one payment as readable text, for example "New device, Velocity"."""
    return ", ".join(rule_label(r.get("rule", "unknown")) for r in rules)


def payments(df: pd.DataFrame, choice: str = "All") -> pd.DataFrame:
    """Payments with one decision (or all), riskiest first. choice: All or a VERDICTS label."""
    if choice != "All":
        wanted = next(code for code, label in VERDICTS.items() if label == choice)
        df = df[df["decision"] == wanted]
    out = df.sort_values(["risk_score", "amount"], ascending=[False, False]).copy()
    out["verdict"] = out["decision"].map(VERDICTS).fillna(out["decision"])
    out["rules"] = out["rules_fired"].apply(rules_text)
    columns = ["verdict", "card_id", "amount", "merchant", "risk_score", "rules", "payment_id"]
    return out[columns].reset_index(drop=True)


def per_interval(df: pd.DataFrame, seconds: int = 10, last: int = 60) -> pd.DataFrame:
    """Decisions per time slice and type, for the timeline (the last slices, oldest first).

    A demo run lasts about a minute, so slices are 10 seconds. Labels are text so the chart
    draws one bar per slice instead of thin bars on a long time axis.
    """
    labels = list(VERDICTS.values())
    timed = df.dropna(subset=["decided_at"])
    if timed.empty:
        return pd.DataFrame(columns=labels)
    slot = timed["decided_at"].dt.floor(f"{seconds}s")
    table = pd.crosstab(slot, timed["decision"]).reindex(columns=DECISIONS, fill_value=0)
    table = table.rename(columns=VERDICTS).sort_index().tail(last)
    one_day = table.index.min().date() == table.index.max().date()
    table.index = table.index.strftime("%H:%M:%S" if one_day else "%m-%d %H:%M:%S")
    table.index.name = "time (UTC)"
    return table
