"""Turn decisions into the numbers and tables the portal shows. Pure pandas, no AWS."""

from __future__ import annotations

from collections import Counter
from html import escape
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

# The AI agent's answers (payment-fraud-platform, docs/DATA-CONTRACT.md section 4).
# code: (label shown, color); the same colors as the decisions
AGENT_VERDICTS = {
    "LIKELY_FRAUD": ("Likely fraud", "#E24B4A"),
    "LIKELY_LEGIT": ("Likely legitimate", "#378ADD"),
    "NEEDS_MORE_INFO": ("Needs more information", "#EF9F27"),
}
EVIDENCE_SOURCES = {
    "get_case": "The payment",
    "get_customer_profile": "Customer profile",
    "get_recent_activity": "Before the payment",
    "get_later_activity": "After the payment",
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


def investigations(decisions: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], int]:
    """Payments with a finished AI report (newest report first), and how many still wait."""
    done = [
        d
        for d in decisions
        if d.get("investigation_status") == "COMPLETED" and d.get("investigation")
    ]
    done.sort(key=lambda d: str(d["investigation"].get("completed_at", "")), reverse=True)
    waiting = sum(d.get("investigation_status") in ("PENDING", "FAILED") for d in decisions)
    return done, waiting


def report_title(decision: dict[str, Any]) -> str:
    """One line for the list of reports, for example "Likely fraud: $4.49 at GiftCardHub"."""
    code = decision["investigation"].get("verdict", "")
    label, _ = AGENT_VERDICTS.get(code, (code or "No verdict", ""))
    amount, shop = float(decision.get("amount", 0)), decision.get("merchant", "?")
    return f"{label}: ${amount:,.2f} at {shop} ({decision['payment_id']})"


def report_html(decision: dict[str, Any]) -> str:
    """The AI report as HTML. Every value is escaped: the report can repeat a merchant name
    that a stranger wrote, so nothing in it may become a link, an image or code on the page."""
    report = decision["investigation"]
    code = str(report.get("verdict", ""))
    label, color = AGENT_VERDICTS.get(code, (code or "No verdict", "inherit"))
    payment = [
        f"${float(decision.get('amount', 0)):,.2f}",
        decision.get("merchant", "?"),
        decision.get("country", "?"),
        VERDICTS.get(decision.get("decision", ""), "?"),
        decision.get("card_id", "?"),
        str(decision.get("timestamp", ""))[:19].replace("T", " ") + " UTC",
    ]
    evidence = "".join(
        f"<tr><td style='padding:4px 24px 4px 0'>{_text(e.get('finding'))}</td>"
        f"<td style='padding:4px 0;white-space:nowrap;vertical-align:top;opacity:.7'>"
        f"{_text(EVIDENCE_SOURCES.get(e.get('source'), e.get('source')))}</td></tr>"
        for e in report.get("evidence", [])
    )
    actions = "".join(f"<li>{_text(a)}</li>" for a in report.get("recommended_actions", []))
    written = str(report.get("completed_at", ""))[:16].replace("T", " ")
    return (
        f"<p><strong style='color:{color};font-size:1.2em'>{_text(label)}</strong>"
        f" &middot; {_text(report.get('confidence', '?'))} confidence</p>"
        f"<p style='opacity:.7'>{' &middot; '.join(_text(p) for p in payment)}</p>"
        f"<p>{_text(report.get('summary'))}</p>"
        "<table style='border:none'><thead><tr><th style='text-align:left'>Evidence</th>"
        f"<th style='text-align:left'>Found in</th></tr></thead>"
        f"<tbody>{evidence}</tbody></table>"
        f"<p style='margin-top:1em'><strong>Suggested next steps</strong></p><ul>{actions}</ul>"
        f"<p style='opacity:.7'>Written by AI ({_text(report.get('model_id', '?'))}) on "
        f"{_text(written)} UTC. It can make mistakes: a person makes the final decision.</p>"
    )


def _text(value: Any) -> str:
    return escape(str(value if value is not None else ""))
