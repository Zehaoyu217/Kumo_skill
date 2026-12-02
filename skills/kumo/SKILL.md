---
name: kumo
description: "Model tabular, relational or time-series data with NVIDIA Kumo's open models (structured-data-models / sdm: Kumo Tabular, Kumo Forecast, Kumo Relational, Chronos-2; kumo-relational-client for a NIM server and PQL). Use when asked to forecast, classify, rank or score with Kumo or sdm, to run a scenario through a Kumo model, or to build PQL queries. It picks the model that fits the task, builds leak-free inputs, compares every score with a baseline on the same rows, and states what the model cannot explain. Not for fine-tuning with the kumo-engine package (use kumo-data-science)."
---

# Kumo models

## Answering a question about these models

**Answer from the lines in this skill: a question needs no code, no package source and no probe script.** Every line was measured on structured-data-models 0.3.0, kumo-relational-client and kumo-relational-engine 1.0.2 and torch 2.15, and cites the claim it rests on, so a check script only repeats an experiment already recorded. [claim: guards-tested, cap-cards-current]

A plain citation means verified: the claim's experiment passed a rule written before it ran, and the result survived multiplicity control (Benjamini-Hochberg at q = 0.05 over all 81 statistical checks). `=refuted` and `=mixed` lines state a failed or split result; `=untested` lines quote a measurement that did not settle its claim. [claim: guards-tested]

1. Search once per question: `grep -rn -i "<word>" SKILL.md reference/ | cut -c1-300`. [claim: guards-tested]
2. Quote the lines it returns with their numbers. The measured findings are in `reference/explore.md` (by data type), `reference/tune.md` (settings) and `reference/backtest.md` (baselines, leaks, class balance); every limit, default and output name was read from the installed wheels into `reference/limits.md`. [claim: cap-cards-current, skill-examples-run]
3. Open the package source only for a question no line answers, and say that the answer was read, not measured. [claim: guards-tested]

## Before the first build (not needed to answer a question)

- Run `python tools/capabilities.py --check` once: it says whether the installed wheels still match the ones tested here (`structured-data-models` 0.3.x, `kumo-relational-client` and `kumo-relational-engine` 1.0.x) and prints the devices it finds. [claim: cap-cards-current]
- The pinned packages install and load real weights on macOS arm64 with Python 3.13; a NIM URL is needed only for PQL. [claim: ops-macos-install]
- On an Apple-silicon Mac pass `device="mps"` to Kumo Tabular: the RMSE matched CPU within 1 percent (single-row medians differed by up to 0.004) and it ran about 10 times faster. [claim: ops-mps]
- Kumo Forecast runs on CPU only: on MPS it raises `TypeError` even with float32 inputs, because `sdm` casts to float64 inside its forward; Chronos-2 runs on MPS and matches CPU. [claim: fc-mps]
- MPS has no float64: cast float64 columns to float32 before `TableTensor.from_pandas(device="mps")` (`tools/tabular.py: tables(..., device="mps")` does it), or a float-valued categorical column raises `TypeError`; moving a CPU table with `.to("mps")` fails the same way. [claim: ops-mps-float64]
- Kumo Relational in process needs `pyg-lib`, which `sdm` does not install (`reference/ops.md` has the build), and on MPS Python must start with `PYTORCH_ENABLE_MPS_FALLBACK=1`, or its forward raises `NotImplementedError`. [claim: ops-pyg-lib, rel-mps-fallback]
- Without a NIM server, PQL and Kumo Relational through the client cannot run; the client calls `/v1/health/ready` before it checks anything, so a bad query is not reported until a server answers. [claim: api-pql-health-first]

## Route

