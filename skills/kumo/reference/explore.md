# Exploring a dataset with Kumo, by data type

Each section gives the steps in order, then what the experiments here found. The script named under each heading does every step on seeded synthetic data and prints what it finds; run it before your own data. [claim: skill-examples-run]

## Panel: entities by periods

Script: `examples/panel_forecast.py`; tuning on the same panel: `examples/tuning.py`. [claim: skill-examples-run]

### Steps

1. Count entities and periods and look at the target over time; if its level trends out of the context range, predict a growth rate or a ratio and map it back (`regress(..., y_reference=)` runs the `level_target` guard). [claim: tab-growth-not-level]
2. Put one row per entity and period with the target and its drivers on the same row, and use only lags of at least the horizon, so every query row has them. [claim: tab-panel-vs-linear]
3. Pool every entity into one context, with the entity as a declared categorical column; declare integer codes such as quarter as well. [claim: tab-pooling, tab-quantile-coverage]
4. Use all the history you have as context. [claim: tab-context-more]
5. Cut the test block by time and score, on the same rows, an entity mean, a pooled linear ridge, a ridge with every nonlinear term you know of, and the same ridges per entity. [claim: tab-panel-vs-linear, tab-panel-perline-kink-wins=mixed]
6. Read the median (`q500`) as the point forecast and `q050` to `q950` as a 90 percent band, and check the band's coverage on the test block. [claim: tab-quantile-coverage]
7. Before quoting a scenario, shock one driver whose direction you know (`sign_check(..., group="line", time="quarter")`: its placebo band shifts the driver in time); `scenario()` refuses to run without a passing check on the same context. [claim: tab-sensitivity-sign, tab-sign-shift-null]
8. Decide on several seeds or test blocks, never one. [claim: tab-estimators=mixed, tune-validation-beats-default=mixed]

### What the experiments found (a macro panel of 12 lines, 84 context quarters and 16 test quarters, 10 seeds per experiment)

- Pooled Kumo Tabular beat a pooled ridge with one slope for every line in 19 of 20 seeds (mean RMSE 0.0281 against 0.0351 on seeds 0 to 9). [claim: tab-panel-vs-linear]
- It did not beat a ridge per line given the true kink (0.0278 against 0.0268, ahead in 5 of 10 fresh seeds), and beat the same ridge without the kink (0.0394) and pooled gradient boosting (0.0335) on every seed. [claim: tab-panel-perline-kink-wins=mixed, tab-panel-vs-perline, tab-panel-vs-gbm]
- The win over the pooled ridge held on the first 4 test quarters, where the lag of y is known at the origin: 0.0271 against 0.0326. [claim: tab-panel-vs-linear-h4]
- The amount of history mattered most: RMSE 0.0368 with the last 10 quarters per line, 0.0351 with 25, 0.0307 with 50 and 0.0281 with all 84. [claim: tab-context-more]
- One pooled context beat one context per line (0.0281 against 0.0290). [claim: tab-pooling]
- A growth target beat a level target on every seed. [claim: tab-growth-not-level]
- The 90 percent band covered 92.6 percent of outcomes and the 50 percent band 52.1 percent. [claim: tab-quantile-coverage]
- An added near-oracle feature closed about 93 percent of the gap to the oracle: the model uses a strong hand-built feature, so build them. [claim: tab-golden-feature=refuted]
- A shocked driver moved the median with its true sign. [claim: tab-sensitivity-sign]

## Classification: an event per entity and anchor

Script: `examples/classification.py` (three linked tables, a planted leak, a rare event). [claim: skill-examples-run]

### Steps

