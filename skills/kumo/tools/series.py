"""One series whose drivers are given for the periods to forecast (a plan or a scenario).

    import series as S
    bt = S.backtest(y, X, horizon=12, season=4, device="mps")   # X: one row per period of y, then the 12 given rows
    print(bt.summary())      # MASE and MAPE by horizon block, every model and simple forecast, and what to ship
    bt.forecast()            # step, forecast (the one to ship), kumo, baseline, lo80, hi80, outside
    bt.drivers()             # what each driver's path does to the model's forecast, against a placebo band

backtest() forecasts from rolling origins inside the history, giving each model the drivers' actual later
values, so every score is out of time and uses only what was known at its origin. The Kumo models (Chronos-2
with the driver paths, Kumo Tabular on the level, Kumo Tabular on the change since the origin) and the simple
forecasts (last value, last season, mean of the last one and two seasons, each period's mean over the last
three seasons) are scored on the same origins.
verdict() ships a Kumo model alone only when it beats the best simple forecast by more than 2 standard errors
of the per-origin differences, drops a model that loses by as much, and ships the average of the two when
neither wins (K1-46: on a real series that average cost nothing against the simple forecast and beat it).
The standard error counts origins closer than a season apart for the share of a season each adds (K1-52).
"""
from __future__ import annotations

import math

import numpy as np
import pandas as pd

import guards as G

SIMPLE = ("naive", "seasonal_naive", "mean_1s", "mean_2s", "season_mean")
RULES = ("gate_blend", "gate")
RESERVED = ("period", "y", "last_change")          # columns the Kumo Tabular layouts add themselves
MODELS = ("chronos2_cov", "tabular_level", "tabular_change")
LABEL = {"naive": "last value", "seasonal_naive": "last season", "mean_1s": "mean of the last season",
         "mean_2s": "mean of the last two seasons", "season_mean": "each period's mean, last 3 seasons",
         "chronos2_cov": "Chronos-2 with the driver paths",
         "chronos2": "Chronos-2, series alone", "tabular_level": "Kumo Tabular, level on the drivers",
         "tabular_change": "Kumo Tabular, change since the origin"}
AVERAGE = "the average that ships"
BACKTEST_RANGE = {"feature_range": "series.backtest: an origin inside the history is scored as it comes; the "
                                   "scenario rows' own range is reported in the summary"}


# ---------------------------------------------------------------- scores
def mase_scale(y_hist, season: int) -> float:
    """The history's mean absolute change over one season (one step when season is 1): MASE's denominator."""
    y = np.asarray(y_hist, float)
    k = season if season > 1 and len(y) > season else 1
    return float(np.mean(np.abs(y[k:] - y[:-k])))


def mase(actual, pred, y_hist, season: int) -> float:
    return float(np.mean(np.abs(np.asarray(actual, float) - np.asarray(pred, float))) / mase_scale(y_hist, season))


def mape(actual, pred, floor: float | None = None) -> float | None:
    """Mean absolute percentage error, in percent; None when an actual is zero, negative while others are
    positive, or under `floor` in size (a percentage of a near-zero actual says nothing: use wmape)."""
    a, p = np.asarray(actual, float), np.asarray(pred, float)
    if not len(a) or np.any(a == 0) or (np.any(a < 0) and np.any(a > 0)) or (floor is not None and np.any(np.abs(a) < floor)):
        return None
    return float(100 * np.mean(np.abs(a - p) / np.abs(a)))


def mape_where_defined(actual, pred, floor: float | None = None):
    """(MAPE over the actuals above zero and not under `floor` in size, how many actuals were left out). One
    negative quarter in a backtest window must not hide the percentage error of every other quarter."""
    a, p = np.asarray(actual, float).ravel(), np.asarray(pred, float).ravel()
    ok = (a > 0) if np.sum(a > 0) >= np.sum(a < 0) else (a < 0)
    if floor is not None:
        ok &= np.abs(a) >= floor
    if not ok.any():
        return None, int(len(a))
    return float(100 * np.mean(np.abs(a[ok] - p[ok]) / np.abs(a[ok]))), int((~ok).sum())


def wmape(actual, pred) -> float | None:
    """Sum of absolute errors over the sum of absolute actuals, in percent: defined when single actuals are near zero."""
    a, p = np.asarray(actual, float), np.asarray(pred, float)
    d = np.sum(np.abs(a))
    return float(100 * np.sum(np.abs(a - p)) / d) if d > 0 else None


def counted_origins(origins, season: int, horizon: int) -> float:
    """How many origins the rule's standard error counts. An origin a whole season after the one before it (or a
    whole horizon, when that is shorter) counts as one. A closer one counts for the share of that span it adds:
    the two are scored on nearly the same periods, so their scores move together and a standard error that counts
    both in full reads too small (K1-52, three models on one real series scored over 12 quarters: 0.52 of its
    long-run value with an origin at every quarter, 0.67 with origins 2 quarters apart, 0.88 a season apart;
    counted this way 1.02, 0.93 and 0.88)."""
    o = sorted(int(x) for x in origins)
    unit = max(1, min(int(season), int(horizon)))
    return float(1 + sum(min(b - a, unit) / unit for a, b in zip(o, o[1:]))) if o else 0.0


