# The post-fit report and monitoring

`tools/report.py` reads a fitted model and writes one offline HTML page with three tabs, Understand, Refine and Monitor, plus a monitoring baseline beside it (`<page>.profile.json`). Every wrapper call leaves its fitted model in `fitted.LAST`, so `write(None, ...)` reports on the last call. It rendered for regression, classification, Chronos-2, `chronos2_lead` and Kumo Forecast fits with no console errors. [claim: rep-renders]

```python
import tabular as T, report as RP
fit = T.fit(ctx, feats, "y", task="regression", device="mps")   # or T.regress / T.classify / forecast.*
RP.write(fit, "out/report.html", query=qry)          # truth read from qry["y"] when present
RP.write(fit, "out/report.html", batches={"dec": new_rows})      # adds a Batches panel
d = RP.monitor("out/report.profile.json", new_rows, fit=fit)     # status, alerts, per-feature checks
fit.save("model.fit")                                 # data, settings and the rebuilding call, no weights
```

## What it computes

- Scores come from refits on cross-validation folds of the context, with the training targets' distribution or the class shares, a ridge or logistic model and gradient boosting fitted on the same folds; the paired difference has a bootstrap interval. Its out-of-fold MAE was within 4 percent of the MAE on fresh rows on average (worst 15 percent, 5 folds). [claim: rep-oof-honest]
- Never score an in-context model on its own context rows: that read 12 percent better than fresh rows here (0.81 to 1.01 times the fresh-row MAE), less optimistic than the 20 percent the claim expected, but optimistic. [claim: rep-insample-optimistic=refuted]
- `fit()` then `predict()` returned the forward pass's output to within 7e-6, so the fitted model the report reads is the model the wrappers score with. [claim: api-fit-predict]
- For rows in time order pass `time=` (a column of the context, or an array aligned with its rows): the folds are then time-ordered, each trains on all earlier rows, and the effects, importance and stability panels read the latest fold, which has the most history. `time=False` says the row order means nothing. With neither, the report uses shuffled folds and, when a numeric column has a lag-1 autocorrelation of 0.5 or more in row order (the `row_order` guard), says so in its headline and first next step. `groups="col"` keeps a group out of both sides. [claim: series-tested, rep-real-order-guard-fires]
- On a real quarterly table (Goldman Sachs' FICC + Equities net revenues on 15 market drivers, Kumo Tabular on the level, 16 origins) the report with shuffled folds claimed a win over its best baseline at every origin and read half the error of time-ordered folds (0.50 times it, 0.35 to 0.65 by origin); time-ordered folds cut from the later half of the rows claimed a win at 1 of 16. [claim: rep-real-shuffled-claims-win, rep-real-random-below-time, rep-real-recent-claims-win]
- Neither read the error that followed. Against the MAE of the same fit on the next 12 quarters the time-ordered folds read 1.98 times it on average (0.46 to 3.81 by origin) and the shuffled folds 0.99 times (0.27 to 2.15): shuffled folds were not optimistic on average, and at a single origin either could be off by a factor of 2. [claim: rep-real-time-folds-not-optimistic, rep-real-random-folds-optimistic=mixed]
- Cutting the time-ordered folds from the later half of the rows, so that each trains on at least half the history, read no closer (1.96 times): `time=` keeps its folds over the whole history. [claim: rep-real-recent-beats-expanding=mixed]
- With time-ordered folds the strongest driver was never a slow column (lag-1 autocorrelation of 0.9 or more) and most often the quarter of the year; with shuffled folds it was a slow column at 10 of 16 origins (the federal funds rate at 9), which marks the period more than it drives the target; that share is not settled. [claim: rep-real-recent-top-slow, rep-real-shuffled-top-slow=untested]
- On a synthetic quarterly series (one real driver, one slow column with no effect, persistent noise; 10 seeds) shuffled folds read 1.06 times the error on the next 12 quarters and time-ordered folds 1.29 times; both ranked the real driver first on every seed and the slow column never came first. [claim: rep-random-folds-optimistic=mixed, rep-random-folds-false-driver=refuted, rep-time-folds-true-driver]
- So for a forecast of one series quote neither as the expected error: `tools/series.py: backtest()` scores recent rolling origins by horizon against simple forecasts and says which to ship. [claim: series-tested, ship-blend-floor]
- With both `time=` and `groups=`, a regression's accuracy panel adds a ridge per group (each entity's own training rows; the pooled ridge for entities with too few), the baseline a panel with per-entity slopes needs: on the macro panel a ridge per line given the true kink was level with Kumo Tabular. [claim: rep-renders, tab-panel-perline-kink-wins=mixed]

