---
id: E000
slug: x
title: <title>
status: planned        # planned | confirmed | running | done | abandoned
created: YYYY-MM-DD
---

# E000: <title>

Fill every section before the first real run. The graph and the task are confirmed with
the user (kumo-data-science gates); the protocol and the decision rule are fixed here,
not after seeing results.

## Question

One sentence: what decision does this experiment inform?

## Hypothesis and decision rule

- Hypothesis:
- Primary metric (validation, from `training_result.metrics`): `<key>`, direction max/min
- Decision: adopt <variant> if `<key>` beats the baseline by at least <delta> under the same
  protocol; otherwise keep the baseline. Test metrics are read once, for the chosen variant.

## Data and graph (confirmed)

- Input: `$KUMO_DATA/<folder>` (each run records a fingerprint of it)
- Tables, primary keys, time columns, links:

## Task (confirmed)

```text
PREDICT ...
FOR EACH ...
```

- Task type:  · Entity:  · Window:  · Prediction time (naive, read as UTC):

## Protocol (fixed for every run; passed to `Run(protocol=...)`)

- Query, snapshot source, split / training-table plan, population, prediction time,
  `plan.training_job.metrics` and `tune_metric`.

## Variants

| label | what changes vs baseline | how (ModelPlan field) |
|---|---|---|
| baseline | nothing | `pq.suggest_model_plan(snapshot, run_mode=RunMode.FAST)` |
| | one change per variant | |

## Budget

- `num_experiments` (trials), `max_epochs`, refits (`refit_trainval`, `refit_full`), device
  (mps / cpu on this Mac), expected wall time per run.
- Smoke test? If yes, say so here and label the run `smoke`; its metrics decide nothing.

## Runs

Recorded under `runs/` by `lib/kumo_exp.py`. Inspect with `bin/kumo-exp show E000` and
`bin/kumo-exp compare E000`. Write the verdict in `RESULT.md` (template: `../_template/RESULT.md`).
