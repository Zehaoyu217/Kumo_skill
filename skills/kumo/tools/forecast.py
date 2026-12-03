"""Kumo Forecast and Chronos-2 wrappers that run the guards.

    import forecast as F
    point = F.kumo_forecast(y_hist, horizon=13, x_hist=backlog_hist, alpha=0.7)   # (horizon, targets)
    bands = F.chronos2(y_hist, x_hist=drivers_hist, x_future=scenario_path)       # 21 quantiles per step
    bands, info = F.chronos2_lead(y_hist, backlog_hist, horizon=13)               # a covariate that leads y
    point = F.median(bands)

Kumo Forecast: at least 512 history rows, point forecasts only, future covariates ignored.
Chronos-2: takes a future covariate path (same columns as x_hist) and returns quantiles.
Every call leaves a fitted.Fit in fitted.LAST (with a refit path for backtests) for tools/report.py.
"""
from __future__ import annotations

import re
import time

import numpy as np
import pandas as pd

import fitted as FT
import guards as G


def _last(_output) -> FT.Fit:
    """refit() returns the Fit the wrapper call just left in fitted.LAST."""
    return FT.LAST


def _hist_frame(y_hist, x_hist=None) -> pd.DataFrame:
    """History as one frame: column "y" plus one column per covariate (index kept from y_hist)."""
    idx = y_hist.index if isinstance(y_hist, (pd.Series, pd.DataFrame)) else None
    y = np.asarray(y_hist, dtype=float)
    df = pd.DataFrame({"y": y.reshape(len(y), -1)[:, 0]}, index=idx)
    if x_hist is not None:
        names = list(x_hist.columns) if isinstance(x_hist, pd.DataFrame) else (
            [x_hist.name] if isinstance(x_hist, pd.Series) and x_hist.name is not None else None)
        x = np.asarray(x_hist, dtype=float).reshape(len(y), -1)
        names = [str(c) for c in names] if names else [f"x{i}" for i in range(x.shape[1])]
        for i, c in enumerate(names):
            df[c if c != "y" else "x_y"] = x[:, i]
    return df


def _t(a, n_cols=None):
    import torch
    if a is None:
        return torch.empty(n_cols or 0, 0, dtype=torch.float32)
    arr = np.asarray(a, dtype=np.float32)
    if arr.ndim == 1:
        arr = arr[:, None]
    return torch.tensor(arr)


def kumo_forecast(y_hist, horizon: int, *, x_hist=None, x_future=None, alpha: float = 1.0, k: int = 64,
                  cross_channel: bool = True, allow=None, device="cpu") -> np.ndarray:
    import sdm
    import torch
    if str(device).startswith("mps"):
        raise ValueError("Kumo Forecast cannot run on MPS: sdm casts to float64 inside its forward "
                         "(sdm/nn/revin.py) and MPS has no float64; pass device='cpu'. Chronos-2 runs on MPS.")
    y = _t(y_hist)
    start = len(G.RECENT)
    G.enforce(G.forecast_history(len(y)), allow)
    G.enforce(G.forecast_nan(y_hist), allow)
    n_future_cols = 0 if x_future is None else _t(x_future).shape[1]
    G.enforce(G.forecast_future_covariates(n_future_cols), allow)
    G.enforce(G.retrieval_inactive(alpha, len(y), horizon), allow)
    xc = _t(x_hist) if x_hist is not None else torch.empty(len(y), 0)
    xq = _t(x_future) if x_future is not None else torch.empty(horizon, 0)
    y, xc, xq = y.to(device), xc.to(device), xq.to(device)     # inputs on the model's device
    m = sdm.models.KumoForecast(cross_channel=cross_channel, device=device)
    t0 = time.perf_counter()
    with torch.no_grad():                                       # Kumo Forecast has no fit(): one forward
        out = m(x_context=xc, y_context=y, x_query=xq, alpha=alpha, k=k)
    point = out.numerical.cpu().numpy()
    settings = dict(alpha=alpha, k=k, cross_channel=cross_channel, device=str(device))
    f = FT.Fit(family="forecast", task="forecast", model=m, model_name="KumoForecast", settings=settings,
               context=_hist_frame(y_hist, x_hist), target="y", output=point,
               extra={"horizon": int(horizon), "x_future": None if x_future is None else np.asarray(x_future, float)},
               guards=list(G.RECENT[start:]), seconds={"forward": round(time.perf_counter() - t0, 3)})
    f._refit = lambda y_hist, x_hist=None, x_future=None, horizon=horizon: _last(kumo_forecast(
        y_hist, horizon, x_hist=x_hist, alpha=alpha, k=k, cross_channel=cross_channel, allow=allow, device=device))
    f.call = {"module": "forecast", "fn": "kumo_forecast", "args": [y_hist, horizon],
              "kwargs": dict(x_hist=x_hist, x_future=x_future, alpha=alpha, k=k, cross_channel=cross_channel,
                             allow=allow, device=str(device))}
    FT.keep(f)
    return point


