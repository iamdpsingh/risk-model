"""Evaluate frozen, out-of-sample VaR forecasts against realized losses."""

import argparse
import math
import sys
from datetime import UTC, datetime
from decimal import Decimal
from fractions import Fraction
from typing import Annotated, Literal

from pydantic import Field

from .boundary import (
    Currency,
    Identifier,
    Model,
    Money,
    Probability,
    Timestamp,
    canonical,
    digest,
    read_json,
)


class Observation(Model):
    forecast_available_at: Timestamp
    start_at: Timestamp
    end_at: Timestamp
    realized_available_at: Timestamp
    var: Money
    realized_loss: Money


class Study(Model):
    schema_version: Literal["var-coverage-v1"]
    forecast_id: Identifier
    base_currency: Currency
    as_of: Timestamp
    confidence: Annotated[Probability, Field(ge=Decimal("0.5"), le=Decimal("0.9999"))]
    observations: Annotated[list[Observation], Field(min_length=1, max_length=10000)]


def binomial_tails(n, k, p):
    # Sum the exact binomial distribution numerically, avoiding integer overflow
    # and recurrences initialized at a probability that can underflow to zero.
    upper, lower = [], []
    lg_n = math.lgamma(n + 1)
    log_p, log_q = math.log(p), math.log1p(-p)
    for j in range(n + 1):
        probability = math.exp(
            lg_n - math.lgamma(j + 1) - math.lgamma(n - j + 1) + j * log_p + (n - j) * log_q
        )
        if j <= k:
            lower.append(probability)
        if j >= k:
            upper.append(probability)
    return min(1.0, math.fsum(lower)), min(1.0, math.fsum(upper))


def assess(raw, *, now=None):
    study = Study.model_validate(raw)
    clock = now or datetime.now(UTC)
    if clock.tzinfo is None or clock.utcoffset().total_seconds() or study.as_of > clock:
        raise ValueError("Study cutoff must be known to an aware UTC clock")
    previous = None
    exceptions = []
    for row in study.observations:
        if (
            not row.forecast_available_at
            <= row.start_at
            < row.end_at
            <= row.realized_available_at
            <= study.as_of
        ):
            raise ValueError("Forecast and loss availability must bracket the evaluated period")
        if previous is not None and row.start_at < previous:
            raise ValueError("Study periods must be ordered and nonoverlapping")
        previous = row.end_at
        exceptions.append(row.realized_loss > row.var)
    n, k = len(exceptions), sum(exceptions)
    p = float(1 - Fraction(study.confidence))
    lower, upper = binomial_tails(n, k, p)
    pvalue = min(1.0, 2 * min(lower, upper))
    transitions = {name: 0 for name in ("00", "01", "10", "11")}
    for left, right in zip(exceptions, exceptions[1:], strict=False):
        transitions[f"{int(left)}{int(right)}"] += 1
    return {
        "schema_version": "var-coverage-result-v1",
        "forecast_id": study.forecast_id,
        "base_currency": study.base_currency,
        "as_of": study.as_of,
        "input_sha256": digest(raw),
        "periods": n,
        "exceptions": k,
        "exception_ordinals": [i for i, value in enumerate(exceptions, 1) if value],
        "expected_exceptions": n * p,
        "observed_exception_rate": k / n,
        "binomial_equal_tail_p_value": pvalue,
        "status": "REJECTED_AT_5_PERCENT"
        if pvalue < 0.05
        else ("LOW_INFORMATION" if n * p < 5 else "NOT_REJECTED"),
        "transitions": transitions,
        "assumptions": [
            "Fixed confidence and comparable forecast horizons.",
            "Binomial coverage assumes independent exception indicators.",
            "Operator-supplied availability and losses require separate verification.",
        ],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--file", required=True)
    args = parser.parse_args()
    try:
        print(canonical(assess(read_json(args.file))))
        return 0
    except (ValueError, OSError, ArithmeticError, RecursionError):
        print(
            "VaR coverage study rejected. Check the file and point-in-time inputs.", file=sys.stderr
        )
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
