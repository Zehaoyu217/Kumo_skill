"""Kumo Forecast and Chronos-2 wrappers that run the guards.

    import forecast as F
    point = F.kumo_forecast(y_hist, horizon=13, x_hist=backlog_hist, alpha=0.7)   # (horizon, targets)
    bands = F.chronos2(y_hist, x_hist=drivers_hist, x_future=scenario_path)       # 21 quantiles per step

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
    m = sdm.models.Chronos2(device=device)
    with torch.no_grad():
        out = m(x_context=xc, y_context=y, x_query=xq)
    return out.to_arrow().to_pandas()
