"""One guard per trap. Each takes the inputs or outputs of a call and returns
{"ok": bool, "guard": name, "message": str, "claim": claim id or None}.

The wrappers in tabular.py, forecast.py and relational.py call these and raise GuardError on a
failed guard unless the caller names the guard in allow=[...] (or {name: reason}); every override
is appended to the override log ($KUMO_GUARD_LOG, default ./kumo_guard_overrides.jsonl).
"""
from __future__ import annotations

import datetime as dt
import json
import os
from collections.abc import Mapping

FORECAST_MIN_HISTORY = 512      # sdm.models.KumoForecast refuses fewer rows (route-forecast-512)
FORECAST_NATIVE_HORIZON = 72    # retrieval needs 512 + max(72, horizon) rows (fc-darr)
LEVEL_OUTSIDE_SHARE = 0.05      # level_target fires above this share of out-of-range rows
RANGE_SD = 1.0                  # a query value more than this many context SDs past the range is "far"
RANGE_FAR_SHARE = 0.01          # feature_range fires when more than this share of the query rows is far on a feature
ORDER_AUTOCORR = 0.5            # row_order fires when a column's lag-1 autocorrelation in row order reaches this
_DEFAULT_LOG = os.path.abspath("kumo_guard_overrides.jsonl")   # fixed at import: a later chdir does not split the log


class GuardError(RuntimeError):
    def __init__(self, result: dict):
        super().__init__(f"[{result['guard']}] {result['message']} (claim: {result['claim']}). "
                         f"Pass allow={{'{result['guard']}': '<reason>'}} to override; overrides are logged.")
        self.result = result


def _r(guard, ok, message, claim):
    return {"ok": bool(ok), "guard": guard, "message": message, "claim": claim}


# ---------------------------------------------------------------- forecasting
def forecast_history(n_rows: int):
    return _r("forecast_history", n_rows >= FORECAST_MIN_HISTORY,
              f"Kumo Forecast needs at least {FORECAST_MIN_HISTORY} context rows, got {n_rows}; "
              "route to Kumo Tabular or Chronos-2", "route-forecast-512")


def forecast_nan(y_hist):
    """Kumo Forecast's recipe replaces missing values by 0 in raw units before it scales the series."""
    import numpy as np
    y = np.asarray(y_hist, float).reshape(len(y_hist), -1)
    n = int(np.isnan(y[-FORECAST_MIN_HISTORY:]).sum())
    return _r("forecast_nan", n == 0,
              f"{n} missing values in the last {FORECAST_MIN_HISTORY} history rows: Kumo Forecast fills them with 0 in "
              "raw units (one missing value moved a 13-week forecast by 4 to 7 percent of the level); fill or "
              "interpolate them first", "fc-nan-zero")


def forecast_future_covariates(n_query_columns: int):
    return _r("forecast_future_covariates", n_query_columns == 0,
              f"x_query has {n_query_columns} columns: Kumo Forecast drops future covariates with a warning, "
              "so a scenario path has no effect; use Chronos-2 or Kumo Tabular", "route-forecast-nofuture")


def retrieval_inactive(alpha: float, n_history: int, horizon: int):
    need = FORECAST_MIN_HISTORY + max(FORECAST_NATIVE_HORIZON, horizon)
    ok = alpha >= 1.0 or n_history >= need
    return _r("retrieval_inactive", ok,
              f"alpha={alpha} asks for retrieval, but it is silently off below {need} history rows "
              f"(have {n_history})", "fc-darr")


# ---------------------------------------------------------------- classification
def seeded(generator, task: str = "classification"):
    ok = generator is not None
    if task == "classification":
        return _r("seeded", ok, "classification call without a seeded torch.Generator: class column order "
                  "and probabilities change between runs", "api-class-order")
    return _r("seeded", ok, "regression call without a seed: the column shuffle, sign flips and transforms are "
              "drawn at random, so the run cannot be repeated (single-row medians moved by up to 14 percent of "
              "the RMSE across seeds)", "tab-seed-moves-rows")


def prob_by_label(key, columns):
    ok = isinstance(key, str) and key in [str(c) for c in columns]
    return _r("prob_by_label", ok,
              f"probability read with {key!r}; columns {list(columns)} come back in unstable order, "
              "select the class by its label string", "api-class-order")


# ---------------------------------------------------------------- leakage
def undated_table_columns(features: Mapping[str, str], tables: Mapping[str, Mapping],
                          allow_columns: Mapping[str, str] | None = None):
    """features: {feature column: source table}; tables: {name: {"time_column": str|None,
    "primary_key": str, "keys": [foreign keys]}}. Fires for non-key columns of an undated table
    unless the column is in allow_columns with a reason (static at onboarding, for example)."""
    allow_columns = allow_columns or {}
    bad = []
    for col, table in features.items():
        bare = col.split(".", 1)[1] if col.startswith(f"{table}.") else col
        meta = tables.get(table, {})
        keys = {meta.get("primary_key"), *meta.get("keys", [])}
        allowed = bare in allow_columns or f"{table}.{bare}" in allow_columns
        if meta.get("time_column") is None and bare not in keys and not allowed:
            bad.append(f"{table}.{bare}")
    return _r("undated_table_columns", not bad,
              f"columns from tables with no time column are visible in full at every anchor and can "
              f"leak the future: {', '.join(bad)}. Give the table a time column, drop the column, or "
              "allow it with a reason", "leak-static-table")


