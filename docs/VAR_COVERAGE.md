# Backtest VaR coverage

Run `uv run --locked python -m risk_model.calibration --file examples/var-coverage.json` with the supplied synthetic study. It contains two exceptions, at periods three and four, and reports low information because fewer than five exceptions were expected under the stated confidence.

Build a study from a frozen sequence of decisions for one portfolio, confidence, currency, exposure definition and comparable horizon. Supply actual forecast availability, the period start and end, and the availability of realized losses. Rows must be ordered and nonoverlapping. Every forecast must already be available at the period start, and every loss must be observed by the study cutoff. The tool evaluates the entire supplied sequence and rejects invalid rows. It does not resample gaps or provide evidence that the timestamps or losses are authentic.

Use decimal strings in base currency. A realized loss strictly above VaR counts as an exception. Ties do not count. An economic gain is a negative loss. Include all eligible periods to avoid selection bias, and reconcile realized P&L independently against the same exposure and fee convention.

The equal-tail p-value is twice the smaller inclusive binomial tail, capped at one. The null probability is one minus the stated confidence. The exact binomial distribution is evaluated numerically in binary64. The test assumes independent exception indicators and a fixed confidence. The 5% rejection threshold is descriptive and the transition counts are a clustering diagnostic. Small samples have limited power, and non-rejection does not certify forecast quality. Expected shortfall backtesting, independence tests and independently collected frozen portfolio outcomes remain open.

Run `uv run --locked pytest tests/test_calibration.py` for a rational binomial reference, causal admission, loss orientation and CLI checks.
