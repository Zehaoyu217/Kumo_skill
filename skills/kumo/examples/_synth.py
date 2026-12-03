"""Seeded synthetic data for the examples. Every generator takes a seed and the examples print
the data hash (sha16), so a rerun can be matched to its output. No real data anywhere.

    panel(seed)            revenue growth by business line and quarter, driven by GDP growth with a
                           kink (losses deepen below zero) and rate changes: the panel example
    vendor_tables(seed)    three linked tables (vendors undated, incidents and spend dated) with a
                           planted leak (current_risk_rating): the classification example
    severity(seed)         a cross-section with a skewed, heteroscedastic target: the regression example
    weekly(seed)           one 700-week series with trend, 52-week season, quarter-end spike and a
                           leading covariate (backlog): the time-series example
"""
from __future__ import annotations

import hashlib

import numpy as np
import pandas as pd


def sha16(df: pd.DataFrame) -> str:
    return hashlib.sha256(df.to_csv(index=False).encode()).hexdigest()[:16]


def panel(seed: int = 0, lines: int = 12, quarters: int = 100) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    n = quarters + 6
    gdp = np.zeros(n)
    for t in range(1, n):
        gdp[t] = 0.004 + 0.45 * gdp[t - 1] + rng.normal(0, 0.008)
    rate = 0.03 + np.cumsum(rng.normal(0, 0.002, n))
    beta = rng.uniform(0.6, 1.6, lines)
    mu = rng.normal(0.008, 0.003, lines)
    rows = []
    for l in range(lines):
        prev, level = mu[l], 100.0 * rng.uniform(0.5, 2.0)
        for t in range(1, n):
            growth = (mu[l] + beta[l] * gdp[t] + 1.5 * beta[l] * min(gdp[t], 0.0)
                      - 0.4 * (rate[t] - rate[t - 1]) + 0.25 * prev + rng.normal(0, 0.006))
            level *= np.exp(growth)
            rows.append({"line": f"L{l:02d}", "t": t, "quarter": t % 4 + 1, "gdp_growth": gdp[t],
                         "rate_change": rate[t] - rate[t - 1], "growth": growth, "revenue": level})
            prev = growth
    df = pd.DataFrame(rows)
    g = df.groupby("line")["growth"]
    df["growth_lag1"], df["growth_lag4"] = g.shift(1), g.shift(4)
    df = df[df["t"] > 6].reset_index(drop=True)
    df["t"] -= 6
    return df


def vendor_tables(seed: int = 0, vendors: int = 600, months: int = 36) -> dict[str, pd.DataFrame]:
    rng = np.random.default_rng(seed)
    tier = rng.choice(["A", "B", "C"], vendors, p=[0.3, 0.5, 0.2])
    country = rng.choice(["DE", "IN", "MX", "US", "VN"], vendors)
    latent = rng.normal(0, 0.8, vendors) + np.select([tier == "C", tier == "B"], [0.6, 0.2], 0.0)
    onboard = rng.integers(0, 12, vendors)
    inc, spend, recent = [], [], np.zeros(vendors)
    base_spend = rng.lognormal(10, 0.6, vendors)
    for m in range(months):
        active = onboard <= m
        trend = 0.02 * m * (latent > 0.8)
        rate = np.exp(-4.0 + latent + trend + 0.35 * np.minimum(recent, 3.0)) * active
        k = rng.poisson(rate)
        for v in np.nonzero(k)[0]:
            for _ in range(k[v]):
                inc.append({"vendor_id": v, "month": m, "severity": int(rng.integers(1, 4))})
        recent = 0.6 * recent + k
        amount = base_spend * np.exp(rng.normal(0, 0.1, vendors) - 0.15 * recent) * active
        spend += [{"vendor_id": v, "month": m, "amount": float(amount[v])} for v in np.nonzero(active)[0]]
    incidents = pd.DataFrame(inc, columns=["vendor_id", "month", "severity"])
    total = incidents.groupby("vendor_id").size().reindex(range(vendors), fill_value=0).to_numpy()
    rating = np.digitize(total + rng.normal(0, 0.5, vendors), [1, 3, 6])   # built from all months: a leak
    vend = pd.DataFrame({"vendor_id": range(vendors), "tier": tier, "country": country,
                         "onboarded_month": onboard, "current_risk_rating": rating})
    return {"vendors": vend, "incidents": incidents, "spend": pd.DataFrame(spend)}


def severity(seed: int = 0, n: int = 3000) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    age = rng.uniform(18, 80, n)
    value = rng.lognormal(10, 0.5, n)
    prior = rng.poisson(0.6, n)
    region = rng.choice(["north", "south", "east", "west"], n)
    channel = rng.choice(["broker", "direct", "online"], n, p=[0.4, 0.35, 0.25])
    reg = pd.Series(region).map({"north": 0.0, "south": 0.25, "east": -0.1, "west": 0.15}).to_numpy()
    mean = (6.0 + 0.45 * np.log(value / 2e4) + 0.004 * (age - 45) ** 2 / 10 + 0.3 * np.minimum(prior, 3)
            + reg + 0.2 * (channel == "broker"))
    noise = rng.normal(0, 0.25 + 0.15 * (prior > 1), n)                      # wider for repeat claimants
    return pd.DataFrame({"age": age, "vehicle_value": value, "prior_claims": prior, "region": region,
                         "channel": channel, "log_severity": mean + noise})


def quarterly(seed: int = 0, quarters: int = 108, effect: float = 4.0) -> pd.DataFrame:
    """One quarterly series with two drivers whose values are given for every quarter (a plan or a scenario):
    `activity` moves y (by `effect` per unit), `rate` is slow and does nothing; the noise persists."""
    rng = np.random.default_rng(seed)
    t = np.arange(quarters)

    def ar(phi, sd):
        v = np.zeros(quarters)
        for i in range(1, quarters):
            v[i] = phi * v[i - 1] + rng.normal(0, sd)
        return v
    activity, rate, u = ar(0.6, 1.0), ar(0.95, 0.3), ar(0.5, 3.0)
    season = np.array([6.0, -2.0, 0.0, -4.0])[t % 4]
    return pd.DataFrame({"quarter": [f"{2000 + i // 4}Q{i % 4 + 1}" for i in t], "q": t % 4 + 1,
                         "y": 100 + season + effect * activity + u, "activity": activity, "rate": rate})


def weekly(seed: int = 0, weeks: int = 700) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    t = np.arange(weeks)
    backlog = np.zeros(weeks)
    for i in range(1, weeks):
        backlog[i] = 0.9 * backlog[i - 1] + rng.normal(0, 1.0)
    lead = np.r_[np.zeros(4), backlog[:-4]]                                    # backlog leads by 4 weeks
    y = (100 + 0.03 * t + 8 * np.sin(2 * np.pi * t / 52) + 4 * np.cos(4 * np.pi * t / 52)
         + 6 * ((t % 13) == 12) + 1.5 * lead + rng.normal(0, 1.5, weeks))
    return pd.DataFrame({"week": t, "y": y, "backlog": backlog})
