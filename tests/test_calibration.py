import json
import sys
from datetime import UTC, datetime, timedelta
from fractions import Fraction
from math import comb

import pytest

from risk_model.calibration import assess, binomial_tails, main

DAY = datetime(2025, 1, 1, tzinfo=UTC)


def study():
    rows = []
    for i, value in enumerate(["-1", "10", "11", "12", "7"]):
        start = DAY + timedelta(days=i)
        end = start + timedelta(days=1)
        rows.append(
            {
                "forecast_available_at": start.isoformat(),
                "start_at": start.isoformat(),
                "end_at": end.isoformat(),
                "realized_available_at": end.isoformat(),
                "var": "10",
                "realized_loss": value,
            }
        )
    return {
        "schema_version": "var-coverage-v1",
        "forecast_id": "synthetic",
        "base_currency": "USD",
        "as_of": (DAY + timedelta(days=5)).isoformat(),
        "confidence": "0.9",
        "observations": rows,
    }


@pytest.mark.parametrize("k", [0, 2, 10])
def test_tails_match_rational_reference(k):
    probabilities = [
        comb(10, i) * Fraction(1, 10) ** i * Fraction(9, 10) ** (10 - i) for i in range(11)
    ]
    assert binomial_tails(10, k, 0.1) == pytest.approx(
        [sum(probabilities[: k + 1]), sum(probabilities[k:])], abs=1e-14
    )


def test_loss_orientation_ties_and_clustering():
    result = assess(study(), now=DAY + timedelta(days=7))
    assert result["exception_ordinals"] == [3, 4]
    assert result["transitions"] == {"00": 1, "01": 1, "10": 1, "11": 1}
    assert result["status"] == "LOW_INFORMATION"


@pytest.mark.parametrize("kind", ["late", "overlap", "future_loss", "bad_decimal"])
def test_rejects_unusable_studies(kind):
    raw = study()
    first, second, *rest = raw["observations"]
    if kind == "late":
        first["forecast_available_at"] = first["end_at"]
    elif kind == "overlap":
        second["start_at"] = first["start_at"]
        second["forecast_available_at"] = first["start_at"]
    elif kind == "future_loss":
        rest[-1]["realized_available_at"] = (DAY + timedelta(days=7)).isoformat()
    else:
        first["realized_loss"] = 10.01
    with pytest.raises(ValueError):
        assess(raw, now=DAY + timedelta(days=8))


def test_cli_has_valid_report_and_redacts_invalid_data(tmp_path, monkeypatch, capsys):
    path = tmp_path / "study.json"
    monkeypatch.setattr(sys, "argv", ["coverage", "--file", str(path)])
    path.write_text(json.dumps(study()))
    assert main() == 0
    assert json.loads(capsys.readouterr().out)["exceptions"] == 2
    path.write_text('{"sensitive": true}')
    assert main() == 2
    assert "sensitive" not in capsys.readouterr().err
