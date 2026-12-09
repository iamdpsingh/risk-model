# Risk Model

Build a standalone portfolio risk measurement and scenario-analysis product with independently verified calculations, explicit uncertainty and reusable versioned outputs.

**Independent standalone product** `QSP-04`. Repository: [risk-model](https://github.com/iamdpsingh/risk-model). Implementation status: **IN PROGRESS**. An independently runnable offline domain engine, strict library/CLI contracts, original financial reference tests and private research workspace are implemented. Full standalone acceptance remains open.

## Scope and independent use

Start with transparent exposure and historical risk metrics plus independent small-case accounting. Add declared covariance/factor models, scenario/Monte Carlo methods and model validation with coverage/calibration tests. Risk estimates are not guarantees or execution permission; an independently configured deterministic policy/limit controller remains the admission authority.

The product owns its source, data/model/run manifests, configuration, tests, releases and private state. It must be usable without ArthaVenture or another platform checkout. Other applications may consume explicitly versioned outputs or opt-in interfaces. Reuse targets do not own the product name or define its scope.

## Inputs and outputs

Inputs: Timestamped reconciled cash/positions/valuations, currency/FX conventions, source/entitlement snapshots, historical factor/return panels, liquidity/concentration mappings and explicit scenario/horizon/confidence/calibration assumptions.

Outputs: Exposure/concentration summaries, volatility/covariance and portfolio risk contributions, VaR/expected shortfall under named conventions, stress/liquidity diagnostics, uncertainty/backtest reports, model version/data lineage and machine-readable admissibility warnings.

## Engineering and implementation plan

Read [project plan](docs/PROJECT_PLAN.md), [proposed contracts](docs/CONTRACTS.md), [roadmap](docs/ROADMAP.md), [agent instructions](AGENTS.md), [contribution protocol](CONTRIBUTING.md) and [security boundaries](SECURITY.md). Shared details and component mappings live in [financial-platform-context](https://github.com/iamdpsingh/financial-platform-context).

The Python library, CLI, JSON schemas and locked environment are adopted for local offline research. Live provider, empirical production/model qualification and deployment remain open. The full advanced scope remains required; a thin demo or wrapper does not close standalone acceptance.

## Documentation checks

```sh
python3 tools/validate_docs.py
git diff --check
```

## Next implementation task

Factor/look-through and liquidity models; VaR exceedance/calibration backtests; nonlinear full revaluation; approved real portfolio/provider integration and deployment qualification.

## Owner and license

Maintained by **Dhruv Pratap Singh**. [GitHub](https://github.com/iamdpsingh) · [LinkedIn](https://in.linkedin.com/in/dhruvpratapsingh30) · [Portfolio](https://iamdpsingh.vercel.app/). [MIT License](LICENSE) covers original code/documentation; third-party data/models/libraries retain their own terms.

## Run independently

```sh
uv sync --locked --python 3.12
uv run --locked risk-model run --file examples/request.json --policy examples/policy.json --principal researcher --format markdown
```

Exact-decimal signed exposure, cash/NAV, explicit FX and scenario P&L; interval-aligned historical VaR/fractional-tail ES; declared sample covariance and fixed diagonal shrinkage; Euler contributions and seeded Gaussian linear Monte Carlo. Scientific model estimates declare limitations; passing mechanics is not evidence of investment returns. Examples are original synthetic software fixtures. See [runtime contracts](docs/RUNTIME.md).

## Durable private runs

Formal platform component **95**; alias QSP-04. [Workspace guide](docs/WORKSPACE.md) covers private run history, actor-bound idempotency, integrity verification, retention/purge and signed backup/restore. [Current acceptance and remaining work](docs/FINTECH_ACCEPTANCE.md) distinguishes passing local checks from full-product qualification.

## Out-of-sample validation

[Backtest VaR coverage](docs/VAR_COVERAGE.md) using frozen forecasts and realized base-currency losses.