## The tabs

- Understand: accuracy against the baselines, drivers (rise in the score when a column is shuffled in held-out rows), effects (partial dependence and one line per row, including values past the context's range and unseen categories), interval coverage or calibration, weak segments, residuals, and the query rows against the context. [claim: rep-renders]
- Effects also draw, for the top numeric features (3 at `budget="normal"`, 6 at `"full"`), the same sweep after that column's link to the target was cut in a refit (shuffled; shifted in time when `time=` is given), and flag a curve that swings no more than twice that one as within noise; `"full"` adds each feature's local slope from `tabular.gradients` (one-estimator regression fits). [claim: rep-renders, tab-sign-naive-null]
- Refine: what the model sees (read from the fitted recipe in the cache: dropped constant columns, category codes, count columns, the transform and sign flips per estimator), the context-size curve, seed and estimator spread as noise floors, the settings with this skill's evidence, and next steps derived from the numbers on the page. [claim: rep-renders, tab-estimators-outliers]
- With `time=` the context-size curve keeps the most recent rows and runs on the latest time-ordered folds, where a recent break shows; a next step flags a recent window that beats the full context. With a planted break it preferred a recent window in 4 of 10 runs, and never without one: a warning when it appears, no proof of stability when it does not. [claim: rep-curve-break=mixed]
- Monitor: the baseline profile, batches checked against it, the guards that ran, the weights (repo, revision, resolved commit, file hash) and provenance. [claim: rep-renders]
- For a forecast fit the Understand tab is a rolling-origin backtest against seasonal naive and ETS, the forecast with its history, and band coverage by step ahead. Its next steps name every simple forecast the model is not shown to beat (a MASE gap inside 2 standard errors) and point to `tools/series.py`. [claim: rep-renders, series-tested]

## Monitoring a later batch

- `monitor()` compares each feature with the reference by PSI on reference deciles (categories over 1 percent), with an alarm threshold simulated for the batch size. It also alarms on rows more than 1 SD past the reference range (values just past it are shown, not alarmed: the response there is nearly intact), unseen categories (a binomial test against a Good-Turing rate), a missing-rate change and columns that were constant at fit. [claim: mon-psi-null, mon-psi-detects]
- With `fit=`, `monitor()` also checks the predictions and the band width, replays 50 golden rows (any change means the weights, code or device changed) and, when labels come with the batch, scores it with a bootstrap interval against the out-of-fold score. [claim: mon-psi-null, mon-psi-detects]
- On batches drawn from the reference distribution it alerted on 1.25 percent of 100-row batches (0 to 2 by seed), none of 500 or 2,000 rows, and 1.1 percent of 300-row batches against a reference of only 400 rows; it flagged a 0.5 SD shift in one feature in every 500-row batch. [claim: mon-psi-null, mon-psi-detects]
- The common rule PSI > 0.1 alerted on 87 percent of clean 100-row batches: a fixed PSI threshold is noise for small batches. [claim: mon-psi-naive-noisy]



## Upstream documentation, untested

Not verified here: stated by Nvidia, a paper or the brief, or measured without a clear verdict. Use only where it changes what you do. [claim: ops-macos-install]

- `budget="quick"` (3 folds, no curve or seeds), `"normal"` (5 folds, the curve and 2 extra seeds) or `"full"`; the Provenance panel lists the seconds of each section. A 600-row context with the large model took seconds on Apple MPS. [doc: tools/report.py, timings in its Provenance panel]
