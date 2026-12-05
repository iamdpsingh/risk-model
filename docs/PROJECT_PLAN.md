# QSP-04 - Risk Model

Status: CONFIRMED project direction, 2026-12-05. Implementation: IN_PROGRESS; see RUNTIME.md and FINTECH_ACCEPTANCE.md for the adopted scope. Detailed algorithms, deployment and interfaces below are requirements/proposals to adopt through authorized implementation, not evidence that they exist.

## Purpose and full standalone behavior

Build a standalone portfolio risk measurement and scenario-analysis product with independently verified calculations, explicit uncertainty and reusable versioned outputs.

Start with transparent exposure and historical risk metrics plus independent small-case accounting. Add declared covariance/factor models, scenario/Monte Carlo methods and model validation with coverage/calibration tests. Risk estimates are not guarantees or execution permission; an independently configured deterministic policy/limit controller remains the admission authority.

## Inputs

Timestamped reconciled cash/positions/valuations, currency/FX conventions, source/entitlement snapshots, historical factor/return panels, liquidity/concentration mappings and explicit scenario/horizon/confidence/calibration assumptions.

## Outputs and ownership

Exposure/concentration summaries, volatility/covariance and portfolio risk contributions, VaR/expected shortfall under named conventions, stress/liquidity diagnostics, uncertainty/backtest reports, model version/data lineage and machine-readable admissibility warnings.

Own the project's state and release lifecycle here. Related original component responsibilities: 54, 53, 55, 56, 59, 63, 64, 52. These mappings are reuse opportunities and traceability, not verified runtime dependencies. Inspect actual source pins/exports/tests before choosing reuse/adapt/extend/refactor/replace. New independent capability must satisfy this project's scope; existing upstream limitations are tracked gaps. Maintain neutral identities and optional consumer adapters; do not duplicate or mutate another project's canonical ledger/model registry without an adopted ownership/migration decision.

## Failure and control behavior

Missing/stale marks, unsupported FX/units, invalid confidence/horizon, insufficient history, unstable/singular covariance, missing look-through coverage and regime/model drift must be visible and may block qualification. Unknown permissions, integrity failures and stale risk state fail closed for actions.

Money uses exact decimal strings across boundaries or explicitly contracted integer ticks/minor units internally. Scientific calculations declare independent reference tolerances and rounding/error behavior. Preserve aware UTC event/publication/capture/effective/revision times and explicit exchange/display zones. Apply authorization, data rights and cutoff filtering before retrieval, calculations, caches and model context. No unknown permission/integrity/stale-risk state grants action authority. Default to offline research/simulation; actual live activity requires separate operator authorization and qualification.

## Observable acceptance

1. Exact small portfolio exposure and P&L calculations agree with an independent accounting reference; correlated/canceling positions and multiple currencies use declared conventions.
2. Historical VaR/ES quantile/tail conventions, confidence and sample counts are explicit; empirical coverage/backtesting and sensitivity are reported without claiming certainty.
3. Independent analytical/toy scenario cases and seeded Monte Carlo checks validate conservation, signs, covariance behavior and reproducibility within declared tolerances.
4. Unauthorized/future data is excluded before aggregation; missing or stale risk state cannot become an automatic approval or silently zero exposure.

Also require independent installation/use, an appropriate usable research/report surface, versioned schemas and compatibility/migration fixtures, reproducible environment/data/code/model manifests, original offline fixtures and deterministic clocks, functional/failure/permission/temporal/recovery tests, predeclared empirical qualification where applicable, and measured workload-specific performance/cost limits. Security, privacy, rights, retention, observability, backup/restore and release/rollback procedures require real evidence before production readiness.

## First bounded task

Define a versioned position/price/FX snapshot contract and implement exact exposure plus historical VaR/ES reference cases with explicit missingness, permission and cutoff tests.

Read the relevant central source/card/contracts and inspect actual examples/tests. Write inputs, outputs, files, assumptions, failure semantics, independent acceptance cases, source SHA and exact check commands before implementing. Record evidence, preserve failed candidates/checks and leave one next actionable task. Do not invent test counts or reduce full scope to this first task.
