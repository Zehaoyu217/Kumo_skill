"""Synthetic data with known truth for the kumo skill experiments.

Two generators, both deterministic given a seed:
  make_macro_panel   quarterly revenue by business line, driven by macro variables
  make_vendor_tables vendor base with incidents, spend, assessments, contracts

Only NumPy and pandas are needed. Nothing here touches a Kumo model.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

MACRO = ["gdp_g", "rate_10y", "equity_vol", "credit_spread"]
FEATS = ["line", "qtr", "gdp_g", "gdp_g_lag1", "rate_10y", "equity_vol", "credit_spread", "y_lag4"]
VOL_KINK = 0.25


def _ar1(rng, n, mean, phi, sd, x0=None):
    x = np.empty(n)
    x[0] = mean if x0 is None else x0
    for t in range(1, n):
        x[t] = mean + phi * (x[t - 1] - mean) + rng.normal(0, sd)
    return x


def make_macro_panel(n_lines: int = 12, n_q: int = 100, seed: int = 0, noise: float = 0.025):
    """Return (hist, truth).

    hist:  one row per (line, quarter) with revenue, macro drivers, the target y
           (quarterly log growth) and the feature columns in FEATS.
    truth: the noise-free conditional mean of y on the same index, plus the
           per-line coefficients, so an oracle score exists.

    y[l,t] = a_l + b_l*gdp_g[t] + c_l*gdp_g[t-1] - d_l*max(equity_vol[t]-0.25, 0)
             + s_l[qtr] + phi*y[l,t-4] + eps
    The equity_vol kink is the nonlinearity a linear model misses.
    """
    rng = np.random.default_rng(seed)
    burn = 8
    T = n_q + burn
    gdp = _ar1(rng, T, 0.006, 0.5, 0.006)
    rate = _ar1(rng, T, 0.035, 0.95, 0.003)
    vol = np.exp(_ar1(rng, T, np.log(0.18), 0.7, 0.25))
    spread = _ar1(rng, T, 0.015, 0.8, 0.003)
    dates = pd.date_range("2002-03-31", periods=T, freq="QE")
    qtr = dates.quarter.to_numpy()

    a = rng.normal(0.010, 0.004, n_lines)
    b = rng.normal(2.0, 0.8, n_lines)
    c = rng.normal(1.0, 0.5, n_lines)
    d = np.abs(rng.normal(1.2, 0.4, n_lines))
    s = rng.normal(0, 0.01, (n_lines, 4))
    s -= s.mean(axis=1, keepdims=True)
    phi = 0.25

    rows = []
    for l in range(n_lines):
        y = np.zeros(T)
        m = np.zeros(T)
        for t in range(T):
            ylag4 = y[t - 4] if t >= 4 else 0.0
            glag = gdp[t - 1] if t >= 1 else gdp[0]
            m[t] = (a[l] + b[l] * gdp[t] + c[l] * glag
                    - d[l] * max(vol[t] - VOL_KINK, 0.0) + s[l, qtr[t] - 1] + phi * ylag4)
            y[t] = m[t] + rng.normal(0, noise)
        rev = 100.0 * (l + 1) * np.exp(np.cumsum(y))
        rows.append(pd.DataFrame({
            "line": f"L{l:02d}", "quarter_end": dates, "qtr": qtr, "revenue": rev,
            "gdp_g": gdp, "rate_10y": rate, "equity_vol": vol, "credit_spread": spread,
            "y": y, "y_mean": m,
        }))
    hist = pd.concat(rows, ignore_index=True)
    g = hist.groupby("line", sort=False)
    hist["y_lag4"] = g["y"].shift(4)
    hist["gdp_g_lag1"] = g["gdp_g"].shift(1)
    hist = hist[hist["quarter_end"] >= dates[burn]].reset_index(drop=True)
    truth = {"y_mean": hist.pop("y_mean").to_numpy(), "a": a, "b": b, "c": c, "d": d, "phi": phi,
             "noise": noise}
    return hist, truth


def make_macro_panel_break(n_lines: int = 12, n_q: int = 100, seed: int = 0, noise: float = 0.025,
                           break_from_end: int = 52, slope_factor: float = -0.5, level_shift: float = 0.01):
    """make_macro_panel with one structural break (K1-36). Same draws as make_macro_panel for the same seed;
    from quarter n_q - break_from_end on (counted after the burn-in), each line's GDP slope b_l becomes
    slope_factor * b_l and its intercept a_l + level_shift. Everything before the break, the drivers and the
    noise are identical to make_macro_panel(seed). truth carries the break quarter and the post-break slopes."""
    rng = np.random.default_rng(seed)
    burn = 8
    T = n_q + burn
    t_break = burn + n_q - break_from_end
    gdp = _ar1(rng, T, 0.006, 0.5, 0.006)
    rate = _ar1(rng, T, 0.035, 0.95, 0.003)
    vol = np.exp(_ar1(rng, T, np.log(0.18), 0.7, 0.25))
    spread = _ar1(rng, T, 0.015, 0.8, 0.003)
    dates = pd.date_range("2002-03-31", periods=T, freq="QE")
    qtr = dates.quarter.to_numpy()

    a = rng.normal(0.010, 0.004, n_lines)
    b = rng.normal(2.0, 0.8, n_lines)
    c = rng.normal(1.0, 0.5, n_lines)
    d = np.abs(rng.normal(1.2, 0.4, n_lines))
    s = rng.normal(0, 0.01, (n_lines, 4))
    s -= s.mean(axis=1, keepdims=True)
    phi = 0.25

    rows = []
    for l in range(n_lines):
        y = np.zeros(T)
        m = np.zeros(T)
        for t in range(T):
            ylag4 = y[t - 4] if t >= 4 else 0.0
            glag = gdp[t - 1] if t >= 1 else gdp[0]
            a_t, b_t = (a[l], b[l]) if t < t_break else (a[l] + level_shift, slope_factor * b[l])
            m[t] = (a_t + b_t * gdp[t] + c[l] * glag
                    - d[l] * max(vol[t] - VOL_KINK, 0.0) + s[l, qtr[t] - 1] + phi * ylag4)
            y[t] = m[t] + rng.normal(0, noise)
        rev = 100.0 * (l + 1) * np.exp(np.cumsum(y))
        rows.append(pd.DataFrame({
            "line": f"L{l:02d}", "quarter_end": dates, "qtr": qtr, "revenue": rev,
            "gdp_g": gdp, "rate_10y": rate, "equity_vol": vol, "credit_spread": spread,
            "y": y, "y_mean": m,
        }))
    hist = pd.concat(rows, ignore_index=True)
    g = hist.groupby("line", sort=False)
    hist["y_lag4"] = g["y"].shift(4)
    hist["gdp_g_lag1"] = g["gdp_g"].shift(1)
    hist = hist[hist["quarter_end"] >= dates[burn]].reset_index(drop=True)
    truth = {"y_mean": hist.pop("y_mean").to_numpy(), "a": a, "b": b, "c": c, "d": d, "phi": phi,
             "noise": noise, "break_quarter": dates[t_break], "b_after": slope_factor * b,
             "a_after": a + level_shift}
    return hist, truth


def split_panel(hist: pd.DataFrame, n_test_q: int = 16):
    """Last n_test_q quarters are the query; everything before is context."""
    cut = np.sort(hist["quarter_end"].unique())[-n_test_q]
    is_test = (hist["quarter_end"] >= cut).to_numpy()
    return hist[~is_test].reset_index(drop=True), hist[is_test].reset_index(drop=True), is_test


TIERS = ["critical", "high", "medium", "low"]
TIER_RATE = {"critical": 0.060, "high": 0.035, "medium": 0.018, "low": 0.008}  # incidents / month


def make_vendor_tables(n_vendors: int = 3000, months: int = 48, seed: int = 0,
                       start: str = "2023-01-01"):
    """Return a dict of DataFrames: vendors, incidents, spend, assessments, contracts.

    Monthly incident count ~ Poisson(rate), with
      rate = tier base * exp(frailty) * (1 + 0.8 * incidents in the prior 3 months)
                       * (1.3 if the vendor's last assessment score < 60 else 1.0)
    `frailty` is hidden: it only shows through assessment scores and incident history.

    Planted trap: vendors.current_risk_rating is computed from incidents over the WHOLE
    window, so it leaks the future at any anchor date before the end.
    """
    rng = np.random.default_rng(seed)
    t0 = pd.Timestamp(start)
    month_starts = pd.date_range(t0, periods=months, freq="MS")
    vid = np.array([f"V{i:05d}" for i in range(n_vendors)])
    tier = rng.choice(TIERS, n_vendors, p=[0.08, 0.17, 0.35, 0.40])
    category = rng.choice(["cloud", "data", "staffing", "facilities", "software", "payments"], n_vendors)
    country = rng.choice(["US", "UK", "IN", "DE", "SG"], n_vendors, p=[0.5, 0.15, 0.15, 0.1, 0.1])
    frailty = rng.normal(0, 0.7, n_vendors)
    base = np.array([TIER_RATE[t] for t in tier])
    tier_rank = np.array([3 - TIERS.index(t) for t in tier])  # critical = 3 ... low = 0
    onboard = rng.integers(0, max(1, months // 3), n_vendors)  # first active month

    # assessments: about yearly, score falls with frailty
    a_rows = []
    last_score = np.full(n_vendors, 75.0)
    assess_month = rng.integers(0, 12, n_vendors)
    counts = np.zeros((months, n_vendors), dtype=int)
    inc_rows, spend_rows = [], []
    for m in range(months):
        active = onboard <= m
        due = active & ((m - assess_month) % 12 == 0)
        if due.any():
            sc = np.clip(75 - 12 * frailty[due] + rng.normal(0, 6, due.sum()), 20, 100).round(0)
            last_score[due] = sc
            day = rng.integers(0, 27, due.sum())
            a_rows.append(pd.DataFrame({"vendor_id": vid[due],
                                        "assessed_at": month_starts[m] + pd.to_timedelta(day, "D"),
                                        "score": sc}))
        recent = counts[max(0, m - 3):m].sum(axis=0) if m else np.zeros(n_vendors)
        rate = base * np.exp(frailty) * (1 + 0.8 * recent) * np.where(last_score < 60, 1.3, 1.0)
        k = rng.poisson(np.where(active, np.minimum(rate, 3.0), 0.0))
        counts[m] = k
        idx = np.repeat(np.arange(n_vendors), k)
        if idx.size:
            inc_rows.append(pd.DataFrame({
                "vendor_id": vid[idx],
                "opened_at": month_starts[m] + pd.to_timedelta(rng.integers(0, 27, idx.size), "D")
                             + pd.to_timedelta(rng.integers(0, 24, idx.size), "h"),
                "severity": rng.choice(["low", "medium", "high"], idx.size, p=[0.6, 0.3, 0.1]),
                "kind": rng.choice(["outage", "data", "delivery", "security"], idx.size),
            }))
        paying = active & (rng.random(n_vendors) < 0.85)
        amt = np.exp(rng.normal(9.0 + 0.6 * tier_rank, 0.5, n_vendors))
        spend_rows.append(pd.DataFrame({"vendor_id": vid[paying],
                                        "invoice_date": month_starts[m] + pd.Timedelta(days=14),
                                        "amount": amt[paying].round(2)}))

    incidents = pd.concat(inc_rows, ignore_index=True).sort_values("opened_at").reset_index(drop=True)
    incidents.insert(0, "incident_id", np.arange(len(incidents)))
    spend = pd.concat(spend_rows, ignore_index=True)
    spend.insert(0, "invoice_id", np.arange(len(spend)))
    assessments = pd.concat(a_rows, ignore_index=True)
    assessments.insert(0, "assessment_id", np.arange(len(assessments)))
    c_start = month_starts[onboard]
    contracts = pd.DataFrame({"contract_id": np.arange(n_vendors), "vendor_id": vid,
                              "start_date": c_start,
                              "end_date": c_start + pd.to_timedelta(rng.choice([365, 730, 1095], n_vendors), "D"),
                              "annual_value": np.exp(rng.normal(11.5, 0.8, n_vendors)).round(0)})
    total = counts.sum(axis=0)
    rating = np.where(total >= 6, "red", np.where(total >= 2, "amber", "green"))
    vendors = pd.DataFrame({"vendor_id": vid, "tier": tier, "category": category, "country": country,
                            "current_risk_rating": rating})
    return {"vendors": vendors, "incidents": incidents, "spend": spend,
            "assessments": assessments, "contracts": contracts}


BACKLOG_LEAD = 4
BACKLOG_BETA = 0.6


def make_weekly_series(n_weeks: int = 700, seed: int = 0, noise: float = 1.0):
    """Return (df, truth) for K1-13 and K1-14: one weekly series with a leading covariate.

    df: week (Monday dates), y, backlog.
    y[t] = level[t] + 6*sin(2*pi*t/52.18) + 3*cos(2*pi*t/52.18) + spike[t]
           + BACKLOG_BETA * backlog[t - 4] + ar[t]
      level: 100 + 0.02*t (slow trend); spike: +5 in the last week of each quarter
      ar: AR(1) with phi 0.6 and sd `noise`; backlog: AR(1) around 10 with phi 0.85, sd 2.
    The backlog leads y by BACKLOG_LEAD weeks, so a shocked future backlog path moves y
    from step 5 of a forecast onward; the true direction of a positive shock is up.
    truth: noise-free mean of y, the coefficients, and `effect(shock_path)` for a future path.
    """
    rng = np.random.default_rng(seed)
    T = n_weeks + BACKLOG_LEAD
    t = np.arange(T)
    backlog = _ar1(rng, T, 10.0, 0.85, 2.0)
    weeks = pd.date_range("2013-01-07", periods=T, freq="W-MON")
    q_end = np.asarray((weeks + pd.Timedelta(days=7)).quarter != weeks.quarter)
    season = 6 * np.sin(2 * np.pi * t / 52.18) + 3 * np.cos(2 * np.pi * t / 52.18)
    lagged = np.concatenate([np.full(BACKLOG_LEAD, backlog[0]), backlog[:-BACKLOG_LEAD]])
    mean = 100 + 0.02 * t + season + 5.0 * q_end + BACKLOG_BETA * lagged
    ar = _ar1(rng, T, 0.0, 0.6, noise)
    y = mean + ar
    keep = slice(BACKLOG_LEAD, T)
    df = pd.DataFrame({"week": weeks[keep], "y": y[keep], "backlog": backlog[keep]}).reset_index(drop=True)
    truth = {"mean": mean[keep], "lead": BACKLOG_LEAD, "beta": BACKLOG_BETA, "trend": 0.02,
             "spike": 5.0, "ar_phi": 0.6, "noise": noise}
    return df, truth


DRIVER_KINK = 0.5


def make_persistent_series(n: int = 120, seed: int = 0) -> pd.DataFrame:
    """K1-48: one quarterly series as a table in time order: t, q (quarter of the year), x1, x2, y.

    y[t] = 50 + 3*x1[t] + s[q] + u[t], s = (1.5, -0.5, 0, -1) for quarters 1 to 4
      x1: AR(1) around 0, phi 0.6, innovation sd 1: the real driver.
      x2: AR(1) around 0, phi 0.97, innovation sd 1: slow, with NO effect on y; its value marks the period.
      u:  AR(1), phi 0.8, innovation sd 2: what the columns cannot explain, and it persists.
    A held-out quarter's neighbours in time share its u and have nearly its x2, so shuffled folds can score it
    from them; a later quarter cannot be scored that way.
    """
    rng = np.random.default_rng(seed)
    t = np.arange(n)
    q = t % 4 + 1
    x1 = _ar1(rng, n, 0.0, 0.6, 1.0)
    x2 = _ar1(rng, n, 0.0, 0.97, 1.0)
    u = _ar1(rng, n, 0.0, 0.8, 2.0)
    s = np.array([1.5, -0.5, 0.0, -1.0])[q - 1]
    return pd.DataFrame({"t": t, "q": q.astype(str), "x1": x1, "x2": x2, "y": 50 + 3.0 * x1 + s + u})


def make_driver_series(n_months: int = 240, seed: int = 0, shape: str = "linear", noise: float = 1.0):
    """Return (df, truth) for K1-43 and K1-44: one monthly series with two drivers whose future paths are given
    (a plan or a scenario), laid out as a table: month_end, month, y, x1, x2.

    y[t] = 100 + 0.05*t + 3*sin(2*pi*t/12) + 1.5*cos(2*pi*t/12) - 2*x1[t] + g(x2[t]) + ar[t]
      g = 1.5*x2 (shape "linear") or 3*max(x2 - DRIVER_KINK, 0) (shape "kink")
      x1, x2: AR(1) around 0 with phi 0.8 and 0.6, innovation sd 1; ar: AR(1) with phi 0.5, innovation sd `noise`.
    truth: the noise-free mean of y and the coefficients.
    """
    if shape not in ("linear", "kink"):
        raise ValueError(f"shape must be 'linear' or 'kink', got {shape!r}")
    rng = np.random.default_rng(seed)
    t = np.arange(n_months)
    x1 = _ar1(rng, n_months, 0.0, 0.8, 1.0)
    x2 = _ar1(rng, n_months, 0.0, 0.6, 1.0)
    g = 1.5 * x2 if shape == "linear" else 3.0 * np.maximum(x2 - DRIVER_KINK, 0.0)
    mean = 100 + 0.05 * t + 3 * np.sin(2 * np.pi * t / 12) + 1.5 * np.cos(2 * np.pi * t / 12) - 2.0 * x1 + g
    y = mean + _ar1(rng, n_months, 0.0, 0.5, noise)
    months = pd.date_range("2006-01-31", periods=n_months, freq="ME")
    df = pd.DataFrame({"month_end": months, "month": months.month.to_numpy(), "y": y, "x1": x1, "x2": x2})
    truth = {"mean": mean, "trend": 0.05, "b1": -2.0, "shape": shape, "kink": DRIVER_KINK, "ar_phi": 0.5,
             "noise": noise}
    return df, truth
