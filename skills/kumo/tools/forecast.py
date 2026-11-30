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
    """x_future must have the same columns as x_hist; without covariates pass horizon."""
    import sdm
    import torch
    y = _t(y_hist)
    if x_hist is None:
        if horizon is None:
            raise ValueError("pass x_future (with x_hist) or horizon")
        xc, xq = torch.empty(len(y), 0), torch.empty(horizon, 0)
    else:
        xc, xq = _t(x_hist), _t(x_future)
        if xc.shape[1] != xq.shape[1]:
            raise ValueError(f"x_future has {xq.shape[1]} columns, x_hist has {xc.shape[1]}: they must match")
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


def lead(y_hist, x_hist, max_lag: int, gate: float = 3.0) -> dict:
    """The lag (1..max_lag) at which x best leads y, from first differences of the history.

    Returns {"lag", "r", "threshold", "use"}. use is True only when |r| clears gate / sqrt(n), so an
    unrelated covariate is left out. Differencing keeps a shared trend or slow drift from passing
    for a lead.
    """
    dy, dx = np.diff(np.asarray(y_hist, float)), np.diff(np.asarray(x_hist, float))
    best_lag, best_r = 0, 0.0
    for lag in range(1, max_lag + 1):
        r = float(np.corrcoef(dy[lag:], dx[:-lag])[0, 1])
        if abs(r) > abs(best_r):
            best_lag, best_r = lag, r
    threshold = gate / np.sqrt(len(dy) - best_lag)
    return {"lag": best_lag, "r": best_r, "threshold": float(threshold), "use": bool(abs(best_r) > threshold)}


def chronos2_lead(y_hist, x_hist, horizon: int, *, max_lag: int | None = None, gate: float = 3.0,
                  device="cpu") -> tuple[pd.DataFrame, dict]:
    """Chronos-2 with a past covariate that leads y and has no future path.

    Shifted by its lead L, the covariate's observed values are the future path for steps 1..L; a
    Chronos-2 forecast of the covariate fills steps L+1..horizon. Without a clear lead (see lead())
    it forecasts y alone. Returns (21 quantiles per step, the lead dict).
    """
    x = np.asarray(x_hist, float)
    info = lead(y_hist, x, max_lag or horizon, gate)
    if not info["use"]:
        bands = chronos2(y_hist, horizon=horizon, device=device)
    else:
        lag = info["lag"]
        shifted = np.r_[np.full(lag, x[0]), x[:-lag]]              # shifted[t] = x[t - lag]
        known = x[len(x) - lag:][:horizon]                          # the path for steps 1..lag
        rest = horizon - len(known)
        path = known if rest == 0 else np.r_[known, median(chronos2(x, horizon=rest, device=device))]
        bands = chronos2(y_hist, x_hist=shifted, x_future=path, device=device)
        info = {**info, "path": [float(v) for v in path], "known_steps": int(len(known))}
    f = FT.LAST                                                     # the final chronos2() call's Fit
    name = getattr(x_hist, "name", None) or "covariate"
    f.model_name, f.context = "Chronos2", _hist_frame(y_hist, pd.Series(x, name=str(name)))
    f.extra.update(tool="chronos2_lead", lead={k: v for k, v in info.items() if k != "path"},
                   lead_path=info.get("path"), max_lag=int(max_lag or horizon), gate=gate)
    f._refit = lambda y_hist, x_hist=None, x_future=None, horizon=horizon: _last(chronos2_lead(
        y_hist, x_hist, horizon, max_lag=max_lag, gate=gate, device=device))
    f.call = {"module": "forecast", "fn": "chronos2_lead", "args": [y_hist, x_hist, horizon],
              "kwargs": dict(max_lag=max_lag, gate=gate, device=str(device))}
    return bands, {k: v for k, v in info.items() if k not in ("path", "known_steps")}
