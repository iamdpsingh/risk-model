import copy
from datetime import UTC, datetime
from decimal import Decimal

import pytest

from risk_model.boundary import digest, execute


def calculate(sample, policy):
    for record in sample["records"]:
        record["payload_sha256"] = digest(record["payload"])
    return execute(sample, policy, "researcher", now=datetime(2026, 12, 5, 12, tzinfo=UTC))["data"]


def append_record(sample, policy, payload, source_id=None):
    identity = source_id or "extra-" + str(len(sample["records"]))
    at = payload.get("at", "2026-12-01T12:00:00Z")
    record = {
        "source_id": identity,
        "published_at": at,
        "captured_at": at,
        "rights": "synthetic",
        "archived_publication_proven": False,
        "payload_sha256": digest(payload),
        "payload": payload,
    }
    sample["records"].append(record)
    policy["permitted_sources"].append(identity)
    return record


def test_exact_exposure_tail_and_scenario_reference(sample, policy):
    d = calculate(sample, policy)
    assert Decimal(d["nav"]) == 2000 and Decimal(d["exposures"]["A"]) == 1000
    assert Decimal(d["gross_leverage"]) == Decimal(".5")
    assert Decimal(d["historical_tail"]["var"]) == 50
    assert Decimal(d["historical_tail"]["expected_shortfall"]) == 50
    assert (
        Decimal(d["scenarios"][0]["pnl"]) == -200
        and Decimal(d["scenarios"][0]["stressed_nav"]) == 1800
    )
    assert sum(d["risk_contributions"].values()) == pytest.approx(
        d["portfolio_volatility_per_period"], abs=1e-12
    )
    assert d["parametric_monte_carlo"]["paths"] == 1000


def test_fractional_tail_not_naive_rounded_top_count():
    from risk_model.engine import tail

    d = tail([Decimal(v) for v in ["1", "2", "3", "4"]], Decimal(".625"))
    assert d["var"] == 3 and d["expected_shortfall"] == Decimal(11) / 3
    assert tail([Decimal("-4"), Decimal("-2")], Decimal(".5"))["var"] == -4


def test_unpriced_is_unavailable_never_zero(sample, policy):
    sample["records"][0]["payload"]["price"] = None
    d = calculate(sample, policy)
    assert d["nav"] is None and d["known_exposures"]["A"] is None and d["historical_tail"] is None


def test_missing_and_short_histories_are_explicit(sample, policy):
    sample["records"] = [r for r in sample["records"] if r["payload"]["kind"] != "returns"]
    d = calculate(sample, policy)
    assert d["state"] == "EXPOSURES_ONLY" and d["historical_tail"] is None


def test_insufficient_common_rows_are_unavailable(sample, policy):
    sample["options"]["minimum_observations"] = 100
    assert calculate(sample, policy)["historical_tail"] is None


def test_signed_foreign_position_and_currency_accounting(sample, policy):
    p = sample["records"][0]["payload"]
    p.update(currency="EUR", quantity="-10", fx_base_per_local="1.10")
    sample["records"][1]["payload"]["amount"] = "3000"
    d = calculate(sample, policy)
    assert Decimal(d["exposures"]["A"]) == -1100
    assert Decimal(d["nav"]) == 1900


@pytest.mark.parametrize(
    "change",
    [
        "base_fx",
        "stale",
        "future",
        "duplicate_position",
        "unknown_history",
        "overlap",
        "scenario_missing",
        "nav",
    ],
)
def test_invalid_snapshot_cannot_be_qualified(sample, policy, change):
    if change == "base_fx":
        sample["records"][0]["payload"]["fx_base_per_local"] = "2"
    elif change == "stale":
        sample["records"][0]["payload"]["price_at"] = "2026-01-01T00:00:00Z"
    elif change == "future":
        sample["records"][0]["payload"]["price_at"] = "2027-01-01T00:00:00Z"
    elif change == "duplicate_position":
        append_record(sample, policy, copy.deepcopy(sample["records"][0]["payload"]))
    elif change == "unknown_history":
        sample["records"][2]["payload"]["instrument"] = "UNKNOWN"
    elif change == "overlap":
        sample["records"][2]["payload"]["observations"][1]["start_at"] = sample["records"][2][
            "payload"
        ]["observations"][0]["start_at"]
    elif change == "scenario_missing":
        sample["records"][-1]["payload"]["returns_by_instrument"] = {}
    elif change == "nav":
        sample["records"][1]["payload"]["amount"] = "-2000"
    with pytest.raises(ValueError):
        calculate(sample, policy)


def test_covariance_psd_singular_and_constant_series():
    from risk_model.engine import covariance, factor

    c = covariance({"a": [1.0, 2.0, 3.0], "b": [2.0, 4.0, 6.0]}, 0.0)
    lower = factor(c, ["a", "b"])
    assert lower[0][0] ** 2 == pytest.approx(c["a"]["a"])
    assert lower[1][0] * lower[0][0] == pytest.approx(c["b"]["a"])
    with pytest.raises(ValueError):
        factor({"a": {"a": 1, "b": 2}, "b": {"a": 2, "b": 1}}, ["a", "b"])


def test_fully_hedged_positions_zero_covariance_risk(sample, policy):
    extra = copy.deepcopy(sample["records"][0]["payload"])
    extra.update(instrument="B", quantity="-10")
    append_record(sample, policy, extra)
    history = copy.deepcopy(sample["records"][2]["payload"])
    history["instrument"] = "B"
    append_record(sample, policy, history)
    sample["records"][3]["payload"]["returns_by_instrument"]["B"] = "-0.2"
    sample["options"]["covariance_shrinkage"] = "0"
    d = calculate(sample, policy)
    assert Decimal(d["historical_tail"]["var"]) == 0
    assert d["portfolio_volatility_per_period"] == pytest.approx(0, abs=1e-12)
