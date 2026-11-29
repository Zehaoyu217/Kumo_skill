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
    ok = task != "classification" or generator is not None
    return _r("seeded", ok, "classification call without a seeded torch.Generator: class column order "
              "and probabilities change between runs", "api-class-order")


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
    ok = bool(baseline) and (rows_sha is None or rows_sha == baseline_rows_sha)
    why = "no baseline score" if not baseline else "baseline scored on different rows"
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


ALL = ["forecast_history", "forecast_future_covariates", "retrieval_inactive", "seeded", "prob_by_label",
       "undated_table_columns", "level_target", "baseline_present", "scenario_sign", "explain_egress",
       "pql_syntax"]