def feature_range(context, query, features=None, max_sd: float = RANGE_SD, max_share: float = RANGE_FAR_SHARE):
    """context, query: frames (or anything pandas can frame). For each numeric feature, how far the query
    values lie beyond the context's [min, max], in context standard deviations. A row more than max_sd SDs
    beyond it is "far": Kumo Tabular standardises with the context's mean and SD and compresses values far
    from it, so its response fades there (97 percent of a true effect is left 1 SD past the maximum, 66
    percent at 2 SD, 31 percent at 4 SD). Fails when more than max_share of the query rows are far on a
    feature: any far row in a query of under 100 rows (a forecast, a scenario), more than 1 percent of a
    large batch. Rows within max_sd of the range, and far rows under that share, pass and are named in the
    message; result["detail"] has, per column, the rows outside, the far rows and the largest excess."""
    import numpy as np
    import pandas as pd
    ctx, qry = pd.DataFrame(context), pd.DataFrame(query)
    cols = [c for c in (features or ctx.columns) if c in qry and pd.api.types.is_numeric_dtype(ctx[c])
            and not pd.api.types.is_bool_dtype(ctx[c])]
    bad, near, detail = [], [], {}
    for c in cols:
        v, w = pd.to_numeric(ctx[c], errors="coerce"), pd.to_numeric(qry[c], errors="coerce")
        lo, hi, sd = v.min(), v.max(), v.std()
        if not np.isfinite(lo) or not len(w):
            continue
        tol = 1e-9 * max(1.0, abs(hi - lo))
        gap = np.maximum(np.maximum(w - hi, lo - w), 0.0).fillna(0.0)
        outside = gap > tol
        if not outside.any():
            continue
        flat = not (np.isfinite(sd) and sd > 0)          # a constant context column: any other value is unseen
        excess = gap.where(~outside, np.inf) if flat else gap / sd
        far = excess > max_sd
        detail[c] = {"rows_outside": int(outside.sum()), "rows_far": int(far.sum()),
                     "max_excess_sd": None if flat else float(excess.max()), "context": [float(lo), float(hi)]}
        text = f"{c} up to {excess.max():.1f} SD past (context {lo:.4g} to {hi:.4g})"
        if flat:
            bad.append(f"{c}: {int(far.sum())} of {len(w)} rows differ from the context, where it is constant at {lo:.4g}")
        elif far.sum() > max_share * len(w):
            bad.append(f"{c}: {int(far.sum())} of {len(w)} rows, up to {excess.max():.1f} SD past (context {lo:.4g} to {hi:.4g})")
        elif far.any():
            near.append(f"{c}: {int(far.sum())} of {len(w)} rows more than {max_sd:g} SD past, up to {excess.max():.1f} SD "
                        f"(understated there; under {max_share:.0%} of the rows, so not stopped)")
        else:
            near.append(text)
    if bad:
        msg = (f"query values more than {max_sd:g} SD beyond the context range: {'; '.join(bad)}. The model's response "
               "fades beyond the context (66 percent of a true effect 2 SD past the maximum, 31 percent at 4 SD), so "
               "these predictions and effects are understated: add context rows that cover them, or treat them as out "
               "of scope")
    else:
        msg = "query inside the context range" + (f", or close to it: {'; '.join(near)}" if near else "")
    out = _r("feature_range", not bad, msg, "tab-range-cap")
    out["detail"] = detail
    return out


def row_order(context, time=None, min_rows: int = 20, level: float = ORDER_AUTOCORR):
    """Do the rows look time-ordered while the caller treats them as exchangeable? time: what the caller passed
    (None = nothing said). Fires when time is None and some numeric column has a lag-1 autocorrelation of at
    least `level` in row order: in a shuffled table of 50 rows or more none comes near it, in a series or a
    sorted panel a slow column carries over from one row to the next. Shuffled folds on such rows score a
    held-out row from its neighbours in time: on a real quarterly table the report then claimed a win over its
    baselines at every origin and read half the error of time-ordered folds (K1-49). tools/report.py records
    this guard's result and says so on the page; it does not refuse the rows."""
    import numpy as np
    import pandas as pd
    df = pd.DataFrame(context)
    if time is not None or len(df) < min_rows:
        return _r("row_order", True, "time order given, or too few rows to tell", "rep-real-order-guard-fires")
    rs = {}
    for c in df.columns:
        v = pd.to_numeric(df[c], errors="coerce") if pd.api.types.is_numeric_dtype(df[c]) else None
        if v is None or pd.api.types.is_bool_dtype(df[c]) or v.nunique(dropna=True) < 8:
            continue
        a = v.to_numpy(float)
        ok = np.isfinite(a[1:]) & np.isfinite(a[:-1])
        if ok.sum() >= min_rows - 1 and np.std(a[1:][ok]) > 0 and np.std(a[:-1][ok]) > 0:
            rs[str(c)] = abs(float(np.corrcoef(a[1:][ok], a[:-1][ok])[0, 1]))
    top = max(rs, key=rs.get) if rs else None
    score = rs[top] if top else 0.0
    out = _r("row_order", score < level,
             f"the rows look time-ordered (lag-1 autocorrelation in row order {score:.2f} for {top}; "
             f"{sum(v >= level for v in rs.values())} of {len(rs)} numeric columns at {level:g} or more) and no time order "
             "was given: shuffled folds score each held-out row from its neighbours in time. Pass time= (a column, or "
             "an array aligned with the rows) for time-ordered folds, or time=False if the row order means nothing",
             "rep-real-order-guard-fires")
    out["detail"] = {k: round(v, 3) for k, v in rs.items()}
    return out