def simple_forecasts(y_hist, h: int, season: int) -> dict:
    y = np.asarray(y_hist, float)
    s = max(1, int(season))
    out = {"naive": np.repeat(y[-1], h), "mean_1s": np.repeat(y[-s:].mean(), h), "mean_2s": np.repeat(y[-2 * s:].mean(), h)}
    out["seasonal_naive"] = np.resize(y[-s:], h) if s > 1 else out["naive"].copy()
    k = max(1, min(3, len(y) // s))                               # each period of the season averaged over up to 3 seasons
    out["season_mean"] = np.resize(y[-k * s:].reshape(k, s).mean(0), h)
    return out


# ---------------------------------------------------------------- models (o = rows of history)
def _chronos(y, X, period, o, h, season, opt, cov=True):
    import forecast as F
    if cov and X is not None:
        bands = F.chronos2(y[:o], x_hist=X.iloc[:o], x_future=X.iloc[o:o + h], device=opt["device"])
    else:
        bands = F.chronos2(y[:o], horizon=h, device=opt["device"])
    col = lambda end: bands[[c for c in bands.columns if str(c).endswith(end)][0]].to_numpy(float)   # noqa: E731
    return col("q50"), col("q10"), col("q90")


def _tab_level(y, X, period, o, h, season, opt):
    """One fit: the level on the period of the season and the drivers of the same period; the h given rows are the query."""
    import tabular as T
    cols = ["period"] + list(X.columns)
    frame = X.assign(period=period)
    ctx = frame.iloc[:o][cols].assign(y=y[:o]).reset_index(drop=True)
    qry = frame.iloc[o:o + h][cols].reset_index(drop=True)
    fit = T.fit(ctx, cols, "y", task="regression", overrides={"period": "categorical"}, **opt)
    q = fit.predict(qry, allow=BACKTEST_RANGE)
    return q["q500"].to_numpy(float), q["q100"].to_numpy(float), q["q900"].to_numpy(float)


def _tab_change(y, X, period, o, h, season, opt, steps=None):
    """One fit per step k: the change y[t] - y[t-k] on the period, each driver at t and at t-k, and the last
    change before the origin; every column is known at t-k. The forecast is the last level plus the change.
    steps: fit only these steps (1-based); the others come back as NaN."""
    import tabular as T
    names = list(X.columns)
    xv = X.to_numpy(float)
    med, lo, hi = np.full(h, np.nan), np.full(h, np.nan), np.full(h, np.nan)
    for k in (range(1, h + 1) if steps is None else steps):
        def frame(ts):
            ts = np.asarray(ts, int)
            out = pd.DataFrame({"period": period[ts]})
            for j, c in enumerate(names):
                out[c], out[f"{c}_at_origin"] = xv[ts, j], xv[ts - k, j]
            out["last_change"] = y[ts - k] - y[ts - k - 1]
            return out
        ts = np.arange(k + 1, o)
        if len(ts) < 8:
            raise ValueError(f"only {len(ts)} rows for a {k}-step change with {o} rows of history")
        ctx = frame(ts).assign(y=y[ts] - y[ts - k])
        qry = frame([o + k - 1])
        feats = [c for c in ctx.columns if c != "y"]
        fit = T.fit(ctx, feats, "y", task="regression", overrides={"period": "categorical"}, **opt)
        q = fit.predict(qry, allow=BACKTEST_RANGE)
        med[k - 1], lo[k - 1], hi[k - 1] = (y[o - 1] + float(q[c].iloc[0]) for c in ("q500", "q100", "q900"))
    return med, lo, hi


_RUN = {"chronos2_cov": _chronos, "tabular_level": _tab_level, "tabular_change": _tab_change,
        "chronos2": lambda *a: _chronos(*a, cov=False)}


# ---------------------------------------------------------------- the backtest
class Backtest:
    """Forecasts of every model and simple forecast at every origin, their scores, and what to ship."""

    def __init__(self, **kw):
        self.__dict__.update(kw)

    # -- scores -------------------------------------------------------------
    def _err(self, name):
        return np.abs(self.preds[name] - self.actual)

    def per_origin(self, name) -> np.ndarray:
        """MASE of one forecast at each backtest origin (its own history's scale); NaN where any step is missing."""
        return np.mean(self._err(name), 1) / self.scale

    def _scores(self, name, pred, kind) -> dict:
        """One row of scores for a forecast array (origins x steps), over the origins where it has every step."""
        e, a = np.abs(pred - self.actual), self.actual
        ok = ~np.isnan(e).any(1)
        r = {"forecast": name, "kind": kind, "origins": int(ok.sum()),
             "mase": float(np.mean((e.mean(1) / self.scale)[ok])) if ok.any() else np.nan}
        for lab, (i, j) in self.blocks.items():
            r[f"mase_{lab}"] = float(np.mean(e[ok][:, i:j].mean(1) / self.scale[ok])) if ok.any() else np.nan
        r["mape"], r["mape_left_out"] = mape_where_defined(a[ok], pred[ok], self.mape_floor) if ok.any() else (None, 0)
        for lab, (i, j) in self.blocks.items():
            r[f"mape_{lab}"] = mape_where_defined(a[ok][:, i:j], pred[ok][:, i:j], self.mape_floor)[0] if ok.any() else None
        r["wmape"] = wmape(a[ok], pred[ok]) if ok.any() else None
        return r

    def table(self) -> pd.DataFrame:
        rows = []
        for name in self.names:
            r = self._scores(name, self.preds[name], self.kind[name])
            ok = ~np.isnan(self._err(name)).any(1)
            if name in self.bands and ok.any():
                lo, hi = self.bands[name]
                r["cover80"] = float(np.mean((self.actual[ok] >= lo[ok]) & (self.actual[ok] <= hi[ok])))
            rows.append(r)
        return pd.DataFrame(rows).sort_values("mase").reset_index(drop=True)

    # -- the rule -----------------------------------------------------------
    def verdict(self, rule: str | None = None) -> dict:
        """Which forecast to ship. default = the simple forecast with the lowest mean backtest MASE; model = the
        model with the lowest. rule="gate_blend" (the default): the model alone when its mean gain over the
        default, paired by origin, exceeds 2 standard errors; the default alone when the model loses by more
        than 2 standard errors; otherwise the average of the two. rule="gate": the model on a 2-standard-error
        win, else the default (never the average)."""
        rule = rule or self.rule
        if rule not in RULES:
            raise ValueError(f"rule must be one of {RULES}, got {rule!r}")
        m = {n: self.per_origin(n) for n in self.names}
        # a candidate must have forecast every step at every origin, and the given rows too
        full = lambda n: not np.isnan(m[n]).any() and (                             # noqa: E731
            self.final is None or (n in self.final and not np.isnan(self.final[n]).any()))
        simple = [n for n in self.names if self.kind[n] == "simple"]
        models = [n for n in self.names if self.kind[n] != "simple" and full(n)]
        default = min(simple, key=lambda n: float(np.mean(m[n])))
        out = {"rule": rule, "default": default, "default_mase": float(np.mean(m[default])), "origins": len(self.origins),
               "model": None, "ship": "baseline", "shipped": default}
        if not models:
            out["why"] = "no model ran at every origin, so the simple forecast ships"
            return out
        model = min(models, key=lambda n: float(np.mean(m[n])))
        d = m[model] - m[default]
        gain = float(np.mean(d))
        counted = counted_origins(self.origins, self.season, self.horizon)     # origins closer than a season count for less
        se = float(np.std(d, ddof=1) / math.sqrt(counted)) if len(d) > 2 else None
        out.update(model=model, model_mase=float(np.mean(m[model])), gain=gain, se=se, counted=counted,
                   model_better_in=int(np.sum(d < 0)))
        lab, base = LABEL.get(model, model), LABEL.get(default, default)
        if se is None:
            out["why"] = (f"{len(d)} backtest origins are too few to show a win: {base} ships "
                          f"(MASE {out['default_mase']:.2f}; {lab} {out['model_mase']:.2f})")
            return out
        # every verdict states its bar with the numbers: a write-up that quotes it has stated its standard
        two, better = f"2 standard errors of their difference ({2 * se:.2f} MASE)", f"better at {out['model_better_in']}"
        if gain < -2 * se:
            out.update(ship="model", shipped=model)
            out["why"] = (f"{lab} beat {base} by {-gain:.2f} MASE over {len(d)} origins, more than {two}, the bar for a "
                          "model to ship alone: it ships")
        elif rule == "gate_blend" and gain <= 2 * se:
            out.update(ship="blend", shipped=f"average of {default} and {model}")
            out["why"] = (f"{lab} against {base}: {gain:+.2f} MASE over {len(d)} origins ({better}). The bar for a model "
                          f"to ship alone is a gain of more than {two}, and for dropping it a loss as large: neither was "
                          "met, so there is no winner and the average of the two ships. No model earned its place alone")
        elif gain > 2 * se:
            out["why"] = (f"{lab} lost to {base} by {gain:.2f} MASE over {len(d)} origins ({better}), more than {two}, the "
                          f"bar for dropping a model. No model earned its place: {base} ships")
        else:
            out["why"] = (f"{lab} did not beat {base} by more than {two}, the bar for a model to ship alone: {gain:+.2f} "
                          f"MASE over {len(d)} origins ({better}). No model earned its place: {base} ships")
        return out

    def _shipped_path(self, which, v):
        if v["ship"] == "blend":
            return (which[v["default"]] + which[v["model"]]) / 2
        return which[v["shipped"]]

    def shipped_scores(self, rule: str | None = None) -> dict:
        """The backtest scores of what the rule ships, as a row of table(): the average's own when the average ships."""
        v = self.verdict(rule)
        return self._scores(v["shipped"], self._shipped_path(self.preds, v), "shipped")

    def _pick(self, rule, keep):
        """(ship, default, model) as verdict() decides them, from the origins in `keep` alone."""
        m = {n: self.per_origin(n) for n in self.names}
        full = lambda n: not np.isnan(m[n]).any() and (                             # noqa: E731
            self.final is None or (n in self.final and not np.isnan(self.final[n]).any()))
        simple = [n for n in self.names if self.kind[n] == "simple"]
        models = [n for n in self.names if self.kind[n] != "simple" and full(n)]
        default = min(simple, key=lambda n: float(np.mean(m[n][keep])))
        if not models:
            return "baseline", default, None
        model = min(models, key=lambda n: float(np.mean(m[n][keep])))
        d = m[model][keep] - m[default][keep]
        gain = float(np.mean(d))
        counted = counted_origins(np.asarray(self.origins)[keep], self.season, self.horizon)
        se = float(np.std(d, ddof=1) / math.sqrt(counted)) if len(d) > 2 else None
        if se is not None and gain < -2 * se:
            return "model", default, model
        if se is not None and rule == "gate_blend" and gain <= 2 * se:
            return "blend", default, model
        return "baseline", default, model

    def without_the_pick(self, rule: str | None = None) -> dict | None:
        """The rule scored without its own pick: each origin is forecast as the other origins alone would decide (which
        simple forecast, which model, alone or averaged), so no forecast is scored on an origin that helped choose it.
        table() compares every candidate on the same origins and its best rows are optimistic for that reason.
        None with fewer than 4 origins."""
        rule = rule or self.rule
        if rule not in RULES:
            raise ValueError(f"rule must be one of {RULES}, got {rule!r}")
        k = len(self.origins)
        if k < 4:
            return None
        ship, simple, same = np.empty(k), np.empty(k), 0
        how_all = self._pick(rule, np.ones(k, bool))
        for i in range(k):
            how, default, model = self._pick(rule, np.arange(k) != i)
            path = (self.preds[default][i] + self.preds[model][i]) / 2 if how == "blend" else \
                self.preds[model if how == "model" else default][i]
            ship[i] = np.mean(np.abs(path - self.actual[i])) / self.scale[i]
            simple[i] = np.mean(np.abs(self.preds[default][i] - self.actual[i])) / self.scale[i]
            same += (how, default, model) == how_all
        return {"shipped": float(ship.mean()), "simple": float(simple.mean()), "origins": k,
                "candidates": len(self.names), "same_pick": int(same)}

    # -- the forecast -------------------------------------------------------
    def forecast(self, rule: str | None = None) -> pd.DataFrame:
        """The given future rows: the forecast to ship, the best Kumo model's, the best simple one's, and an 80%
        band from the shipped forecast's own backtest errors at the same horizon block."""
        if self.final is None:
            raise ValueError("no future rows were given: pass X with `horizon` rows after the history")
        v = self.verdict(rule)
        ship = self._shipped_path(self.final, v)
        back = self._shipped_path(self.preds, v)
        err = self.actual - back
        lo, hi = np.empty(self.horizon), np.empty(self.horizon)
        for i, j in self.blocks.values():
            e = err[:, i:j].ravel()
            e = e[~np.isnan(e)]
            lo[i:j], hi[i:j] = (np.quantile(e, 0.1), np.quantile(e, 0.9)) if len(e) >= 8 else (np.nan, np.nan)
        out = pd.DataFrame({"step": np.arange(1, self.horizon + 1), "forecast": ship, "shipped": v["shipped"],
                            "kumo": self.final[v["model"]] if v.get("model") else np.nan,
                            "baseline": self.final[v["default"]], "lo80": ship + lo, "hi80": ship + hi})
        if self.index is not None:
            out.insert(1, "period", list(self.index))
        out["outside"] = [", ".join(c for c, far in self.range_rows.items() if far[k]) for k in range(self.horizon)]
        return out

    # -- drivers ------------------------------------------------------------
    def drivers(self, model: str | None = None, names=None, placebo: int = 19, top: int = 6, shock_sd: float = 1.0) -> pd.DataFrame:
        """What each driver's given path does to a model's forecast: the mean change in the forecast when the
        path is raised by `shock_sd` history SDs (kept inside the history's range), and how often the same
        shock moves the forecast as far when the driver's history is shifted in time, which cuts its link to
        the series (p = (1 + hits) / (placebo + 1)). Placebos run for the `top` drivers by size of response.
        The change layout is read at the last step of each horizon block (one fit each, not one per step).
        response is per +1 SD of the driver; the shock goes down instead when the path has no room upward.
        moved_sd is how far the path could move before the history's range stopped it."""
        if self.X is None or self.final is None:
            raise ValueError("drivers() needs the drivers and their future rows")
        v = self.verdict()
        model = model or v.get("model") or next((n for n in self.names if n in _RUN), None)
        if model not in _RUN:
            raise ValueError(f"drivers() runs for {sorted(_RUN)}; got {model!r} (a model passed in extra= is not swept)")
        n, h, X = len(self.y), self.horizon, self.X
        unknown = [c for c in (names or []) if c not in X.columns]
        if unknown:
            raise ValueError(f"not drivers of this backtest: {unknown}; choose from {list(X.columns)}")
        if model == "tabular_change":                 # one fit per block end instead of one per step
            ends = [j for _, j in self.blocks.values()]
            run = lambda frame: _tab_change(self.y, frame, self.period, n, h, self.season, self.opt, steps=ends)[0][[j - 1 for j in ends]]   # noqa: E731
        else:
            run = lambda frame: _RUN[model](self.y, frame, self.period, n, h, self.season, self.opt)[0]   # noqa: E731

        def room(c):                                  # +1: shock up; -1: no room above the path, shock down
            sd, lo, hi = X[c].iloc[:n].std(), X[c].iloc[:n].min(), X[c].iloc[:n].max()
            x = X[c].iloc[n:].to_numpy(float)
            up = float(np.mean(np.clip(x + shock_sd * sd, lo, hi) - x))
            down = float(np.mean(x - np.clip(x - shock_sd * sd, lo, hi)))
            return (1 if up >= down else -1), (max(up, down) / sd if sd > 0 else 0.0)

        def shocked(frame, c, sign):
            f = frame.copy()
            sd, lo, hi = X[c].iloc[:n].std(), X[c].iloc[:n].min(), X[c].iloc[:n].max()
            f.iloc[n:, f.columns.get_loc(c)] = np.clip(f[c].iloc[n:] + sign * shock_sd * sd, lo, hi)
            return f
        base = run(X)
        rows = []
        for c in (names or list(X.columns)):
            sign, moved = room(c)
            rows.append({"driver": c, "response": sign * float(np.mean(run(shocked(X, c, sign)) - base)) if moved > 0.05 else np.nan,
                         "moved_sd": moved, "shock": "up" if sign > 0 else "down"})
        out = pd.DataFrame(rows)
        out["share_of_level"] = out["response"] / float(np.mean(np.abs(base)))
        out = out.reindex(out["response"].abs().sort_values(ascending=False, na_position="last").index).reset_index(drop=True)
        out["p_placebo"] = np.nan
        rng = np.random.default_rng(10_007 + int(self.opt["seed"]))
        if placebo:
            m = max(2, n // 10)
            for i in range(min(top, len(out))):
                c, hits = out.loc[i, "driver"], 0
                if not np.isfinite(out.loc[i, "response"]):
                    continue
                sign = 1 if out.loc[i, "shock"] == "up" else -1
                for _ in range(int(placebo)):
                    k = int(rng.integers(m, n - m + 1))
                    f = X.copy()
                    f.iloc[:n, f.columns.get_loc(c)] = np.roll(X[c].iloc[:n].to_numpy(), k)
                    hits += abs(float(np.mean(run(shocked(f, c, sign)) - run(f)))) >= abs(out.loc[i, "response"])
                out.loc[i, "p_placebo"] = (1 + hits) / (int(placebo) + 1)
        out["reading"] = np.where(out["response"].isna(), "no test: the given path sits at the edge of the history",
                                  np.where(out["p_placebo"].isna(), "not tested",
                                           np.where(out["p_placebo"] <= 0.05, "moves the forecast", "within the placebo band")))
        out.attrs.update(model=model, shock_sd=shock_sd, placebo=int(placebo))
        return out

    def band_coverage(self, rule: str | None = None) -> float | None:
        """How often the 80% band holds when it can fail: each origin's actuals against a band made from the other
        origins' errors of the shipped forecast, by horizon block. forecast() makes its band from every origin's
        errors, so that band cannot be checked against them. None with fewer than 4 origins."""
        v = self.verdict(rule)
        err = self.actual - self._shipped_path(self.preds, v)
        k = len(self.origins)
        if k < 4:
            return None
        inside = total = 0
        for i in range(k):
            others = np.arange(k) != i
            for a, b in self.blocks.values():
                e = err[others][:, a:b].ravel()
                e, x = e[~np.isnan(e)], err[i, a:b]
                x = x[~np.isnan(x)]
                if len(e) < 8 or not len(x):
                    continue
                inside += int(np.sum((x >= np.quantile(e, 0.1)) & (x <= np.quantile(e, 0.9))))
                total += len(x)
        return inside / total if total else None

    # -- where it is weak, and what to do --------------------------------------
    def by_origin(self, rule: str | None = None) -> pd.DataFrame:
        """MASE at each backtest origin: the forecast the rule ships, the best Kumo model and the best simple one."""
        v = self.verdict(rule)
        back = self._shipped_path(self.preds, v)
        out = pd.DataFrame({"history": self.origins,
                            "shipped": np.abs(back - self.actual).mean(1) / self.scale,
                            "simple": self.per_origin(v["default"])})
        if self.labels is not None:
            out.insert(1, "last_period", [self.labels[o - 1] for o in self.origins])
        if v.get("model"):
            out["model"] = self.per_origin(v["model"])
        return out

    def next_steps(self, rule: str | None = None) -> list[str]:
        """What the numbers of this backtest say to do next (each line is computed, none is general advice)."""
        v, t = self.verdict(rule), self.table().set_index("forecast")
        labs = list(self.blocks)
        out = []
        key = v["model"] if v["ship"] == "model" else v["default"]
        sc = self.shipped_scores(rule)                       # the average's own scores when the average ships
        what = AVERAGE if v["ship"] == "blend" else LABEL.get(key, key)
        first, last = sc[f"mase_{labs[0]}"], sc[f"mase_{labs[-1]}"]
        mp = [sc[f"mape_{b}"] for b in labs]
        if all(x is not None and x == x for x in mp):
            out.append("Expect an error of about " + ", ".join(f"{x:.0f}% at steps {b}" for x, b in zip(mp, labs))
                       + f" (MAPE of {what} over {len(self.origins)} origins)"
                       + (f"; it grows with the horizon (MASE {first:.2f} to {last:.2f})" if last > 1.25 * first else "") + ".")
        if v["ship"] == "blend":
            w = self.without_the_pick(rule)
            if sc["mase"] > v["default_mase"] or (w is not None and w["shipped"] > w["simple"]):
                d = LABEL.get(v["default"], v["default"])
                out.append(f"On this backtest {AVERAGE} is no better than {d} alone ({sc['mase']:.2f} against {v['default_mase']:.2f}"
                           + (f"; without the pick {w['shipped']:.2f} against {w['simple']:.2f}" if w else "")
                           + f"): the rule averages because the gap is within 2 standard errors. forecast(\"gate\") ships {d} "
                           "alone, the choice when a miss costs more than a gain.")
        if v.get("model") and v["ship"] != "model" and len(labs) > 1:
            m, d = v["model"], v["default"]
            wins = [b for b in labs if t.loc[m, f"mase_{b}"] < 0.9 * t.loc[d, f"mase_{b}"]]
            if wins and len(wins) < len(labs):
                gaps = ", ".join("{:.2f} against {:.2f}".format(t.loc[m, "mase_" + b], t.loc[d, "mase_" + b]) for b in wins)
                out.append(f"{LABEL.get(m, m)} is ahead of {LABEL.get(d, d)} only at steps {', '.join(wins)} ({gaps}): "
                           "not enough to ship it, but that is where its drivers carry information.")
        bo = self.by_origin(rule)
        med = float(np.median(bo["shipped"]))
        bad = bo[bo["shipped"] > max(1.5 * med, med + 0.3)]
        if len(bad):
            where = ", ".join(str(r.get("last_period", r["history"])) for r in bad.to_dict("records"))
            out.append(f"The shipped forecast missed most from the origins ending {where} (MASE "
                       f"{', '.join(f'{x:.2f}' for x in bad['shipped'])} against a median of {med:.2f}): look at what happened "
                       f"in the {self.horizon} periods after each (a break, a one-off) before trusting a forecast made in a like state.")
        if t.loc["naive", "mase"] > 1.2 * min(t.loc["mean_1s", "mase"], t.loc["mean_2s", "mase"]):
            out.append(f"The last value is a poor anchor here (MASE {t.loc['naive', 'mase']:.2f} against "
                       f"{min(t.loc['mean_1s', 'mase'], t.loc['mean_2s', 'mase']):.2f} for a trailing mean): the series "
                       "reverts, so a target built on the change since the origin carries the origin's noise.")
        for m in [n for n in self.names if n in self.bands]:
            c = t.loc[m, "cover80"]
            if c == c and c < 0.7:
                out.append(f"{LABEL.get(m, m)}'s own 80% band held {c:.0%} of the backtest actuals: quote the band in "
                           "forecast() (made from backtest errors), not the model's quantiles.")
        if len(self.origins) < 6:
            out.append(f"Only {len(self.origins)} backtest origins fit this history: a model has little room to show a win"
                       + (f", and {AVERAGE} rests on as few (forecast(\"gate\") ships the simple forecast alone)"
                          if v["ship"] == "blend" else "")
                       + ". More history (all of it, if it was cut), a shorter horizon or step= gives more.")
        return out

    # -- text ---------------------------------------------------------------
    def summary(self, rule: str | None = None) -> str:
        t, v = self.table(), self.verdict(rule)
        labs = list(self.blocks)
        f = lambda x, d=2: "  n/a" if x is None or (isinstance(x, float) and np.isnan(x)) else f"{x:.{d}f}"   # noqa: E731
        L = [f"Backtest: {len(self.y)} periods of history, {self.horizon} steps ahead, {len(self.origins)} rolling origins "
             f"(history of {self.origins[0]} to {self.origins[-1]} periods), season {self.season}. Each forecast used only "
             "values known at its origin plus the drivers' actual later values.",
             "MASE: mean absolute error over the history's mean absolute one-season change at each origin; under 1 beats "
             "that naive change. MAPE in percent" + ("" if not t["mape_left_out"].max() else
                                                     f", over the actuals where a percentage means something: {int(t['mape_left_out'].max())} of "
                                                     f"{self.actual.size} were zero, of the other sign or near zero and are left out (wMAPE has them)") + ".",
             "", f"{'forecast':40s} {'MASE':>6s} " + " ".join(f"{'h' + b:>7s}" for b in labs) + f" {'MAPE':>6s} "
             + " ".join(f"{'h' + b:>7s}" for b in labs) + f" {'wMAPE':>6s} {'80% band':>9s} {'origins':>7s}"]
        rows = t.to_dict("records")
        if v["ship"] == "blend":                             # what ships is none of the rows above: score it too
            rows.append({**self.shipped_scores(rule), "forecast": AVERAGE})
        for r in rows:
            L.append(f"{LABEL.get(r['forecast'], r['forecast'])[:40]:40s} {f(r['mase']):>6s} "
                     + " ".join(f"{f(r[f'mase_{b}']):>7s}" for b in labs) + f" {f(r['mape'], 0):>6s} "
                     + " ".join(f"{f(r[f'mape_{b}'], 0):>7s}" for b in labs) + f" {f(r['wmape'], 0):>6s} "
                     + f"{(f(100 * r['cover80'], 0) + '%') if r.get('cover80') == r.get('cover80') and r.get('cover80') is not None else '':>9s} "
                     + f"{r['origins']:>7d}")
        L += ["", "Verdict: " + v["why"] + "."]
        if v.get("se") is not None:
            L.append("That verdict is the standard: state it with what you ship. A model or a blend of your own is one more "
                     "candidate: pass it in extra= and rerun, so the same bar judges it. A mix made after this table was "
                     "never held to it.")
        key = v["model"] if v["ship"] == "model" else v["default"]
        own = self.by_origin(rule)["shipped"].to_numpy(float)
        worst = int(np.nanargmax(own))
        L.append(f"Weakest origin for {AVERAGE if v['ship'] == 'blend' else LABEL.get(key, key)}: history of {self.origins[worst]} periods"
                 + (f" (ending {self.labels[self.origins[worst] - 1]})" if self.labels is not None else "")
                 + f", MASE {own[worst]:.2f}; best {np.nanmin(own):.2f}.")
        if v.get("se") is not None and v["counted"] < len(self.origins) - 1e-9:
            span = "a season" if self.season <= self.horizon else "the horizon"
            L.append(f"The {len(self.origins)} origins are closer than {span} apart, so neighbours are scored on nearly the "
                     f"same periods: the standard error in the verdict counts them as {v['counted']:.1f} (each adds the share "
                     f"of {span} since the one before it). More origins this close sharpen the scores, not the bar.")
        w = self.without_the_pick(rule)
        if w:
            L.append(f"Without the pick: {w['candidates']} forecasts were compared on these {w['origins']} origins, so the table "
                     f"flatters the ones picked. With the pick made on the other {w['origins'] - 1} origins and scored on the one left "
                     f"out, what ships scores {w['shipped']:.2f} MASE and its simple forecast {w['simple']:.2f} (in the table "
                     f"{self.shipped_scores(rule)['mase']:.2f} and {v['default_mase']:.2f}).")
        cover = self.band_coverage(rule)
        if cover is not None:
            L.append(f"The 80% band in forecast() is made from the backtest errors of what ships, by horizon block. Made without "
                     f"each origin in turn, it held {cover:.0%} of that origin's actuals"
                     + (": too narrow, say so or widen it." if cover < 0.7 else "."))
        far = [c for c, far_rows in self.range_rows.items() if any(far_rows)]
        if far:
            L.append("Scenario beyond the history: " + "; ".join(
                f"{c} in step{'s' if sum(self.range_rows[c]) > 1 else ''} {', '.join(str(k + 1) for k, b in enumerate(self.range_rows[c]) if b)}"
                for c in far) + f" (more than {G.RANGE_SD:g} SD past the range seen). Kumo Tabular's response fades there; "
                "treat those steps as outside the evidence.")
        for note in self.notes:
            L.append("Note: " + note)
        steps = self.next_steps(rule)
        if steps:
            L += ["", "What the backtest says to do:"] + [f"- {s}" for s in steps]
        return "\n".join(L)

    def to_dict(self) -> dict:
        """Everything behind the summary, for a file: origins, every forecast at every origin, actuals, scores."""
        def c(a):                                         # lists with None for a missing value: valid JSON
            return None if a is None else [None if isinstance(x, float) and x != x else x
                                           for x in np.asarray(a, float).round(6).ravel().tolist()] if np.ndim(a) < 2 else [c(r) for r in a]
        clean = lambda rec: {k: (None if isinstance(v, float) and v != v else v) for k, v in rec.items()}   # noqa: E731
        return {"horizon": self.horizon, "season": self.season, "origins": list(self.origins), "scale": c(self.scale),
                "actual": c(self.actual), "preds": {n: c(p) for n, p in self.preds.items()},
                "final": None if self.final is None else {n: c(p) for n, p in self.final.items()},
                "table": [clean(r) for r in self.table().to_dict("records")], "verdict": self.verdict(),
                "shipped": clean(self.shipped_scores()), "without_the_pick": self.without_the_pick(),
                "band_coverage": self.band_coverage(),
                "notes": list(self.notes)}


def backtest(y, X=None, *, horizon: int, season: int, models=None, extra=None, period=None, origins=None,
             step: int | None = None, max_origins: int = 8, min_history: int | None = None, device: str = "cpu",
             seed: int = 0, size: str = "large", num_estimators: int = 1, rule: str = "gate_blend", labels=None) -> Backtest:
    """y: the history in time order. X: the drivers, one row per period of y and then `horizon` more rows with
    their given values (a frame; None for no drivers). season: periods per year (4, 12, 52; 1 for none).
    models: any of chronos2_cov, tabular_level, tabular_change, chronos2 (default: the first three with drivers,
    chronos2 without). extra: {name: f(y_hist, X_hist, X_future) -> the forecast} for a model of your own, scored
    on the same origins. period: the position in the season of every row of X (default: the row number modulo
    season, right when no period is missing). labels: a label per history row, used in the summary."""
    opt = dict(device=device, seed=seed, size=size, num_estimators=num_estimators)
    if rule not in RULES:
        raise ValueError(f"rule must be one of {RULES}, got {rule!r}")
    idx = y.index if isinstance(y, pd.Series) else None
    y = np.asarray(y, float).ravel()
    n, h, s = len(y), int(horizon), max(1, int(season))
    if np.isnan(y).any():
        raise ValueError(f"y has {int(np.isnan(y).sum())} missing values: fill them or start the history after them")
    future = None
    if X is not None:
        X = pd.DataFrame(X).reset_index(drop=True)
        X.columns = [str(c) for c in X.columns]
        dup = sorted({c for c in X.columns if list(X.columns).count(c) > 1})
        taken = [c for c in X.columns if c in RESERVED or c.endswith("_at_origin")]
        if dup or taken:
            raise ValueError((f"driver names repeat: {dup}. " if dup else "") + (
                f"rename {taken}: the Kumo Tabular layouts add columns named {list(RESERVED)} and <driver>_at_origin" if taken else ""))
        if len(X) not in (n, n + h):
            raise ValueError(f"X has {len(X)} rows: pass {n} (the history) or {n + h} (the history, then the {h} given rows)")
        gaps = {c: int(k) for c, k in X.isna().sum().items() if k}
        if gaps:
            first = {c: int(X[c].first_valid_index() or 0) for c in gaps}
            raise ValueError(f"drivers with missing values {gaps} (first complete row {first}): drop the column, start "
                             "the history where it begins, or fill it; nothing is filled for you")
        if not all(pd.api.types.is_numeric_dtype(X[c]) for c in X.columns):
            raise ValueError("X must be numeric: " + ", ".join(c for c in X.columns if not pd.api.types.is_numeric_dtype(X[c])))
        X = X.astype(float)                             # an integer column (a day count) must take a shocked value
        future = len(X) == n + h
    models = list(models) if models is not None else (list(MODELS) if X is not None else ["chronos2"])
    unknown = [m for m in models if m not in _RUN]
    if unknown:
        raise ValueError(f"unknown models {unknown}; choose from {sorted(_RUN)} or pass extra={{name: function}}")
    if X is None and any(m != "chronos2" for m in models):
        raise ValueError("without drivers only 'chronos2' runs; pass X or models=['chronos2']")
    rows = n + h if X is None else len(X)
    period = (np.arange(rows) % s) if period is None else np.asarray(period)
    if len(period) == n and rows > n:                  # given for the history alone: its cycle continues over the given rows
        if s > 1 and any(period[i] != period[i - s] for i in range(s, n)):
            raise ValueError(f"period was given for the {n} history rows and does not repeat every {s} rows: pass one value "
                             f"per row of X ({rows}: the history, then the given rows)")
        period = np.concatenate([period, [period[n - s + k % s] for k in range(rows - n)]])
    if len(period) < rows:
        raise ValueError(f"period has {len(period)} values; give one per row of X ({rows}: the history, then the given rows)")
    period = np.asarray([str(p) for p in period])[:rows]
    step = int(step or s)
    min_history = int(min_history or max(3 * s, 24))
    if origins is None:
        origins = [o for o in (n - h - k * step for k in range(max_origins)) if o >= min_history]
    origins = sorted(int(o) for o in origins)
    if not origins or origins[-1] + h > n:
        raise ValueError(f"no backtest origin fits: {n} periods of history, {h} steps ahead, at least {min_history} periods "
                         f"before the first origin, so {min_history + h} at the least. Give more history, shorten the "
                         "horizon, or pass min_history= or origins=")
    if origins[0] < max(2 * s, 8):
        raise ValueError(f"origin {origins[0]}: an origin is the number of history periods before it and needs at least "
                         f"{max(2 * s, 8)} (two seasons, 8 at the least)")
    if labels is not None and len(labels) != n:
        raise ValueError(f"labels has {len(labels)} entries, the history has {n} periods")
    names = list(SIMPLE) + models + list(extra or {})
    kind = {**{k: "simple" for k in SIMPLE}, **{m: "kumo" for m in models}, **{k: "extra" for k in (extra or {})}}
    R = len(origins)
    preds = {k: np.full((R, h), np.nan) for k in names}
    bands = {m: (np.full((R, h), np.nan), np.full((R, h), np.nan)) for m in models}
    actual, scale, notes = np.empty((R, h)), np.empty(R), []

    def run_all(o, i=None):
        out = dict(simple_forecasts(y[:o], h, s))
        for m in models:
            try:
                med, lo, hi = _RUN[m](y, X, period, o, h, s, opt)
                out[m] = np.asarray(med, float)
                if i is not None:
                    bands[m][0][i], bands[m][1][i] = lo, hi
            except Exception as error:  # noqa: BLE001  (a model that cannot run at an origin is left out, and said)
                notes.append(f"{LABEL.get(m, m)} did not run with {o} periods of history: {type(error).__name__}: {str(error)[:140]}")
        for k, fn in (extra or {}).items():
            p = np.asarray(fn(y[:o], None if X is None else X.iloc[:o], None if X is None else X.iloc[o:o + h]), float).ravel()
            if len(p) != h:
                raise ValueError(f"extra[{k!r}] returned {len(p)} values with {o} periods of history; it must return {h}, one per step")
            out[k] = p
        return out
    for i, o in enumerate(origins):
        actual[i], scale[i] = y[o:o + h], mase_scale(y[:o], s)
        if not scale[i] > 0:
            raise ValueError(f"the history does not change from one season to the next before origin {o}: MASE has no scale")
        for k, p in run_all(o, i).items():
            preds[k][i] = p
    final, range_rows = None, {}
    if future or X is None:
        final = run_all(n)
        if X is not None:
            res = G.feature_range(X.iloc[:n], X.iloc[n:])
            for c in res["detail"]:
                v, lo, hi, sd = X[c].iloc[n:].to_numpy(float), X[c].iloc[:n].min(), X[c].iloc[:n].max(), X[c].iloc[:n].std()
                far = (np.maximum(np.maximum(v - hi, lo - v), 0) / sd > G.RANGE_SD) if sd > 0 else (v > hi) | (v < lo)
                if far.any():
                    range_rows[c] = [bool(b) for b in far]
    width = s if 1 < s < h else (-(-h // 3) if h >= 6 else h)      # a season per block, or thirds of a short horizon
    blocks = {}
    for i in range(0, h, width):
        j = min(h, i + width)
        blocks[f"{i + 1}-{j}" if j - i > 1 else f"{j}"] = (i, j)
    med = float(np.median(np.abs(y)))
    if labels is None and idx is not None and not isinstance(idx, pd.RangeIndex):
        labels = list(idx)
    return Backtest(y=y, X=X, horizon=h, season=s, step=step, origins=origins, names=names, kind=kind, preds=preds,
                    bands={m: b for m, b in bands.items() if not np.isnan(b[0]).all()}, actual=actual, scale=scale,
                    final=final, blocks=blocks, range_rows=range_rows, notes=notes, period=period, opt=opt,
                    rule=rule, mape_floor=0.05 * med if med > 0 else None, index=None,
                    labels=None if labels is None else list(labels))
