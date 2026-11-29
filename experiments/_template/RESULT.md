---
verdict: <adopt X | keep baseline | inconclusive | abandoned>
decided: YYYY-MM-DD
runs: <run ids the verdict rests on>
---

# E000 result

## Verdict

One paragraph, measured against the decision rule in PLAN.md, not a new one.

## Evidence

Paste `bin/kumo-exp compare E000` output (validation metrics, same protocol fingerprint).
Name the selected trial and refit for each run (`selection` in run.json; best_trainer.json).

## Final evaluation

Test metrics of the chosen variant only (`bin/kumo-exp compare E000 --all`). `test_refit_*`
metrics are a different evaluation from `test_*`; a full refit is not a held-out estimate.

## Caveats and next experiment

What this does not show (one data set, one prediction time, smoke budget, CPU only, ...),
and the next question, if any.