1. List the tables and which have a time column: a column on a table with no time column is visible in full at every anchor and can leak the future. [claim: leak-static-table]
2. Build every feature as of each anchor from rows dated at or before it, and the label from rows strictly after it; keep only context rows whose label window closed before the test anchor. [claim: leak-static-table, tab-vendor-vs-gbm]
3. Run `check_features()`: it refuses an undated column unless `allow_columns` gives the reason it is fixed in time. [claim: leak-static-table, guards-tested]
4. Note the base rate and keep the natural class balance; never duplicate positive rows. [claim: tab-duplicates-hurt]
5. Score a gradient-boosting baseline on the same rows (scikit-learn `HistGradientBoostingClassifier`). [claim: tab-vendor-vs-gbm]
6. Pass a seed and read probabilities by label (`probs["1"]`); a positional or integer read is refused. [claim: api-class-order, api-seeded-order-unsorted]
7. Report AUROC, PR-AUC and top-decile lift with the base rate, and compare the mean prediction with the base rate. [claim: tab-vendor-vs-gbm, tab-duplicates-hurt]

### What the experiments found (vendor incidents within 3 months, base rate 0.081, 10 seeds)

- Kumo Tabular on as-of features: AUROC 0.764, PR-AUC 0.321, lift 3.71, against 0.754, 0.298 and 3.45 for the gradient-boosting baseline. [claim: tab-vendor-vs-gbm]
- A planted undated "current risk rating" raised backtest AUROC from 0.764 to 0.854; the guard flagged it before any model ran. [claim: leak-static-table]
- Duplicating positives to a 30 percent share cut AUROC from 0.763 to 0.661 and pushed the mean prediction from 0.084 down to 0.004. [claim: tab-duplicates-hurt, tab-oversample-calibration=refuted]
- Dropping negatives at random instead raised the mean prediction to 0.256 with AUROC unchanged (0.764); recalibrate on held-out context rows before reading those as probabilities. [claim: tab-undersample-shift]
- With the natural balance the mean prediction (0.084) sat near the observed rate. [claim: tab-duplicates-hurt]
- These held at the wrapper defaults (1 estimator, codes declared categorical) on 10 fresh seeds: 0.766 against 0.754 for gradient boosting; duplicated positives 0.624 AUROC. [claim: tab-vendor-vs-gbm, tab-duplicates-hurt]
- Duplicate rows of any kind hurt: a random 20 percent appended again cut AUROC by 0.007 in 9 of 10 seeds; the same half of the rows twice scored 0.740 against 0.762 once. Deduplicate the context. [claim: tab-duplicates-any, tab-duplicates-vs-unique]
- Flat Kumo Tabular on as-of features beat in-process Kumo Relational on the same linked tables at matched estimators on every seed (AUROC 0.773 against 0.730 with 1 estimator, against 0.746 with 4; 5 seeds), so start flat. [claim: rel-inprocess=refuted]
- Gradient attributions were tested on the regression panel only (K1-16), not on this task. [claim: xai-gradient-rank]

## Regression: a number per row

Script: `examples/regression.py` (a skewed amount with wider noise for one group). [claim: skill-examples-run]

### Steps

1. Declare the categorical columns, integer codes included. [claim: tab-quantile-coverage]
2. Check that the query targets sit inside the context range (`regress(..., y_reference=)`); a target outside it is extrapolation, so transform it first. [claim: tab-growth-not-level]
3. Score baselines on the same rows: the context mean, a linear model and gradient boosting; `report()` refuses a score without one. [claim: guards-tested]
4. Regression returns 999 quantiles per row: use the median as the point, `q050` to `q950` as a band, and the share of quantiles above a threshold as the probability of exceeding it. [claim: tab-quantile-coverage]
5. To see what one column does, shock it and compare medians; `tabular.gradients` gives local slopes with the recipe's sign flips undone, but confirm a direction with `sign_check`. [claim: tab-sensitivity-sign, xai-true-signs, xai-signs-corrected=mixed]

### What the experiments found

