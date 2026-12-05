"""Exact exposure/historical tail accounting with explicit covariance/scenario assumptions."""

from __future__ import annotations

import math
import random
import statistics
from decimal import ROUND_CEILING, Decimal
from typing import Annotated, Literal

from pydantic import Field, TypeAdapter, model_validator

from .boundary import Currency, Identifier, Model, Money, Positive, Probability, Timestamp

PROJECT_ID = "QSP-04"


class Position(Model):
    kind: Literal["position"]
    instrument: Identifier
    currency: Currency
    quantity: Money
    price: Positive | None
    fx_base_per_local: Positive
    price_at: Timestamp | None
    fx_at: Timestamp
    sector: Identifier


class Cash(Model):
    kind: Literal["cash"]
    account: Identifier
    currency: Currency
    amount: Money
    fx_base_per_local: Positive
    fx_at: Timestamp


class Observation(Model):
    start_at: Timestamp
    end_at: Timestamp
    simple_return: Annotated[Money, Field(ge=-1, le=100)]


class History(Model):
    kind: Literal["returns"]
    base_currency: Currency
    return_basis: Literal["base_currency_total_return"]
    instrument: Identifier
    observations: Annotated[list[Observation], Field(min_length=2, max_length=10000)]


class Scenario(Model):
    kind: Literal["scenario"]
    scenario_id: Identifier
    assumption: Literal["hypothetical"]
    returns_by_instrument: Annotated[dict[Identifier, Money], Field(min_length=1, max_length=50)]


Payload = Position | Cash | History | Scenario
ADAPTER = TypeAdapter(Payload)


class Options(Model):
    base_currency: Currency
    confidence: Annotated[Probability, Field(gt=0, lt=1)] = Decimal("0.95")
    minimum_observations: Annotated[int, Field(ge=2, le=5000)] = 30
    periods_per_year: Annotated[int, Field(ge=1, le=8784)] = 252
    covariance_shrinkage: Probability = Decimal("0.25")
    max_mark_age_seconds: Annotated[int, Field(ge=0, le=86400 * 31)] = 86400
    mc_paths: Annotated[int, Field(ge=0, le=100000)] = 0
    horizon_periods: Annotated[int, Field(ge=1, le=252)] = 1
    seed: Annotated[int, Field(ge=0, le=2**31 - 1)] = 7

    @model_validator(mode="after")
    def sample_budget(self):
        if 0 < self.mc_paths < 100:
            raise ValueError("Monte Carlo requires zero or at least 100 paths")
        return self


def payload_schema():
    return ADAPTER.json_schema()


def tail(losses, confidence):
    """Nearest-rank VaR and fractional upper-tail ES, including negative loss values."""
    ordered = sorted(losses)
    n = len(ordered)
    if not n:
        raise ValueError("Nonempty loss sample required")
    quantile_index = int((Decimal(n) * confidence).to_integral_value(rounding=ROUND_CEILING)) - 1
    tail_mass = Decimal(n) * (1 - confidence)
    left = tail_mass
    total = Decimal(0)
    for loss in reversed(ordered):
        take = min(Decimal(1), left)
        total += loss * take
        left -= take
        if left <= 0:
            break
    return {
        "var": ordered[max(0, quantile_index)],
        "expected_shortfall": total / tail_mass,
        "observations": n,
        "confidence": confidence,
        "effective_tail_observations": tail_mass,
        "convention": "nearest-rank VaR; fractional upper-tail ES; losses positive",
    }


def covariance(values, shrinkage):
    names = sorted(values)
    matrix = {a: {} for a in names}
    for a in names:
        for b in names:
            value = statistics.covariance(values[a], values[b])
            matrix[a][b] = value if a == b else value * (1 - shrinkage)
    return matrix


