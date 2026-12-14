"""Risk analytics portal: payment fraud page (read only).

Run locally (needs read access to the fraud tables with your AWS profile):
    $env:DECISIONS_TABLE="pfp-dev-fraud-decisions"; $env:PROFILES_TABLE="pfp-dev-fraud-profiles"
    $env:AWS_REGION="us-east-1"; streamlit run app/streamlit_app.py --server.address localhost
"""

from __future__ import annotations

import os

import plotly.express as px
import streamlit as st
from botocore.exceptions import BotoCoreError, ClientError

from portal.store import DecisionStore
from portal.summary import (
    VERDICTS,
    investigations,
    payments,
    per_interval,
    report_html,
    report_title,
    rule_counts,
    rules_text,
    to_frame,
    totals,
)

CACHE_SECONDS = 60
ENVIRONMENT = os.environ.get("PORTAL_ENVIRONMENT", "dev")
# Readable on light and dark backgrounds; the same colors in the table and the chart
VERDICT_COLORS = {"Approved": "#378ADD", "Review": "#EF9F27", "Blocked": "#E24B4A"}
PAYMENT_COLUMNS = {
    "verdict": "Decision",
    "card_id": "Card",
    "amount": st.column_config.NumberColumn("Amount", format="dollar"),
    "merchant": "Merchant",
    "risk_score": st.column_config.NumberColumn("Risk", format="%.2f"),
    "rules": "Rules",
    "payment_id": "Payment",
    "decided_at": st.column_config.DatetimeColumn("Decided (UTC)", format="YYYY-MM-DD HH:mm:ss"),
    "country": "Country",
}

st.set_page_config(page_title="Risk analytics portal", layout="wide")


@st.cache_resource
def get_store() -> DecisionStore:
    return DecisionStore.from_env()


@st.cache_data(ttl=CACHE_SECONDS, show_spinner="Reading decisions...")
def load_decisions() -> list[dict]:
    return get_store().all_decisions()


st.title("Payment fraud")
left, right = st.columns([4, 1])
left.caption(f"{ENVIRONMENT} · read only · refreshed every {CACHE_SECONDS} s")
if right.button("Refresh now"):
    load_decisions.clear()

try:
    decisions = load_decisions()
except RuntimeError as err:  # tables not configured
    st.error(str(err))
    st.stop()
except (ClientError, BotoCoreError) as err:
    st.error(f"Couldn't read the fraud decisions. Check your AWS access. ({err})")
    st.stop()

if not decisions:
    st.info("No decisions yet. Run a demo session in the fraud pipeline (send-payments:dev).")
    st.stop()

df = to_frame(decisions)
t = totals(df)

# ------------------------------------------------------------------ totals
# st.metric is display only (not clickable); the button row below does the filtering.
tiles = st.columns(4)
tiles[0].metric("Decisions", f"{t['total']:,}")
tiles[0].caption("all payments")
for tile, code in zip(tiles[1:], VERDICTS, strict=True):
    tile.metric(VERDICTS[code], f"{t['counts'][code]:,}")
    share = f"{t['share'][code]:.1%} of all"
    tile.caption(f"${t['blocked_amount']:,.0f} stopped" if code == "BLOCK" else share)

# ---------------------------------------------------------- show payments
choice = st.segmented_control("Show payments", ["All", *VERDICTS.values()], default="Blocked")
shown = payments(df, choice or "All")  # clicking the active button clears it: show all
st.dataframe(
    shown.style.map(lambda v: f"color: {VERDICT_COLORS.get(v, 'inherit')}", subset=["verdict"]),
    hide_index=True,
    width="stretch",
    height=320,
    column_config=PAYMENT_COLUMNS,
)
st.caption(f"{len(shown):,} payments, riskiest first")

# ------------------------------------------------------------- AI reports
st.subheader("AI investigation reports")
reports, waiting = investigations(decisions)
if reports:
    picked = st.selectbox(
        "Choose a report",
        range(len(reports)),
        format_func=lambda i: report_title(reports[i]),
    )
    with st.container(border=True):
        st.html(report_html(reports[picked]))
else:
    st.write("No reports yet.")
st.caption(f"{len(reports):,} reports · {waiting:,} payments waiting for the AI agent")

# ---------------------------------------------------------------- charts
chart_left, chart_right = st.columns(2)
with chart_left:
    st.subheader("Why payments were stopped")
    rules = rule_counts(df)
    if rules.empty:
        st.write("No payments were stopped.")
    else:
        fig = px.bar(rules, x="count", y="rule", orientation="h", text="count")
        fig.update_layout(yaxis={"autorange": "reversed", "title": None}, xaxis_title=None)
        fig.update_layout(height=300, margin={"l": 0, "r": 0, "t": 10, "b": 0})
        st.plotly_chart(fig, width="stretch")
        st.caption("Review and block decisions; one payment can fire several rules.")
with chart_right:
    st.subheader("Decisions per 10 seconds")
    st.bar_chart(per_interval(df), color=list(VERDICT_COLORS.values()), height=300)
    st.caption("Latest 60 time slices with payments, in UTC.")

# --------------------------------------------------------------- card lookup
st.subheader("Look up a card")
card_id = st.text_input("Card ID", placeholder="card-r1211172405-1076").strip()
if card_id:
    store = get_store()
    try:
        history, profile = store.card_history(card_id), store.card_profile(card_id)
    except (ClientError, BotoCoreError) as err:
        st.error(f"Couldn't read this card. ({err})")
        st.stop()
    if not history and not profile:
        st.warning("No decisions or profile for this card.")
    if profile:
        p1, p2, p3, p4 = st.columns(4)
        p1.metric("Payments seen", profile.get("payment_count", 0))
        p2.metric("Usual amount", f"${profile.get('avg_amount', 0):,.2f}")
        p3.metric("Home country", profile.get("home_country", "?"))
        p4.metric("Known devices", len(profile.get("known_devices", [])))
    if history:
        card = to_frame(history)
        card["verdict"] = card["decision"].map(VERDICTS)
        card["rules"] = card["rules_fired"].apply(rules_text)
        columns = ["decided_at", "verdict", "amount", "merchant", "country", "risk_score", "rules"]
        st.dataframe(card[columns], hide_index=True, width="stretch", column_config=PAYMENT_COLUMNS)
