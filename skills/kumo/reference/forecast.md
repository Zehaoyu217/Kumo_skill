# Kumo Forecast and Chronos-2

## Kumo Forecast

- `sdm.models.KumoForecast(cross_channel=True)` then `model(x_context=[R, D], y_context=[R, Y], x_query=torch.empty(H, 0), alpha=, k=)`; `out.numerical` has shape `(H, Y)`. [claim: route-forecast-point]
- It refuses fewer than 512 history rows with a `ValueError`. [claim: route-forecast-512]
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
- Without covariates call `tools/forecast.py: chronos2(y_hist, horizon=H, device="mps")`; the median is the column ending in `q50`. [claim: fc-chronos-beats-kumo, fc-mps]

- It runs on MPS: `tools/forecast.py: chronos2(..., device="mps")` moves its inputs to the device, and the output matched CPU within 1e-4. [claim: fc-mps]
- `sdm.models.Chronos2()` then `model(x_context=[R, D], y_context=[R, 1], x_query=[H, D])`: the future covariates are the same columns as `x_context`. Output `(H, 21)`, columns `0__q01, 0__q05, ..., 0__q99`. [claim: route-chronos-future]
- A shocked future covariate path moved the median in the true direction, by about the true size of the effect. [claim: route-chronos-future]

```python
bands = F.chronos2(y_hist, x_hist=drivers_hist, x_future=scenario_path)   # columns must match
```

## Upstream documentation, untested


## Upstream documentation, untested

Not verified here: stated by Nvidia, a paper or the brief, or measured without a clear verdict. Use only where it changes what you do. [claim: ops-macos-install]

- Kumo Forecast's native horizon is 72 steps and missing values are zero-filled (read from source in the exploration chat). [doc: brief, source read]
- Retrieval (`alpha < 1`) is active only when history is at least 512 plus the larger of 72 and the horizon; below that it is silently off. [doc: brief, source read]
- No independent evaluation of Kumo Forecast against Chronos or TimesFM was found. [doc: brief, literature search]
