"""Kumo Forecast and Chronos-2 wrappers that run the guards.

    import forecast as F
    point = F.kumo_forecast(y_hist, horizon=13, x_hist=backlog_hist, alpha=0.7)   # (horizon, targets)
    bands = F.chronos2(y_hist, x_hist=drivers_hist, x_future=scenario_path)       # 21 quantiles per step
    bands, info = F.chronos2_lead(y_hist, backlog_hist, horizon=13)               # a covariate that leads y
    point = F.median(bands)

Kumo Forecast: at least 512 history rows, point forecasts only, future covariates ignored.
Chronos-2: takes a future covariate path (same columns as x_hist) and returns quantiles.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

import guards as G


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
    G.enforce(G.forecast_history(len(y)), allow)
    n_future_cols = 0 if x_future is None else _t(x_future).shape[1]
    G.enforce(G.forecast_future_covariates(n_future_cols), allow)
    G.enforce(G.retrieval_inactive(alpha, len(y), horizon), allow)
    xc = _t(x_hist) if x_hist is not None else torch.empty(len(y), 0)
    xq = _t(x_future) if x_future is not None else torch.empty(horizon, 0)
    y, xc, xq = y.to(device), xc.to(device), xq.to(device)     # inputs on the model's device
    m = sdm.models.KumoForecast(cross_channel=cross_channel, device=device)
    with torch.no_grad():
        out = m(x_context=xc, y_context=y, x_query=xq, alpha=alpha, k=k)
    return out.numerical.cpu().numpy()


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
    with torch.no_grad():
        out = _CHRONOS[device](x_context=xc, y_context=y, x_query=xq)
    return out.to_arrow().to_pandas()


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
        return chronos2(y_hist, horizon=horizon, device=device), info
    lag = info["lag"]
    shifted = np.r_[np.full(lag, x[0]), x[:-lag]]              # shifted[t] = x[t - lag]
    known = x[len(x) - lag:][:horizon]                          # the path for steps 1..lag
    rest = horizon - len(known)
    path = known if rest == 0 else np.r_[known, median(chronos2(x, horizon=rest, device=device))]
    return chronos2(y_hist, x_hist=shifted, x_future=path, device=device), info
