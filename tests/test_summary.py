from portal.summary import payments, per_interval, rule_counts, rule_label, to_frame, totals


def decision(pid, verdict, amount=10.0, risk=0.0, rules=(), at="2026-12-11T17:25:09.932Z"):
    return {
        "payment_id": pid,
        "card_id": f"card-{pid}",
        "decision": verdict,
        "risk_score": risk,
        "amount": amount,
        "merchant": "Shop",
        "decided_at": at,
        "rules_fired": [{"rule": r, "weight": 0.2, "detail": "x"} for r in rules],
    }


SAMPLE = [
    decision("p1", "APPROVE"),
    decision("p2", "APPROVE", at="2026-12-11T17:26:01Z"),
    decision("p3", "REVIEW", risk=0.5, rules=["new_device", "velocity"]),
    decision("p4", "BLOCK", amount=500.0, risk=0.95, rules=["new_device", "amount_spike"]),
    decision("p5", "BLOCK", amount=100.0, risk=1.0, rules=["geo_mismatch"]),
]


def test_totals_counts_shares_and_blocked_amount():
    t = totals(to_frame(SAMPLE))
    assert t["total"] == 5
    assert t["counts"] == {"APPROVE": 2, "REVIEW": 1, "BLOCK": 2}
    assert t["share"]["BLOCK"] == 0.4
    assert t["blocked_amount"] == 600.0


def test_totals_of_nothing():
    t = totals(to_frame([]))
    assert t["total"] == 0
    assert t["share"]["APPROVE"] == 0.0


def test_rule_counts_only_stopped_payments_most_first():
    approved_with_rule = decision("p6", "APPROVE", rules=["velocity"])
    rc = rule_counts(to_frame([*SAMPLE, approved_with_rule]))
    assert rc.iloc[0].to_dict() == {"rule": "New device", "count": 2}
    assert dict(zip(rc["rule"], rc["count"], strict=True))["Velocity"] == 1  # p6 not counted
    assert len(rc) == 4


def test_payments_filter_riskiest_first():
    blocked = payments(to_frame(SAMPLE), "Blocked")
    assert list(blocked["payment_id"]) == ["p5", "p4"]
    assert set(blocked["verdict"]) == {"Blocked"}
    assert blocked.loc[1, "rules"] == "New device, Amount spike"
    assert list(payments(to_frame(SAMPLE), "Review")["payment_id"]) == ["p3"]
    assert len(payments(to_frame(SAMPLE), "Approved")) == 2


def test_payments_all_keeps_everything():
    everything = payments(to_frame(SAMPLE))
    assert len(everything) == 5
    assert everything.loc[0, "payment_id"] == "p5"


def test_per_interval_slices_and_readable_labels():
    table = per_interval(to_frame(SAMPLE))
    assert list(table.columns) == ["Approved", "Review", "Blocked"]
    assert list(table.index) == ["17:25:00", "17:26:00"]  # 17:25:09 falls in the 17:25:00 slice
    assert int(table.to_numpy().sum()) == 5


def test_per_interval_shows_dates_when_runs_are_on_different_days():
    two_days = [*SAMPLE, decision("p9", "APPROVE", at="2026-12-12T09:00:03Z")]
    table = per_interval(to_frame(two_days))
    assert table.index[-1] == "12-12 09:00:00"
    assert len(per_interval(to_frame(two_days), last=1)) == 1


def test_missing_fields_do_not_break_the_page():
    df = to_frame([{"payment_id": "p1", "decision": "BLOCK"}])
    assert totals(df)["blocked_amount"] == 0.0
    assert rule_counts(df).empty
    assert per_interval(df).empty


def test_rule_label_for_unknown_rule():
    assert rule_label("night_time") == "Night time"
