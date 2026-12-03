# Kumo Tabular

In-context prediction: no training. The context rows carry the target; the model reads them and predicts the query rows in one forward pass. [claim: api-cache]

## Build the rows

- `tools/tabular.py: tables()` encodes context and query in one `sdm.TableTensor.from_pandas` call and slices it. Encoding them separately gave identical predictions in sdm 0.3.0, even for a query with a subset of the categories or an unseen one. [claim: api-one-frame=refuted]
- For a forecast, put one row per entity and period with the target and its drivers on the same row; for an h-period-ahead forecast use only lags of h or more, so every query row has them. [claim: tab-panel-vs-linear]
- Predict a growth rate or a ratio, not a level: a level that trends out of the context range is extrapolation, and here growth beat level on every seed. [claim: tab-growth-not-level]
- Use all the context history you have when the process is stable: on the panel (fixed coefficients), all 84 quarters per line beat the last 25 on every seed. [claim: tab-context-more]
- After a break, test the window instead of assuming all of the history: with each line's GDP slope reversed (to -0.5 times itself) 36 quarters before the context ended, all 84 quarters still had the lowest mean RMSE (0.0293, against 0.0301 for the last 50 and 0.0327 for the last 25), but the last 25 beat all 84 in 6 of 10 seeds. Compare a recent window on validation blocks; the report's context-size curve with `time=` does that on its latest folds. [claim: tab-context-break=mixed]
- Add your strongest hand-built features: a near-oracle column closed about 93 percent of the gap to the oracle on average, so the model does use a decisive feature. [claim: tab-golden-feature=refuted]

## Call it

- `size` defaults to `"large"`. Small has 28.5M parameters, medium 62.5M, large 215.7M. [claim: lim-tabular-small-params]
- Large beat small on the panel over 30 more seeds (lower RMSE in 22 of 30) and medium (20 of 30), at 8 estimators, but by about 1 percent in a typical seed (median RMSE 0.0283 for large and for medium, 0.0288 for small); the mean gap (0.0316 against 0.0346 for small) comes mostly from a few volatile seeds. On 10 seeds alone the gain had been inconclusive. [claim: tab-size, tab-size-medium]
- More estimators did not reliably lower error on the panel: 8 against 1 split across seeds, and 1 had the lower mean RMSE. The wrappers default to `num_estimators=1`; raise it only if a backtest on your rows says so. [claim: tab-estimators=mixed]
- One estimator runs only the identity transform; the power, robust and rank transforms come with estimators 2 to 4. With 3 of 400 context values of a driver at 1e6, one estimator's RMSE was 2.08 against 0.72 with 4 (0.51 on clean rows): clip or log extreme values, or use 4 estimators. [claim: tab-estimators-outliers]
- Past the context's range the response fades: a linear driver kept 97 percent of its true effect 1 SD past the context maximum, 66 percent at 2 SD and 31 percent at 4 SD, against 99 to 102 percent inside the range. Predictions there are understated; `fit.predict` and `scenario()` refuse a query when more than 1 percent of its rows (so any row of a forecast or scenario under 100 rows) have a feature more than 1 SD past the context's range, and the guard's message names the columns that are outside by less. [claim: tab-range-cap=mixed, guards-tested]
- On a trending series, predict the change since the last known value rather than the level: on a 240-month series it was better on every seed (MASE 0.35 against 0.38), because the change keeps the query inside the context's range. On a real series that reverts to its level the change target lost to the level (1.19 against 0.98 MASE): the change carries the noise of the origin period, so let a backtest choose (`tools/series.py` runs both). [claim: ts-tab-change-beats-level, gs-tab-change-beats-level=mixed]
- Without a seed, single-row medians moved by up to 4 to 14 percent of the RMSE across 5 seeds (mean per-row SD under 2 percent of it): small, but the run cannot be repeated; the wrappers default to seed 0 and refuse `seed=None`. [claim: tab-seed-moves-rows=refuted, guards-tested]
- Time grows linearly with `num_estimators` (8 cost about 8 times 1) and large costs about 4 times small (`ops.md`). [claim: cost-linear-estimators, cost-one-core]
- `fit(x=, y=)` then `predict(x)` caches the context; repeated predicts agree exactly. [claim: api-cache]
- Classification: always pass `generator=torch.Generator(device=...).manual_seed(k)` and read columns by label: without a seed the column order flips between runs, and with one it is fixed but not sorted. [claim: api-class-order, api-seeded-order-unsorted]
- `sdm.evaluation.to_class_indices(probs, labels)` aligns probability columns with labels by name. [claim: api-to-class-indices]

## Quantiles

- Regression returns 999 quantiles; q050 to q950 covered close to 90 percent and q250 to q750 close to 50 percent of outcomes here (at 8 estimators; at the wrapper default of 1, 92.9 and 54.5 percent on 10 fresh seeds). Use them as intervals and as probabilities of beating a threshold. [claim: tab-quantile-coverage]