def factor(matrix, names):
    """Semidefinite Cholesky without an undisclosed diagonal jitter."""
    n = len(names)
    result = [[0.0] * n for _ in range(n)]
    tolerance = 1e-12 * max(max(matrix[a][a] for a in names), 1e-30)
    for i in range(n):
        for j in range(i + 1):
            residual = matrix[names[i]][names[j]] - math.fsum(
                result[i][k] * result[j][k] for k in range(j)
            )
            if i == j:
                if residual < -tolerance:
                    raise ValueError("Covariance is not positive semidefinite")
                result[i][j] = math.sqrt(max(0.0, residual))
            elif result[j][j] > 0:
                result[i][j] = residual / result[j][j]
            elif abs(residual) > tolerance:
                raise ValueError("Singular covariance has inconsistent cross terms")
    return result


def analyze(records, raw_options, as_of, *, knowledge_mode="SYSTEM_KNOWN"):
    options = Options.model_validate(raw_options)
    positions = {}
    cash = {}
    history = {}
    scenarios = []
    source_by_asset = {}
    unpriced = []
    if len(records) > 200:
        raise ValueError("Risk snapshot record budget exceeded")
    for source in records:
        item = ADAPTER.validate_python(source.payload)
        if isinstance(item, (Position, Cash)):
            if item.currency == options.base_currency and item.fx_base_per_local != 1:
                raise ValueError("Base-currency FX must equal one")
            if (
                item.fx_at > min(as_of, source.published_at)
                or (as_of - item.fx_at).total_seconds() > options.max_mark_age_seconds
            ):
                raise ValueError("Future or stale FX")
        if isinstance(item, Position):
            if item.instrument in positions:
                raise ValueError("Duplicate position")
            if item.price is None or item.price_at is None:
                unpriced.append(item.instrument)
            elif (
                item.price_at > min(as_of, source.published_at)
                or (as_of - item.price_at).total_seconds() > options.max_mark_age_seconds
            ):
                raise ValueError("Future or stale position mark")
            positions[item.instrument] = item
            source_by_asset[item.instrument] = source.source_id
        elif isinstance(item, Cash):
            if item.account in cash:
                raise ValueError("Duplicate cash account")
            cash[item.account] = item
        elif isinstance(item, History):
            if item.base_currency != options.base_currency:
                raise ValueError("Return panel must match base currency")
            if item.instrument in history:
                raise ValueError("Duplicate return history")
            values = {}
            previous = None
            for obs in item.observations:
                if (
                    obs.start_at >= obs.end_at
                    or obs.end_at > min(as_of, source.published_at)
                    or previous is not None
                    and (obs.end_at <= previous or obs.start_at < previous)
                ):
                    raise ValueError("Unique ordered eligible return intervals required")
                if (obs.start_at, obs.end_at) in values:
                    raise ValueError("Duplicate return interval")
                values[(obs.start_at, obs.end_at)] = obs.simple_return
                previous = obs.end_at
            history[item.instrument] = values
        else:
            scenarios.append((item, source.source_id))
    if not positions or len(positions) > 50:
        raise ValueError("One to fifty positions required")
    if set(history) - set(positions):
        raise ValueError("Return history has unknown instrument")
    if len({s.scenario_id for s, _ in scenarios}) != len(scenarios):
        raise ValueError("Duplicate scenario")
    exposures = {
        a: (
            None
            if p.price is None or p.price_at is None
            else p.quantity * p.price * p.fx_base_per_local
        )
        for a, p in positions.items()
    }
    cash_total = sum((c.amount * c.fx_base_per_local for c in cash.values()), Decimal(0))
    if unpriced:
        return {
            "state": "UNAVAILABLE",
            "reason": "unpriced_positions",
            "unpriced_instruments": sorted(unpriced),
            "known_exposures": exposures,
            "known_cash": cash_total,
            "nav": None,
            "historical_tail": None,
        }, ["Missing marks are not zero exposure; downstream admission must fail closed."]
    nav = cash_total + sum(exposures.values(), Decimal(0))
    if nav <= 0:
        raise ValueError("Positive reconciled NAV required")
    gross = sum((abs(v) for v in exposures.values()), Decimal(0))
    sectors = {}
    for asset, value in exposures.items():
        sectors.setdefault(positions[asset].sector, Decimal(0))
        sectors[positions[asset].sector] += value
    result = {
        "state": "EXPOSURES_ONLY",
        "base_currency": options.base_currency,
        "nav": nav,
        "cash": cash_total,
        "exposures": exposures,
        "gross_exposure": gross,
        "gross_leverage": gross / nav,
        "sector_exposures": sectors,
        "source_by_instrument": source_by_asset,
        "historical_tail": None,
        "covariance": None,
        "risk_contributions": None,
        "parametric_monte_carlo": None,
        "scenarios": [],
    }
    for scenario, source_id in scenarios:
        if set(scenario.returns_by_instrument) != set(positions):
            raise ValueError("Every position needs an explicit scenario return, including zero")
        pnl_by_asset = {a: exposures[a] * scenario.returns_by_instrument[a] for a in positions}
        pnl = sum(pnl_by_asset.values(), Decimal(0))
        result["scenarios"].append(
            {
                "scenario_id": scenario.scenario_id,
                "assumption": "hypothetical",
                "pnl_by_instrument": pnl_by_asset,
                "pnl": pnl,
                "stressed_nav": nav + pnl,
                "source_id": source_id,
            }
        )
    if set(history) != set(positions):
        result["reason"] = "missing_return_history"
        return result, [
            "All holdings remain visible; incomplete histories block statistical-risk qualification."
        ]
    common = sorted(set.intersection(*(set(h) for h in history.values())))
    result["common_return_intervals"] = common
    if len(common) < options.minimum_observations:
        result["reason"] = "insufficient_common_history"
        return result, ["Insufficient aligned observations; unavailable risk is not zero risk."]
    exact_losses = [
        -sum((exposures[a] * history[a][date] for a in positions), Decimal(0)) for date in common
    ]
    result["historical_tail"] = tail(exact_losses, options.confidence)
    values = {a: [float(history[a][date]) for date in common] for a in positions}
    cov = covariance(values, float(options.covariance_shrinkage))
    names = sorted(positions)
    weights = {a: float(exposures[a] / nav) for a in names}
    variance = math.fsum(weights[a] * cov[a][b] * weights[b] for a in names for b in names)
    sigma = math.sqrt(max(0.0, variance))
    contributions = {
        a: (
            None
            if sigma == 0
            else weights[a] * math.fsum(cov[a][b] * weights[b] for b in names) / sigma
        )
        for a in names
    }
    result.update(
        state="MEASURED_RESEARCH",
        covariance=cov,
        risk_contributions=contributions,
        portfolio_volatility_per_period=sigma,
        annualized_volatility=sigma * math.sqrt(options.periods_per_year),
        scientific_absolute_tolerance="0.000000000001",
        covariance_estimator="sample covariance with explicit fixed diagonal shrinkage",
    )
    if options.mc_paths:
        if options.mc_paths * len(names) > 2_500_000:
            raise ValueError("Monte Carlo work budget exceeded")
        lower = factor(cov, names)
        rng = random.Random(options.seed)
        losses = []
        horizon = options.horizon_periods
        means = [statistics.mean(values[a]) * horizon for a in names]
        for _ in range(options.mc_paths):
            z = [rng.gauss(0, 1) for _ in names]
            returns = [
                means[i] + math.sqrt(horizon) * math.fsum(lower[i][j] * z[j] for j in range(i + 1))
                for i in range(len(names))
            ]
            loss = -math.fsum(float(exposures[a]) * returns[i] for i, a in enumerate(names))
            if not math.isfinite(loss):
                raise ValueError("Nonfinite simulated risk")
            losses.append(Decimal(str(loss)))
        result["parametric_monte_carlo"] = {
            **tail(losses, options.confidence),
            "paths": options.mc_paths,
            "seed": options.seed,
            "horizon_periods": horizon,
            "model": "Gaussian linear P&L; constant snapshot exposures; no price-floor clipping",
        }
    return result, [
        "Historical risk uses current static exposures; it is not a pathwise backtest or a guarantee.",
        "Fixed shrinkage is an explicit supplied parameter, not a fitted Ledoit-Wolf estimator.",
        "Source rights, marks and portfolio reconciliation are trusted supplied assertions; no risk estimate grants execution permission.",
    ]