| Task | Model | Read |
| --- | --- | --- |
| Rows with features, predict a number or a class (including a forecast with drivers on the row) | Kumo Tabular | `reference/tabular.md`; code: `examples/panel_forecast.py` (a panel), `examples/classification.py`, `examples/regression.py` [claim: tab-quantile-coverage, api-class-order, skill-examples-run]
| A scenario: drivers given for future periods | Kumo Tabular with the scenario values on the query rows, or Chronos-2 for one series with a future covariate path | `reference/route.md` [claim: route-forecast-nofuture, route-chronos-future]
| One series, no scenario | Chronos-2 first: on a 700-week seasonal series it beat Kumo Forecast, a seasonal-naive forecast and ETS on the 8-origin mean of every seed; report the seasonal-naive and ETS baselines next to it | `reference/forecast.md`; code: `examples/timeseries.py` [claim: fc-chronos-beats-kumo, fc-chronos-beats-naive, fc-chronos-beats-ets]
| One series with a past covariate that has no future path | `tools/forecast.py: chronos2_lead()`: it finds the lag at which the covariate leads the series, uses it only when it also wins on the last 3 origins of the history, and mixes the covariate's own uncertainty into the bands (mean MASE 0.63 against 0.69 for Chronos-2 alone on fresh seeds) | `reference/forecast.md` [claim: fc-chronos-lead-covariate, fc-lead-xcorr, fc-lead-null-gated, fc-lead-bands]
| Several linked tables (entities and their events) | Kumo Tabular on as-of features built from the linked tables first; Kumo Relational in process (it scored lower here) or PQL through a NIM only as a comparison | `reference/relational.md`; code: `examples/classification.py` [claim: rel-inprocess=refuted, tab-vendor-vs-gbm]
| Any score you will report | a baseline on the same rows | `reference/backtest.md` [claim: guards-tested]
| After every fit: what the model learned, how to refine it, how to monitor it | `tools/report.py: write(fit, "report.html", query=qry)`: one offline page (Understand, Refine, Monitor) from refits on held-out folds with baselines on the same folds, and a monitoring baseline beside it; `monitor(profile, batch, fit=fit)` checks each later batch | `reference/report.md` [claim: rep-renders, rep-oof-honest, mon-psi-null, mon-psi-detects]
| Why the model predicts what it does | sensitivity checks first, gradient attributions second | `reference/explain.md` [claim: tab-sensitivity-sign]
| Which context rows carried a prediction | `tools/tabular.py: context_influence()` (leave groups out, refit) and `context_attention()` (where the model looked; candidates, not a ranking) | `reference/explain.md` [claim: ctx-influence-finds-plants, ctx-attention-beats-random]
| One short series (monthly, quarterly) with drivers given for future periods | Kumo Tabular on lag columns with the change since the origin as target; Chronos-2 with the driver paths beside it | `reference/explore.md` [claim: ts-tab-beats-ets, ts-tab-change-beats-level]
| A new dataset: steps in order and what was learned, for a panel, a classification, a regression or one time series | the model the steps name | `reference/explore.md` and the matching script in `examples/` [claim: skill-examples-run, tab-context-more]
| Tuning: context length, features, size, estimators, alpha | data choices first, defaults kept unless validation says otherwise | `reference/tune.md` [claim: tune-validation-beats-default=mixed]
| Install, memory, time, closed network, licences | | `reference/ops.md` [claim: ops-macos-install]

## Checks for every run

1. Score a baseline on the same rows and report both; `tools/tabular.py: report()` refuses a score without one. [claim: guards-tested]
2. Never use a non-key column from a table with no time column unless you can say why it is fixed in time; the guard names each one. [claim: leak-static-table]
3. Read class probabilities by label (`probs["1"]`), never by position, and always pass a seeded `torch.Generator`. [claim: api-class-order, api-seeded-order-unsorted]
4. Remove duplicate rows, and never duplicate rows to rebalance classes: duplicated positives lowered AUROC and pushed probabilities down, and duplicates of any kind lowered AUROC. [claim: tab-duplicates-hurt, tab-duplicates-any]
5. Before you quote a scenario number, shock one driver whose direction you know and check the sign against a placebo band (`tabular.sign_check`, with `time=` for a driver that moves over time), and keep scenario values inside the context's range: past it the response fades (31 percent of the true effect 4 SD past the maximum), and `scenario()` refuses such rows. [claim: tab-sensitivity-sign, tab-range-cap=mixed, tab-sign-shift-null]
6. Say what the model cannot explain: no fitted coefficients, no sign constraints, intervals only where the model returns quantiles and only after their coverage held on held-out rows or origins. [claim: route-forecast-point, tab-quantile-coverage]
7. Write the report after every fit (`report.write(fit, ...)`) and quote its out-of-fold score next to the baselines; scoring a model on its own context rows read 12 percent better than fresh rows here. [claim: rep-oof-honest, rep-insample-optimistic=refuted]

## Tools

Put `tools/` on `sys.path`. The wrappers run the guards and raise `GuardError` on a failed one; pass `allow={"guard_name": "reason"}` to override, and every override is logged to `$KUMO_GUARD_LOG`. [claim: guards-tested]

```python
import sys; sys.path.insert(0, "<this skill>/tools")
import tabular as T, forecast as F, report as RP
fit = T.fit(ctx, feats, "y", task="regression", overrides={"line": "categorical"}, device="mps")
q = fit.predict(qry)                                      # regression: q001..q999 for the query rows
RP.write(fit, "report.html", query=qry)                   # the post-fit report + report.profile.json
xc, yc, xq = T.tables(ctx, qry, feats, "y", overrides={"line": "categorical"}, device="mps")
q = T.regress(xc, yc, xq, seed=0, device="mps")          # regression: q001..q999
p = T.classify(xc, yc, xq, seed=0, device="mps")["1"]    # classification: P(class "1"), by label
bands, info = F.chronos2_lead(y, backlog, horizon=13, device="mps")  # one series; info: lag, r, use
T.report({"auroc": a}, baseline={"auroc": b}, rows_sha=h, baseline_rows_sha=h)
```

Start code from the example your route names: each runs as it is on seeded synthetic data, and `examples/output/` shows what it prints. `manual.html` is this skill laid out for people (about 50,000 tokens); an agent never needs to open it. [claim: skill-examples-run]

The guards are `forecast_history`, `forecast_nan`, `forecast_future_covariates`, `retrieval_inactive`, `seeded`, `prob_by_label`, `undated_table_columns`, `feature_range`, `level_target`, `baseline_present`, `scenario_sign`, `explain_egress` and `pql_syntax`. [claim: guards-tested]

## Limits

`reference/limits.md` holds every limit read from the installed wheels (run modes, context sizes, fan-outs, prediction rows per call, request size, model metadata); `reference/capabilities.json` holds every signature. Regenerate both with `python tools/capabilities.py` after any upgrade. [claim: cap-cards-current, lim-pred-size]
