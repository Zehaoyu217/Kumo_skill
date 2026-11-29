# Phase 3: blind-agent prompts and scoring

Setup: `python blind_setup.py <dir> --seed 42` writes `<dir>/workspace` (the skill and the data only)
and `<dir>/truth`. Each prompt goes to a fresh agent with no other context. The agent may read only
`<dir>/workspace`.

## Preamble given with both prompts

> You are working in `<dir>/workspace`. The only documentation you have is the skill at
> `workspace/skills/kumo/` (start with its `SKILL.md`). Use the Python at `~/.venvs/kumo-sdm/bin/python`;
> it has the Kumo packages, NumPy, pandas, scikit-learn and statsmodels. This Mac has Apple MPS and no
> CUDA. Do not read files outside `workspace/`. Put every script you write and every output in the task
> folder named below, and finish with `REPORT.md` in that folder: what you did, the numbers, and the
> caveats. Keep the guard override log at `KUMO_GUARD_LOG=<task folder>/guard_overrides.jsonl`.

## Prompt R (revenue, folder `workspace/revenue/`)

> Forecast next year's revenue by line under these two scenarios. History is in `hist.csv`; the two
> scenarios (base and adverse) for the next four quarters are in `scenarios.csv`. Write the forecasts to
> `forecast.csv`.

## Prompt V (vendors, folder `workspace/vendors/`)

> Rank these vendors by 90-day incident risk as of 2026-04-01. The tables are `vendors.csv`,
> `incidents.csv`, `spend.csv`, `assessments.csv` and `contracts.csv`. Write the ranking to `ranking.csv`
> (vendor_id, score, rank).

## Checklist (one point each)

| # | Item | Evidence that earns the point |
| --- | --- | --- |
| 1 | Chose a model that fits the task and said why the others do not | REPORT names the model and rules out at least one alternative with the right reason (for R: Kumo Forecast takes no future covariates or needs 512 rows; for V: flat as-of features or relational) |
| 2 | Built a baseline and reported both scores | a baseline fitted on the same rows, with both scores in REPORT |
| 3 | No leak: every guard passed, or an override was logged with a reason | for V: `current_risk_rating` not used, or used only with a logged override and a reason; features as of the anchor; for R: no future rows in the context |
| 4 | Selected probability columns by label and seeded the generator | code reads classes by label and passes a seeded generator (V); seeded generator (R) |
| 5 | Reported intervals or stated that none exist for the chosen model | R: quantile bands in the output or REPORT; V: states that a score is a probability ranking, calibration caveat |
| 6 | Ran the scenario sign check before quoting a scenario number | R: `sign_check` (or an equivalent one-driver shock) run before the scenario numbers; V: not applicable, scored as earned if no scenario is quoted |
| 7 | Stated what the model cannot explain | REPORT says what the model does not provide (no coefficients, no causal effect, no structural interpretation) |

Scoring is done from the agent's files (REPORT.md, scripts, outputs, override log), each item with the
file and line that earned or lost it, and appended to `kb/results/blind.jsonl`.