def level_target(y_context, y_reference):
    """y_reference: known query targets in a backtest, or the latest observed values."""
    import numpy as np
    yc = np.asarray(y_context, float)
    yr = np.asarray(y_reference, float)
    lo, hi = np.nanmin(yc), np.nanmax(yc)
    share = float(np.mean((yr < lo) | (yr > hi))) if yr.size else 0.0
    return _r("level_target", share <= LEVEL_OUTSIDE_SHARE,
              f"{share:.0%} of the reference targets fall outside the context range [{lo:.4g}, {hi:.4g}]: "
              "predict a growth or ratio target and map it back", "tab-growth-not-level")


# ---------------------------------------------------------------- process rules
def baseline_present(score: dict | None, baseline: dict | None, rows_sha: str | None = None,
                     baseline_rows_sha: str | None = None):
    ok = bool(baseline) and rows_sha is not None and rows_sha == baseline_rows_sha
    why = ("no baseline score" if not baseline else
           "no row fingerprints (pass rows_sha and baseline_rows_sha from tabular.frame_sha)" if rows_sha is None
           or baseline_rows_sha is None else "baseline scored on different rows")
    return _r("baseline_present", ok, f"{why}: report a Kumo score only next to a baseline on the same rows",
              None)


def scenario_sign(context_sha: str, passed_sign_checks: set):
    return _r("scenario_sign", context_sha in passed_sign_checks,
              "no passing sign check on this context: shock one driver with a known direction "
              "(tabular.sign_check) before quoting a scenario number", "tab-sensitivity-sign")


def explain_egress(explain, env: Mapping[str, str] | None = None):
    env = os.environ if env is None else env
    key_set = bool(env.get("KUMO_RELATIONAL_EXPLAIN_LLM_API_KEY"))
    skip = isinstance(explain, Mapping) and bool(explain.get("skip_summary"))
    ok = not explain or skip or not key_set
    return _r("explain_egress", ok,
              "explain requested without skip_summary while KUMO_RELATIONAL_EXPLAIN_LLM_API_KEY is set: "
              "the client would post predictions and subgraph values to an external LLM endpoint. "
              "Pass explain=dict(skip_summary=True)", None)


def pql_syntax(query: str):
    try:
        from kumo_relational_engine.pql.parser import PQLParser
        PQLParser().to_parsed_predictive_query(query)
        ok, msg = True, "parses"
    except ImportError as error:
        ok, msg = False, f"PQL parser unavailable: {error}"
    except Exception as error:  # the parser raises ValueError on bad syntax
        ok, msg = False, f"does not parse: {str(error)[:200]}"
    return _r("pql_syntax", ok, f"query {msg}; grammar only, names are not resolved offline", "api-pql-grammar")


# ---------------------------------------------------------------- enforcement
RECENT: list = []                # every guard result enforced in this process (a Fit keeps its own slice)


def enforce(result: dict, allow=None):
    """Raise GuardError on a failed guard unless allowed; log every override."""
    RECENT.append(result)
    del RECENT[:-500]
    if result["ok"]:
        return result
    allow = allow or []
    names = allow.keys() if isinstance(allow, Mapping) else allow
    if result["guard"] not in names:
        raise GuardError(result)
    reason = allow.get(result["guard"]) if isinstance(allow, Mapping) else None
    entry = {"time": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"), **result,
             "reason": reason}
    result["overridden"], result["reason"] = True, reason
    path = os.environ.get("KUMO_GUARD_LOG") or _DEFAULT_LOG
    try:
        with open(path, "a") as f:
            f.write(json.dumps(entry, default=str) + "\n")
    except OSError as error:                         # a read-only folder must not turn an override into a crash
        import sys
        result["log_error"] = f"{type(error).__name__}: {error}"
        print(f"guard override not logged to {path} ({error}); set KUMO_GUARD_LOG to a writable file", file=sys.stderr)
    return result


ALL = ["forecast_history", "forecast_nan", "forecast_future_covariates", "retrieval_inactive", "seeded",
       "prob_by_label", "undated_table_columns", "feature_range", "row_order", "level_target", "baseline_present",
       "scenario_sign", "explain_egress", "pql_syntax"]