## Against baselines

- Pooled Kumo Tabular beat a pooled ridge with line and quarter intercepts (one slope for every line) on a macro panel with a kink, in 19 of 20 seeds (mean RMSE 0.0281 against 0.0351 on seeds 0 to 9, 0.0315 against 0.0434 on fresh seeds 10 to 19). [claim: tab-panel-vs-linear]
- The strongest baseline was a ridge per line given the true kink (the generator's form): on 10 fresh seeds it scored 0.0268 against 0.0278 for Kumo Tabular, ahead in 5 of 10, so neither won. Without the kink a ridge per line (0.0394) was no better than the pooled ridge (0.0396). Fit the linear baseline and one with every nonlinear term you know of, per entity when entities have their own slopes, and report all of them. [claim: tab-panel-perline-kink-wins=mixed, tab-panel-vs-perline]
- Pooled gradient boosting (line and quarter as categories) scored 0.0335, behind Kumo Tabular on every one of those seeds. On the first 4 test quarters, where the 4-quarter lag of y is known at the forecast origin (the later 12 use realised lags: teacher forcing), Kumo Tabular still beat the pooled ridge, 0.0271 against 0.0326 (9 of 10). [claim: tab-panel-vs-gbm, tab-panel-vs-linear-h4]
- At the wrapper default of 1 estimator the panel RMSE was 0.0275 (0.0278 with 8), ahead of the pooled ridge on all 10 fresh seeds. [claim: tab-panel-vs-linear]
- Against a pooled ridge given the kink, Kumo Tabular tied on seeds 0 to 9 and on fresh seeds 10 to 19 was better in 6 but missed badly in 3 (RMSE about 0.04 against 0.03); whether the two differ by more than 0.001 RMSE is not settled (multiplicity control). [claim: tab-kink-ridge-ties=untested]
- Pooling all lines into one context beat one context per line (mean RMSE 0.0281 against 0.0290 over 10 seeds). [claim: tab-pooling]
- On the vendor incident task, Kumo Tabular on as-of features scored within 0.02 AUROC of a gradient-boosting baseline on the same rows (mean 0.764 against 0.754 over 10 seeds; at the wrapper defaults, 1 estimator and the integer codes declared categorical, 0.766 against 0.754 on 10 fresh seeds). [claim: tab-vendor-vs-gbm]

## Class balance

- Do not oversample by duplicating positive rows: on the vendor task (base rate 0.081), duplicates to a 30 percent positive share cut AUROC from 0.763 to 0.661 and pushed the mean predicted probability from 0.084 down to 0.004, the opposite of the intended shift (10 seeds). [claim: tab-duplicates-hurt, tab-oversample-calibration=refuted]
- To raise the positive share, drop negative rows at random instead (no duplicates): the mean prediction rose to 0.256 and AUROC stayed at 0.764. Read those outputs as scores until recalibrated on held-out context rows; an isotonic fit on the last training anchor brought the Brier score from 0.105 to 0.065, level with the natural context. [claim: tab-undersample-shift]
- With the natural base rate the mean prediction (0.084) sat near the observed rate; rebalance only when you have a reason. [claim: tab-duplicates-hurt]
- The same held at the wrapper defaults on 10 fresh seeds: duplicated positives cut AUROC to 0.624 and the mean prediction to 0.006; dropped negatives kept AUROC at 0.766 and raised the mean prediction to 0.258. [claim: tab-duplicates-hurt, tab-undersample-shift, tab-oversample-calibration=refuted]
- Remove duplicate rows of any kind before fitting: appending a random 20 percent of the context rows again (either class) cut AUROC from 0.762 to 0.755 (9 of 10 seeds) and raised the Brier score; a random half of the rows scored as well as all of them (0.762), but that half twice scored 0.740 (10 of 10). [claim: tab-duplicates-any, tab-duplicates-brier, tab-duplicates-vs-unique]



## Upstream documentation, untested

Not verified here: stated by Nvidia, a paper or the brief, or measured without a clear verdict. Use only where it changes what you do. [claim: ops-macos-install]

- A category the context never had is not scored as new: it gets the code of a missing value (-1, below the first level in alphabetical order), so the model scores it as missing. The report's Effects panel shows the (missing) and (unseen) levels of each fit side by side. [doc: sdm processing/categorical align.py and to_numerical.py, read in grill round 5]
- A stronger break reverses it: with a slope flipped in the last 400 of 2,400 rows, a reviewer's probe gave RMSE 3.05 with all history against 0.51 with the last 400 rows. [doc: grill round 5 probe, not rerun here]
- Declare categorical columns explicitly in `infer_stypes(overrides=...)`, including integer codes such as quarter or line: `sdm.infer_stypes` reads integer columns as numerical. Declared against undeclared was not compared here. [doc: sdm.infer_stypes, checked in grill round 5]