- The bands covered at close to their nominal rate (92.6 and 52.1 percent for the 90 and 50 percent bands, 10 seeds). [claim: tab-quantile-coverage]
- A level target outside the context range was predicted worse than a growth target on every seed. [claim: tab-growth-not-level]
- The model card states native missing-value handling and a pretraining scope of up to 60,000 rows and 100 columns; `reference/limits.md` has the rest. [claim: cap-cards-current]

## Time series: a table of periods with drivers

Script: `examples/series_scenario.py`; the steps, the ship rule and the results on a real series are in `reference/series.md`. [claim: skill-examples-run, series-tested]

### Steps

1. A series shorter than 512 rows (monthly, quarterly) goes to Kumo Tabular or Chronos-2; Kumo Forecast refuses it. [claim: route-forecast-512]
2. `tools/series.py: backtest(y, X, horizon=, season=)` runs Chronos-2 with the driver paths, Kumo Tabular on the level and Kumo Tabular on the change since the origin from the same rolling origins as five simple forecasts, and says which to ship. [claim: series-tested]
3. The change layout, one fit per step h with one row per period t: the target is y[t] - y[t-h]; the columns are the period of the year (categorical), each driver at t and at t - h, and the last change y[t-h] - y[t-h-1] (K1-43 also used last year's change over the same span). Build every column from values known at the origin: a lag shorter than the horizon is the future, so beyond one season take a seasonal lag from whole years at least h back. [claim: ts-tab-change-beats-level, series-tested]
4. Put the drivers' future values (a plan or a scenario) on the query rows; Kumo Forecast ignores future covariates. [claim: route-forecast-nofuture]
5. Let the backtest choose the target: the change won on a trending series and lost on a real one that reverts to its level (1.19 against 0.98 for the level, `reference/series.md`). Score over rolling origins with MASE next to the simple forecasts, Chronos-2 given the same driver paths and a ridge on the same columns. [claim: ts-tab-beats-snaive, ts-chronos-cov-beats-none, gs-tab-change-beats-level=mixed]

### What the experiments found on a synthetic series (240 months, a trend, a 12-month season, two drivers with given paths, 5 yearly origins, 12 steps, 10 seeds)

- Kumo Tabular on the change columns scored MASE 0.35, against 1.08 for seasonal naive and 0.92 for ETS, better on every seed. [claim: ts-tab-beats-snaive, ts-tab-beats-ets]
- The change target beat the level target on every seed (0.35 against 0.38). [claim: ts-tab-change-beats-level]
- Chronos-2 given the driver paths scored 0.38, against 0.89 on the series alone. [claim: ts-chronos-cov-beats-none]
- Drivers entering linearly: Kumo Tabular was ahead of Chronos-2 with the paths in 9 of 10 seeds (0.35 against 0.38), short of significance after the multiplicity gate (q = 0.055). [claim: ts-chronos-cov-beats-tab=untested]
- Drivers entering linearly: a ridge on the same columns, which had the generator's form, tied with Kumo Tabular (0.34 against 0.35, ahead in 6 of 10 seeds). [claim: ts-ridge-beats-tab-linear=mixed]
- One driver through a kink: Kumo Tabular beat Chronos-2 with the paths on every seed (0.38 against 0.45). [claim: ts-chronos-cov-beats-tab-kink=refuted]
- One driver through a kink: Kumo Tabular beat the ridge without the kink term in 8 of 10 seeds (0.38 against 0.42), not beyond 2 standard errors. [claim: ts-tab-beats-ridge-kink=mixed]

## Time series: one long series

Script: `examples/timeseries.py` (700 weeks, a 52-week season and a leading covariate). [claim: skill-examples-run]

### Steps

1. Count the history: Kumo Forecast refuses fewer than 512 rows; send a shorter series to Kumo Tabular with lag features or to Chronos-2. [claim: route-forecast-512]
2. Score Chronos-2 over several rolling origins with MASE, next to a 52-week seasonal-naive forecast and ETS on the same origins; add Kumo Forecast only as a comparison. [claim: fc-chronos-beats-kumo, fc-chronos-beats-naive, fc-chronos-beats-ets]
3. Before you drop a past covariate that has no future path, check whether it leads the series: `forecast.chronos2_lead()` finds the lag on the history, uses the covariate only when the correlation clears its gate, and returns the lag and r to report; score it on the same origins as a candidate. [claim: fc-chronos-lead-covariate, fc-lead-xcorr, fc-lead-null-gated]
4. Fix the default before you look: Chronos-2, with the lead when `chronos2_lead` uses it, which won across 10 seeds. On the validation origins, switch only to a candidate that beats it by more than 2 standard errors of the paired per-origin differences; the lowest mean on 4 origins is noise, and picking it lost the hidden horizon in a benchmark session. `examples/timeseries.py` applies this rule. [claim: fc-chronos-beats-ets, fc-chronos-lead-covariate, tune-validation-beats-default=mixed]
5. Run Kumo Forecast on CPU. [claim: fc-mps]
6. Past covariates change Kumo Forecast's output only with `cross_channel=True`; whether that helps is for the validation origins to say (in `examples/timeseries.py` it scored worse with it on). Kumo Forecast ignores future covariates, and the wrapper refuses them. [claim: fc-cross-channel, route-forecast-nofuture, skill-examples-run]
7. For an interval, or for a scenario path of a covariate, use Chronos-2: 21 quantiles per step and a future covariate path. [claim: route-forecast-point, route-chronos-future]
   Its 90% band held 86 percent of the actuals on this series on average (74 to 96 by seed), not shown to reach even 85 percent: check coverage on your validation origins before quoting it. [claim: fc-chronos2-bands=untested]
8. With several drivers given for future periods, use Kumo Tabular with the scenario values on the query rows. [claim: route-forecast-nofuture, tab-sensitivity-sign]

### What the experiments found (a 700-week series with trend, season, a quarter-end spike and a leading covariate, 10 seeds)

- Chronos-2 without covariates had the lowest MASE on every seed: mean 0.80, against ETS 0.95, seasonal naive 1.17 and Kumo Forecast 1.68. [claim: fc-chronos-beats-kumo, fc-chronos-beats-naive, fc-chronos-beats-ets]
- Backlog shifted by its 4-week lead (found by `forecast.lead` at every origin) cut Chronos-2's mean MASE from 0.80 to 0.68, better on 9 of 10 seeds; the true future backlog would give 0.53. An unrelated covariate passed the gate on 1 seed of 10 and cost 0.017 MASE there. [claim: fc-chronos-lead-covariate, fc-lead-xcorr, fc-lead-null-gated]
- In `examples/timeseries.py` (seed 0) ETS had the lowest mean on the four validation origins, 0.004 below Chronos-2 with the lead (paired SE 0.080), so the rule kept the default; on the test origins the default scored 0.55 against 0.65 for ETS. [claim: skill-examples-run, tune-validation-beats-default=mixed]
- Kumo Forecast lost to both baselines. [claim: fc-beats-naive=refuted, fc-beats-ets=refuted]
- Retrieval split by seed: alpha 0.7 gave a mean MASE of 1.67 and alpha 0.4 gave 1.74. [claim: fc-darr=mixed]
- Without `cross_channel`, the past covariate changed nothing (largest change 0, against 0.56 with it). [claim: fc-cross-channel]
- Chronos-2 moved its median by 1.09 times the true effect of a shocked future covariate path; Kumo Forecast did not move. [claim: route-chronos-future, route-forecast-nofuture]

## Upstream documentation, untested

Not verified here: stated by Nvidia, a paper or the brief, or measured without a clear verdict. Use only where it changes what you do. [claim: ops-macos-install]

- Neither 80 percent band held 80 percent: Kumo Tabular's q100 to q900 held 73 percent of the actuals and Chronos-2's q10 to q90 67 to 68 percent; check coverage on the backtest before quoting a band. [doc: K1-43 and K1-44 records, no claim]