def chronos2(y_hist, *, x_hist=None, x_future=None, horizon: int | None = None, device="cpu") -> pd.DataFrame:
    """x_future must have the same columns as x_hist (frames are matched by name); the forecast is as long
    as x_future. Without covariates pass horizon. A mismatch raises: nothing is dropped or reordered silently."""
    import sdm
    import torch
    y = _t(y_hist)
    start = len(G.RECENT)
    if x_hist is None:
        if x_future is not None:
            raise ValueError("x_future without x_hist: Chronos-2 uses a covariate's future path only with its "
                             "history; pass both (same columns) or neither")
        if horizon is None:
            raise ValueError("pass x_future (with x_hist) or horizon")
        xc, xq = torch.empty(len(y), 0), torch.empty(horizon, 0)
    else:
        if x_future is None:
            raise ValueError("x_hist without x_future: Chronos-2 does not use a covariate whose future path is "
                             "missing; pass its path, or use chronos2_lead for a covariate that leads the series")
        if isinstance(x_hist, pd.DataFrame) and isinstance(x_future, pd.DataFrame):
            a, b = [str(c) for c in x_hist.columns], [str(c) for c in x_future.columns]
            if a != b:
                if sorted(a) != sorted(b):
                    raise ValueError(f"x_future's columns differ from x_hist's: only in x_hist {sorted(set(a) - set(b))}, "
                                     f"only in x_future {sorted(set(b) - set(a))}")
                x_future = x_future.set_axis(b, axis=1)[a]            # same names, another order: matched by name
        xc, xq = _t(x_hist), _t(x_future)
        if xc.shape[1] != xq.shape[1]:
            raise ValueError(f"x_future has {xq.shape[1]} columns, x_hist has {xc.shape[1]}: they must match")
        if xc.shape[0] != y.shape[0]:
            raise ValueError(f"x_hist has {xc.shape[0]} rows, y_hist has {y.shape[0]}: one covariate row per history row")
        if horizon is not None and int(horizon) != int(xq.shape[0]):
            raise ValueError(f"horizon={horizon} but x_future has {xq.shape[0]} rows: the forecast is as long as the "
                             "future path, so pass one or make them agree")
        if bool(torch.isnan(xq).any()):
            raise ValueError("x_future has missing values: a scenario path must be complete")
        # how far the path leaves the history's range: recorded on the Fit, not enforced (the fade beyond the
        # context was measured for Kumo Tabular, K1-23; for Chronos-2 it is a note)
        names = [str(c) for c in x_hist.columns] if isinstance(x_hist, pd.DataFrame) else [f"x{i}" for i in range(xc.shape[1])]
        G.RECENT.append({**G.feature_range(pd.DataFrame(xc.numpy(), columns=names), pd.DataFrame(xq.numpy(), columns=names)),
                         "enforced": False})
    y, xc, xq = y.to(device), xc.to(device), xq.to(device)     # inputs on the model's device
    if device not in _CHRONOS:                                   # load the weights once per device
        _CHRONOS[device] = sdm.models.Chronos2(device=device)
    m = _CHRONOS[device]
    t0 = time.perf_counter()
    m.fit(xc, y)                                                 # same output as one forward (K0-10)
    bands = m.predict(xq).to_arrow().to_pandas()
    h = int(xq.shape[0])
    f = FT.Fit(family="forecast", task="forecast", model=m, model_name="Chronos2",
               settings={"device": str(device)}, context=_hist_frame(y_hist, x_hist), target="y",
               output=bands, cache=m._cache, seconds={"fit_predict": round(time.perf_counter() - t0, 3)},
               guards=list(G.RECENT[start:]),
               extra={"horizon": h, "x_future": None if x_future is None else np.asarray(x_future, float),
                      "context_length": int(getattr(getattr(m, "model", None), "context_length", 0) or 0)})
    f._refit = lambda y_hist, x_hist=None, x_future=None, horizon=h: _last(chronos2(
        y_hist, x_hist=x_hist, x_future=x_future, horizon=horizon if x_hist is None else None, device=device))
    f.call = {"module": "forecast", "fn": "chronos2", "args": [y_hist],
              "kwargs": dict(x_hist=x_hist, x_future=x_future, horizon=horizon, device=str(device))}
    FT.keep(f)
    return bands


