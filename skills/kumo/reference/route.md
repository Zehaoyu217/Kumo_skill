# Route: which model for which task

Pick the model from the task, then read its file. Each model below has a hard limit that decides the route. [claim: guards-tested]

## What each model can and cannot do

| Model | Takes | Returns | Cannot |
| --- | --- | --- | --- |
| Kumo Tabular | context rows with a target, query rows with the same features | 999 quantiles `q001..q999` (regression) or one probability column per class label | read time order on its own; every lag or window must be a column [claim: tab-quantile-coverage, api-class-order]
| Kumo Forecast | one or more series with at least 512 history rows, past covariates | one point per step and target | take future covariates (dropped with a warning) or give intervals [claim: route-forecast-512, route-forecast-nofuture, route-forecast-point]
| Chronos-2 | one series, alone (it beat Kumo Forecast, ETS and seasonal naive on every seed here) or with covariates whose future path you pass | 21 quantiles per step, columns `<target>__q01..__q99` | use covariates whose future path you do not pass [claim: route-chronos-future, fc-chronos-beats-kumo]
| Kumo Relational (in process) | task rows linked to related tables sampled up to each row's time | class probabilities or quantiles | be assumed to beat a flat table: it scored below Kumo Tabular on hand-built as-of features here, at 1 and at 4 estimators on every seed [claim: rel-inprocess=refuted]

## Scenario forecasts

- A scenario (drivers given for future periods) needs a model that reads future values: put the scenario drivers on Kumo Tabular query rows, or pass the future path to Chronos-2. [claim: route-forecast-nofuture, route-chronos-future]
- Kumo Forecast returned exactly the same forecast for a base and a shocked future covariate path in every run; never use it for a scenario. [claim: route-forecast-nofuture]
- Chronos-2 moved with a shocked future covariate path in the true direction, by roughly the true size of the effect (0.85 to 1.41 times it here). [claim: route-chronos-future]
- Kumo Tabular moved the forecast with the true sign for every line when one driver was shocked, but slope sizes were off by up to 3 times (11 to 306 percent for a linear driver, 3 to 97 for a kinked one); quote directions with confidence and sizes with care. [claim: tab-sensitivity-sign]
- A driver with no effect also gets a sign: check it against `sign_check`'s placebo band, with `time=` for a driver that moves slowly over time. [claim: tab-sign-naive-null, tab-sign-shift-null]

## Short history

- Kumo Forecast refuses fewer than 512 history rows: that is 9.8 years weekly, 42.7 years monthly and 128 years quarterly. Quarterly and monthly business series go to Kumo Tabular or Chronos-2. [claim: route-forecast-512]
- The `forecast_history` guard raises before the call. [claim: guards-tested]
- On a 240-month series with two drivers given for future months, Kumo Tabular on lag columns scored MASE 0.35 against 1.08 for seasonal naive and 0.92 for ETS, better on every seed; `reference/explore.md` has the layout. [claim: ts-tab-beats-snaive, ts-tab-beats-ets]
- On a real quarterly series (Goldman Sachs' FICC + Equities net revenues, 15 market drivers given) no Kumo model beat the mean of the last 8 quarters beyond 2 standard errors: Chronos-2 with the driver paths 0.92, Kumo Tabular on the level 0.98, that mean 0.99, Kumo Tabular on the change 1.19. For one series use `tools/series.py: backtest()`, which scores all of them and applies the ship rule (`reference/series.md`). [claim: gs-chronos-cov-beats-mean=mixed, gs-level-beats-mean=mixed, series-tested]



## Upstream documentation, untested

Not verified here: stated by Nvidia, a paper or the brief, or measured without a clear verdict. Use only where it changes what you do. [claim: ops-macos-install]

- A PQL forecast hides every row dated after the anchor time, which also hides a scenario path; treat PQL forecasts as unconditional (read from client source in the exploration chat; K2-06 needs a NIM). [doc: brief, source read]
- TimesFM-3 ships in the same package (`sdm.models.TimesFM3`, needs `accept_license=True`); it was not evaluated here. [doc: package capability card]
