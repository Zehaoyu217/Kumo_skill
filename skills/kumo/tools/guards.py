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
RANGE_OUTSIDE_SHARE = 0.25      # feature_range fires when more query rows than this sit outside the context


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


def feature_range(context, query, features=None, max_share: float = RANGE_OUTSIDE_SHARE):
    """context, query: frames (or anything pandas can frame). For each numeric feature, the share of query
    rows outside the context's [min, max]: Kumo Tabular standardises with the context's mean and SD and
    log-compresses values past about 4 SD, so its response flattens beyond the context."""
    import numpy as np
    import pandas as pd
    ctx, qry = pd.DataFrame(context), pd.DataFrame(query)
    cols = [c for c in (features or ctx.columns) if c in qry and pd.api.types.is_numeric_dtype(ctx[c])
            and not pd.api.types.is_bool_dtype(ctx[c])]
    bad = []
    for c in cols:
        v, w = pd.to_numeric(ctx[c], errors="coerce"), pd.to_numeric(qry[c], errors="coerce")
        lo, hi = v.min(), v.max()
        if not np.isfinite(lo) or not len(w):
            continue
        tol = 1e-9 * max(1.0, abs(hi - lo))
        share = float(((w < lo - tol) | (w > hi + tol)).mean())
        if share > max_share:
            bad.append(f"{c} {share:.0%} (context {lo:.4g} to {hi:.4g})")
    return _r("feature_range", not bad,
              f"query rows outside the context range: {'; '.join(bad)}. The model's response fades beyond the "
              "context (66 percent of a true effect 2 SD past the maximum, 31 percent at 4 SD), so these "
              "predictions and effects are understated: add context rows that cover them, or treat them as out "
              "of scope", "tab-range-cap")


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
    with open(os.environ.get("KUMO_GUARD_LOG", "kumo_guard_overrides.jsonl"), "a") as f:
        f.write(json.dumps(entry) + "\n")
    return result


ALL = ["forecast_history", "forecast_nan", "forecast_future_covariates", "retrieval_inactive", "seeded",
       "prob_by_label", "undated_table_columns", "feature_range", "level_target", "baseline_present",
       "scenario_sign", "explain_egress", "pql_syntax"]