_CHRONOS: dict = {}


def median(bands: pd.DataFrame) -> np.ndarray:
    """The q50 column of a Chronos-2 forecast (the point forecast)."""
    return bands[[c for c in bands.columns if c.endswith("q50")][0]].to_numpy()


def season_of(y, candidates=(4, 7, 12, 13, 24, 26, 52)) -> int:
    """The period with the strongest autocorrelation of the detrended series (1 when none passes 0.3)."""
    y = np.asarray(y, float)
    d = y - pd.Series(y).rolling(9, center=True, min_periods=1).mean().to_numpy()
    best, score = 1, 0.3
    for s in candidates:
        if len(y) >= 3 * s:
            r = float(np.corrcoef(d[s:], d[:-s])[0, 1])
            if r > score:
                best, score = s, r
    return best


def _calendar_periods(season: int) -> list[int]:
    """The season and its half and quarter (52 -> 52, 26, 13; 12 -> 12, 6, 3)."""
    return sorted({season} | {season // d for d in (2, 4) if season % d == 0 and season // d >= 3}, reverse=True) \
        if season > 1 else []


def lead(y_hist, x_hist, max_lag: int, gate: float = 3.0, season: int | None = None) -> dict:
    """The lag (1..max_lag) at which x best leads y, from first differences of the history.

    Returns {"lag", "r", "threshold", "use", "season", "calendar_lag", "boundary_lag"}. use is True only
    when |r| clears gate / sqrt(n), so an unrelated covariate is left out. Differencing keeps a shared trend
    or slow drift from passing for a lead. A covariate that shares only the series' calendar (a quarter-end
    spike in both) still passes, at the calendar lag (calendar_lag=True): chronos2_lead() therefore also
    validates the covariate on the last origins of the history before it uses it.
    """
    yv, xv = np.asarray(y_hist, float), np.asarray(x_hist, float)
    s = season_of(yv) if season is None else int(season)
    periods = _calendar_periods(s)
    dy, dx = np.diff(yv), np.diff(xv)
    best_lag, best_r = 0, 0.0
    for lag in range(1, max_lag + 1):
        r = float(np.corrcoef(dy[lag:], dx[:-lag])[0, 1])
        if abs(r) > abs(best_r):
            best_lag, best_r = lag, r
    threshold = gate / np.sqrt(len(dy) - best_lag)
    return {"lag": best_lag, "r": best_r, "threshold": float(threshold), "use": bool(abs(best_r) > threshold),
            "season": s, "calendar_lag": bool(best_lag in periods), "boundary_lag": bool(best_lag == max_lag)}


def _validate_lead(y, x, lag, horizon, device, origins=3) -> dict | None:
    """Mean MASE over the last `origins` origins inside the history (each `horizon` apart): Chronos-2 with
    the shifted covariate (its median path after the lead) against Chronos-2 alone."""
    yv, xv = np.asarray(y, float), np.asarray(x, float)
    s = season_of(yv)
    rows = []
    for v in range(1, origins + 1):
        o = len(yv) - horizon * v
        if o < max(2 * s, 60) + lag:
            break
        yh, xh, act = yv[:o], xv[:o], yv[o:o + horizon]
        scale = float(np.mean(np.abs(yh[s:] - yh[:-s]))) if s > 1 else float(np.mean(np.abs(np.diff(yh))))
        alone = median(chronos2(yh, horizon=horizon, device=device))
        shifted = np.r_[np.full(lag, xh[0]), xh[:-lag]]
        known = xh[len(xh) - lag:][:horizon]
        rest = horizon - len(known)
        path = known if rest == 0 else np.r_[known, median(chronos2(xh, horizon=rest, device=device))]
        withc = median(chronos2(yh, x_hist=shifted, x_future=path, device=device))
        rows.append((float(np.mean(np.abs(act - withc))) / scale, float(np.mean(np.abs(act - alone))) / scale))
    if not rows:
        return None
    a = np.array(rows)
    return {"origins": len(rows), "mase_with": float(a[:, 0].mean()), "mase_alone": float(a[:, 1].mean())}


def _mix(frames: list[pd.DataFrame]) -> pd.DataFrame:
    """An equal-weight mixture of Chronos-2 forecasts (each 21 quantiles per step), as 21 quantiles per step."""
    cols = [c for c in frames[0].columns if re.search(r"q(\d+)$", str(c))]
    levels = np.array([int(re.search(r"q(\d+)$", str(c)).group(1)) / 100 for c in cols])
    u = (np.arange(400) + 0.5) / 400
    vals = np.stack([f[cols].to_numpy(float) for f in frames])           # (paths, steps, quantiles)
    mixed = np.empty(vals.shape[1:])
    for t in range(vals.shape[1]):
        draws = np.concatenate([np.interp(u, levels, vals[k, t]) for k in range(len(frames))])
        mixed[t] = np.quantile(draws, levels)
    out = frames[0].copy()
    for j, c in enumerate(cols):
        out[c] = mixed[:, j]
    return out


def chronos2_lead(y_hist, x_hist, horizon: int, *, max_lag: int | None = None, gate: float = 3.0,
                  season: int | None = None, paths: str = "mixture", validate: int = 3,
                  device="cpu") -> tuple[pd.DataFrame, dict]:
    """Chronos-2 with a past covariate that leads y and has no future path.

    Shifted by its lead L, the covariate's observed values are the future path for steps 1..L. For steps
    L+1..horizon the covariate is itself uncertain: y is forecast along 10 equal-probability quantile
    paths of a Chronos-2 forecast of the covariate (q05, q15, ..., q95) and the 10 forecasts are mixed,
    so the bands carry the covariate's uncertainty (paths="median" plugs in its median path, as before).
    A covariate that clears lead()'s gate is used only when it also beats y alone on the last `validate`
    origins of the history (validate=0 skips that check). Without a clear lead it forecasts y alone.
    Returns (21 quantiles per step, the lead dict with the validation scores).
    """
    x = np.asarray(x_hist, float)
    info = lead(y_hist, x, max_lag or horizon, gate, season)
    if info["use"] and validate:
        val = _validate_lead(y_hist, x, info["lag"], horizon, device, origins=validate)
        info["validation"] = val
        if val is not None and val["mase_with"] >= val["mase_alone"]:
            info["use"], info["rejected_by"] = False, "validation"
    if not info["use"]:
        bands = chronos2(y_hist, horizon=horizon, device=device)
    else:
        lag = info["lag"]
        shifted = np.r_[np.full(lag, x[0]), x[:-lag]]              # shifted[t] = x[t - lag]
        known = x[len(x) - lag:][:horizon]                          # the path for steps 1..lag
        rest = horizon - len(known)
        if rest == 0:
            path = known
            bands = chronos2(y_hist, x_hist=shifted, x_future=path, device=device)
        else:
            cov = chronos2(x, horizon=rest, device=device)
            qcol = lambda q: [c for c in cov.columns if str(c).endswith(f"q{q:02d}")][0]
            path = np.r_[known, cov[qcol(50)].to_numpy()]
            if paths == "median":
                bands = chronos2(y_hist, x_hist=shifted, x_future=path, device=device)
            else:
                outs = [chronos2(y_hist, x_hist=shifted, x_future=np.r_[known, cov[qcol(q)].to_numpy()], device=device)
                        for q in (5, 15, 25, 35, 45, 55, 65, 75, 85, 95)]
                bands = _mix(outs)
                FT.LAST.output = bands
        info = {**info, "path": [float(v) for v in path], "known_steps": int(len(known)), "paths": paths}
    f = FT.LAST                                                     # the final chronos2() call's Fit
    name = getattr(x_hist, "name", None) or "covariate"
    f.model_name, f.context = "Chronos2", _hist_frame(y_hist, pd.Series(x, name=str(name)))
    f.extra.update(tool="chronos2_lead", lead={k: v for k, v in info.items() if k != "path"},
                   lead_path=info.get("path"), max_lag=int(max_lag or horizon), gate=gate)
    f._refit = lambda y_hist, x_hist=None, x_future=None, horizon=horizon: _last(chronos2_lead(
        y_hist, x_hist, horizon, max_lag=max_lag, gate=gate, season=season, paths=paths, validate=validate,
        device=device))
    f.call = {"module": "forecast", "fn": "chronos2_lead", "args": [y_hist, x_hist, horizon],
              "kwargs": dict(max_lag=max_lag, gate=gate, season=season, paths=paths, validate=validate,
                             device=str(device))}
    return bands, {k: v for k, v in info.items() if k not in ("path", "known_steps", "paths")}
