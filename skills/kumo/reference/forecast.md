# Kumo Forecast and Chronos-2

## Kumo Forecast

- `sdm.models.KumoForecast(cross_channel=True)` then `model(x_context=[R, D], y_context=[R, Y], x_query=torch.empty(H, 0), alpha=, k=)`; `out.numerical` has shape `(H, Y)`. [claim: route-forecast-point]
- It refuses fewer than 512 history rows with a `ValueError`. [claim: route-forecast-512]
- A missing history value becomes 0 in raw units: one missing value 3 weeks before the origin moved its 13-week forecast by 4 to 7 percent of the series level (more than 5 percent on 7 of 10 seeds), against 0.2 percent for Chronos-2. Fill gaps first; `kumo_forecast` refuses missing values in the last 512 rows. [claim: fc-nan-zero=refuted, guards-tested]
- Run it on CPU: on MPS its forward raises `TypeError` even with float32 inputs, because `sdm.nn.revin` casts to float64; `tools/forecast.py: kumo_forecast()` refuses `device="mps"` with that reason. [claim: fc-mps]
- Columns in `x_query` are dropped with a warning: a future covariate path changes nothing. [claim: route-forecast-nofuture]
- It returns one point per step and target; there are no quantiles to report as an interval. [claim: route-forecast-point]
- Past covariates changed the forecast only with `cross_channel=True`. [claim: fc-cross-channel]
- On a 700-week series with a trend, a 52-week season, a quarter-end spike and a leading covariate, Kumo Forecast lost to both a seasonal-naive forecast and ETS on MASE; always report both baselines next to it. [claim: fc-beats-naive=refuted, fc-beats-ets=refuted]
- The `retrieval_inactive` guard raises when `alpha < 1` is asked for on a history too short for retrieval (threshold below, read from source). [claim: guards-tested]

```python
import forecast as F
point = F.kumo_forecast(y_hist, horizon=13, x_hist=backlog_hist, alpha=1.0)   # guards run first
```

## Chronos-2

- For one series, start here: on the K1-13 series (700 weeks, trend, 52-week season, quarter-end spike), Chronos-2 without covariates had the lowest MASE on every one of 10 seeds, mean 0.80 against 0.95 for ETS, 1.17 for a seasonal-naive forecast and 1.68 for Kumo Forecast. [claim: fc-chronos-beats-kumo, fc-chronos-beats-naive, fc-chronos-beats-ets]
- Without covariates call `tools/forecast.py: chronos2(y_hist, horizon=H, device="mps")`; `F.median(bands)` is the column ending in `q50`. [claim: fc-chronos-beats-kumo, fc-mps]
- A past covariate with no future path still helps when it leads the series: `tools/forecast.py: chronos2_lead(y_hist, x_hist, horizon=H)` finds the lag L (1 to H) with the largest correlation of the differenced series on the history, shifts the covariate by L, and passes its observed values for steps 1 to L and a Chronos-2 forecast of it for the rest. On the K1-13 series (backlog leads y by 4 weeks) it found the 4-week lag at every origin of every seed and cut the mean MASE from 0.80 to 0.68, better on 9 of 10 seeds; the true future backlog would give 0.53. [claim: fc-chronos-lead-covariate, fc-lead-xcorr]
- Its gate (|r| above 3 / sqrt(n)) left an unrelated covariate out on 9 of 10 seeds; on the tenth it let it in at 7 of 8 origins and cost 0.017 MASE, so the mean stayed within 0.002 of Chronos-2 alone. Report the `lag`, `r` and `use` it returns. [claim: fc-lead-null-gated]
- The gate does not stop a covariate that only shares the series' calendar: an AR(1) with the same quarter-end spike passed at every origin, at lag 13, even with the calendar profile removed before correlating; it cost 0.039 MASE on average, a cost not shown to exceed noise (0.02) after multiplicity control. [claim: fc-lead-calendar-gated=untested]
- So `chronos2_lead` also scores the covariate on the last 3 origins of the history and uses it only when it beats y alone there (`validate=3`). On fresh seeds the true lead was then used at 69 percent of origins and cut MASE from 0.69 to 0.63 (0.61 without the check). [claim: fc-chronos-lead-covariate]
   The calendar-only covariate was used at 29 percent of origins and cost 0.013 MASE on average against Chronos-2 alone; that it stays within 0.02 is not settled (one seed cost 0.04). [claim: fc-lead-validated=untested]
- Bands: plugging the covariate's median forecast in as known left 58 percent of the actuals inside the 90% band after the lead; mixing y forecasts over 10 quantile paths of the covariate (`paths="mixture"`, the default) held 80 percent, and 84 against 72 on fresh seeds. Check coverage by step on your own backtest before quoting a band; `tools/report.py` draws it. [claim: fc-lead-bands]
   Chronos-2 alone held 86 percent in its 90% band over these origins (74 to 96 by seed): not shown to reach even 85 percent. [claim: fc-chronos2-bands=untested]

- It runs on MPS: `tools/forecast.py: chronos2(..., device="mps")` moves its inputs to the device, and the output matched CPU within 1e-4. [claim: fc-mps]
- `tools/forecast.py: chronos2()` refuses what would otherwise pass silently: a future path without its history (the model would ignore it), covariate columns that differ between history and future (frames are matched by name, so another column order is safe), a `horizon` that disagrees with the rows of `x_future`, and missing values in the path. How far the path leaves the history's range is recorded on the Fit as a note, not enforced. [claim: series-tested]
- `sdm.models.Chronos2()` then `model(x_context=[R, D], y_context=[R, 1], x_query=[H, D])`: the future covariates are the same columns as `x_context`. Output `(H, 21)`, columns `0__q01, 0__q05, ..., 0__q99`. [claim: route-chronos-future]
- A shocked future covariate path moved the median in the true direction, by about the true size of the effect. [claim: route-chronos-future]

```python
bands = F.chronos2(y_hist, x_hist=drivers_hist, x_future=scenario_path)   # columns must match
bands, info = F.chronos2_lead(y_hist, backlog_hist, horizon=13, device="mps")  # no future path: use its lead
point = F.median(bands)
```



## Upstream documentation, untested

Not verified here: stated by Nvidia, a paper or the brief, or measured without a clear verdict. Use only where it changes what you do. [claim: ops-macos-install]

- Kumo Forecast's native horizon is 72 steps (longer horizons are autoregressive), its direct forecast reads only the last 512 history rows, and missing values are zero-filled in raw units (read from source: forecast/model.py, forecast/recipe.py). [doc: brief, source read]
- Retrieval (`alpha < 1`) is active only when history is at least 512 plus the larger of 72 and the horizon; below that it is silently off. [doc: brief, source read]
- No independent evaluation of Kumo Forecast against Chronos or TimesFM was found. [doc: brief, literature search]
