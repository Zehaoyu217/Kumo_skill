"""Seed the knowledge base once: claim files from the brief's "Seed claims" table plus the claims
Phase 0 added, and one experiment spec per experiment with its pass rule written before the run.

python seed_kb.py            # creates missing files only; never overwrites (edit a spec by hand,
                             # its sha changes and the runner reruns it)

Check rule types read by promote.py (paired over cells, usually seeds):
  beats      {a, b, metric, direction: min|max}   mean paired diff beats 0 by > 2 standard errors
  within     {a, b, metric, tol}                   |mean(a) - mean(b)| <= tol
  greater    {a, b, metric, margin}                mean(a) - mean(b) > margin
  threshold  {arm, metric, op: ge|le|gt|lt|eq, value, agg: mean|all|min|max}
  all_true   {arm, metric}                          metric is true in every record of the arm
  record     {}                                     no pass rule: the claim stays untested, curve recorded
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent))
from kb import CLAIMS, EXPERIMENTS, REPO, dump_front  # noqa: E402

BRIEF = REPO / "KUMO-HANDOFF.md"
SEEDS10 = list(range(10))

NEW_CLAIMS = [  # found in Phase 0 on this machine; level = evidence for the statement
    ("cost-rss-platform", "Peak RSS on macOS arm64 differs from the chat's Linux figures by more than 25% "
     "on some bench rows, in both directions", "run", ["K0-03"]),
    ("lim-pred-size", "The relational engine caps prediction rows per call at 1,000 (200 for temporal link "
     "prediction) and evaluation rows at 2,000 (400)", "src", ["K0-05"]),
    ("lim-tabular-small-params", "Kumo Tabular small has 28.47M parameters (the brief says 27M)", "run", ["K0-05"]),
    ("api-seeded-order-unsorted", "A seeded generator fixes the class column order but does not sort it "
     "(['1','0'] here), so a seed alone does not make positional reads safe", "run", ["K0-04"]),
    ("cap-cards-current", "The capability cards and limits table regenerate from the installed wheels and "
     "match the files in reference/", "run", ["K0-05"]),
    ("ops-macos-install", "The pinned Kumo packages install and load real weights on macOS arm64 with "
     "Python 3.13, CPU only", "run", ["K0-01", "K1-00"]),
    ("api-to-class-indices", "sdm.evaluation.to_class_indices aligns probability columns with labels by "
     "class name", "doc", ["K1-00"]),
    ("ops-timesfm-licence", "TimesFM3 needs accept_license=True at construction", "src", ["K0-05"]),
]


def seed_claims():
    text = BRIEF.read_text()
    block = text.split("## Seed claims", 1)[1].split("## Experiments", 1)[0]
    rows = re.findall(r"^\| ([a-z][a-z0-9-]+) \| (.+?) \| (.+?) \| (.+?) \|$", block, re.M)
    made = 0
    items = [(i, s.strip(), lvl.strip(), [t.strip() for t in by.split(",")]) for i, s, lvl, by in rows
             if i != "ID"] + NEW_CLAIMS
    CLAIMS.mkdir(parents=True, exist_ok=True)
    for cid, statement, level, tested_by in items:
        p = CLAIMS / f"{cid}.md"
        if p.exists():
            continue
        origin = "brief seed table" if (cid, statement) in [(r[0], r[1].strip()) for r in rows] else "Phase 0"
        meta = {"id": cid, "status": "seed", "level": level, "tested_by": tested_by, "origin": origin}
        p.write_text(dump_front(meta, statement.replace("`", "") + "\n"))
        made += 1
    print(f"claims: {made} written, {len(items)} total")


def spec(id, phase, needs, question, checks, factors=None, arms=None, generator=None, **extra):
    s = {"id": id, "phase": phase, "needs": needs, "question": question}
    if generator:
        s["generator"] = generator
    s["factors"] = factors or {"seed": [0]}
    if arms:
        s["arms"] = arms
    s.update(extra)
    s["checks"] = checks
    return s


def C(claim, rule, on_pass="verified", on_fail="refuted"):
    return {"claim": claim, "rule": rule, "on_pass": on_pass, "on_fail": on_fail}


PANEL = {"name": "make_macro_panel", "n_lines": 12, "n_q": 100, "n_test_q": 16}
VENDORS = {"name": "make_vendor_tables", "n_vendors": 3000, "months": 48,
           "train_anchors": "2024-07-01..2025-10-01 quarterly", "test_anchor": "2026-04-01"}
WEEKLY = {"name": "make_weekly_series", "n_weeks": 700, "horizon": 13, "origins": "587 + 13k, k = 0..7"}
KUMO_PANEL = {"model": "KumoTabular", "task": "regression", "size": "large", "num_estimators": 8, "point": "q500"}

SPECS = [
    spec("K0-01", 0, [], "Does the reference check reproduce (8 contracts, part A baselines)?",
         [C("route-forecast-512", {"type": "all_true", "arm": "B4", "metric": "pass"}),
          C("route-forecast-nofuture", {"type": "all_true", "arm": "B5", "metric": "pass"}),
          C("route-forecast-point", {"type": "all_true", "arm": "B5", "metric": "pass"}),
          C("api-cache", {"type": "all_true", "arm": "B3", "metric": "pass"}),
          C("ops-macos-install", {"type": "all_true", "arm": "summary", "metric": "all_passed"})],
         arms={"summary": {}, "B1": {}, "B2": {}, "B3": {}, "B4": {}, "B5": {}, "B6": {}, "B7": {}, "C1": {}},
         pass_="all eight lines PASS and part A matches to 4 decimals (or keeps its ordering)"),
    spec("K0-02", 0, [], "Do the 8 reference queries parse and the 2 malformed ones fail?",
         [C("api-pql-grammar", {"type": "all_true", "arm": "parser", "metric": "all_expected"})],
         arms={"parser": {}}),
    spec("K0-03", 0, [], "One-core cost structure: estimators linear, large 3-7x small, RSS within 25%",
         [C("cost-linear-estimators", {"type": "all_true", "arm": "structure", "metric": "estimators_linear"}),
          C("cost-rss-platform", {"type": "all_true", "arm": "structure", "metric": "rss_outside_25pct_any"})],
         arms={"structure": {}}),
    spec("K0-04", 0, [], "Is the class column order unstable without a seed and constant with one?",
         [C("api-class-order", {"type": "all_true", "arm": "order", "metric": "unstable_unseeded_stable_seeded"}),
          C("api-seeded-order-unsorted", {"type": "all_true", "arm": "order", "metric": "seeded_not_sorted"})],
         factors={"weights": ["random", "pretrained"]}, arms={"order": {"unseeded": 20, "seeded": 10}}),
    spec("K0-05", 0, [], "Do the capability cards regenerate, and how do they differ from the brief?",
         [C("cap-cards-current", {"type": "all_true", "arm": "cards", "metric": "current"}),
          C("lim-pred-size", {"type": "all_true", "arm": "cards", "metric": "pred_size_1000_200"}),
          C("ops-timesfm-licence", {"type": "all_true", "arm": "cards", "metric": "timesfm_needs_licence"}),
          C("lim-tabular-small-params", {"type": "all_true", "arm": "cards", "metric": "small_params_28_47m"})],
         arms={"cards": {}},
         brief_limits={"context_by_mode": {"debug": 100, "fast": 1000, "normal": 5000, "best": 10000},
                       "fanout": {"debug": [16, 16, 4, 4, 1, 1], "fast": [32, 32, 8, 8, 4, 4],
                                  "normal": [64, 64, 8, 8, 4, 4], "best": [64, 64, 8, 8, 4, 4]},
                       "max_hops": 6, "max_tables": 15, "server_estimators": [1, 4], "request_mib": 30,
                       "steps": 200, "tabular_small_params_m": 27}),
    # ------------------------------------------------------------------ Phase 1
    spec("K1-00", 1, ["weights"], "Is the install sound? Nvidia quickstart numbers",
         [C("ops-macos-install", {"type": "all_true", "arm": "summary", "metric": "smoke_pass"}),
          C("api-to-class-indices", {"type": "all_true", "arm": "breast_cancer", "metric": "used_to_class_indices"})],
         arms={"breast_cancer": {"model": "KumoTabular", "task": "classification", "size": "small",
                                 "context_rows": 300, "num_estimators": 8, "seed": 0, "nvidia_accuracy": 0.974},
               "diabetes": {"model": "KumoTabular", "task": "regression", "size": "small", "context_rows": 300,
                            "seed": 0, "nvidia_mae": 41.23},
               "summary": {"accuracy_min": 0.96, "mae_rel_tol": 0.10}},
         stop_on_fail=True),
    spec("K1-01", 1, ["weights"], "Does pooled Kumo Tabular beat a linear baseline on the macro panel?",
         [C("tab-panel-vs-linear", {"type": "beats", "a": "kumo", "b": "ridge_linear", "metric": "rmse_y",
                                    "direction": "min"}, on_fail="refuted")],
         generator=PANEL, factors={"seed": SEEDS10},
         arms={"kumo": KUMO_PANEL, "ridge_linear": {"baseline": "ridge_linear"},
               "ridge_with_kink": {"baseline": "ridge_with_kink"}, "oracle": {"baseline": "oracle"}},
         primary="rmse_y"),
    spec("K1-02", 1, ["weights"], "Growth target or level target?",
         [C("tab-growth-not-level", {"type": "beats", "a": "growth", "b": "level", "metric": "rmse_y",
                                     "direction": "min"})],
         generator=PANEL, factors={"seed": SEEDS10},
         arms={"growth": {**KUMO_PANEL, "target": "y"},
               "level": {**KUMO_PANEL, "target": "log revenue, mapped back to growth with the known prior level",
                         "extra_feature": "lrev_lag1"}}),
    spec("K1-03", 1, ["weights"], "Pool the lines or one context per line?",
         [C("tab-pooling", {"type": "beats", "a": "pooled", "b": "split", "metric": "rmse_y", "direction": "min"})],
         generator=PANEL, factors={"seed": SEEDS10},
         arms={"pooled": KUMO_PANEL, "split": {**KUMO_PANEL, "context": "one per line, line column dropped"}}),
    spec("K1-04", 1, ["weights"], "Does a shocked driver move the forecast with the true sign?",
         [C("tab-sensitivity-sign", {"type": "threshold", "arm": "kumo", "metric": "sign_share", "op": "ge",
                                     "value": 0.9, "agg": "min"})],
         generator=PANEL, factors={"seed": SEEDS10},
         arms={"kumo": {**KUMO_PANEL, "shocks": ["gdp_g +0.01", "gdp_g -0.01", "equity_vol 0.20 -> 0.40"]}}),
    spec("K1-05", 1, ["weights"], "Does an added decisive feature close the gap to the oracle?",
         [C("tab-golden-feature", {"type": "threshold", "arm": "golden", "metric": "gap_closed_share", "op": "ge",
                                   "value": 0.5, "agg": "mean"}, on_pass="refuted", on_fail="verified")],
         generator=PANEL, factors={"seed": SEEDS10},
         arms={"plain": KUMO_PANEL, "golden": {**KUMO_PANEL, "extra_feature": "y_mean + N(0, 0.002)"}}),
    spec("K1-06", 1, ["weights"], "Do the quantile bands cover at their nominal rate?",
         [C("tab-quantile-coverage", {"type": "threshold", "arm": "kumo", "metric": "coverage_90_abs_err",
                                      "op": "le", "value": 0.05, "agg": "mean"}),
          C("tab-quantile-coverage", {"type": "threshold", "arm": "kumo", "metric": "coverage_50_abs_err",
                                      "op": "le", "value": 0.05, "agg": "mean"})],
         generator=PANEL, factors={"seed": SEEDS10}, arms={"kumo": KUMO_PANEL}),
    spec("K1-07", 1, ["weights"], "Ensemble size curve",
         [C("tab-estimators", {"type": "beats", "a": "est_8", "b": "est_1", "metric": "rmse_y", "direction": "min"})],
         generator=PANEL, factors={"seed": SEEDS10},
         arms={f"est_{k}": {**KUMO_PANEL, "num_estimators": k} for k in (1, 2, 4, 8, 16)}),
    spec("K1-08", 1, ["weights"], "Model size: small, medium, large",
         [C("tab-size", {"type": "beats", "a": "large", "b": "small", "metric": "rmse_y", "direction": "min"})],
         generator=PANEL, factors={"seed": SEEDS10},
         arms={s: {**KUMO_PANEL, "size": s, "size_fixed": True} for s in ("small", "medium", "large")}),
    spec("K1-09", 1, ["weights"], "Context size curve: last 10, 25, 50, 84 quarters per line",
         [], generator=PANEL, factors={"seed": SEEDS10},
         arms={f"last_{k}": {**KUMO_PANEL, "context_quarters": k} for k in (10, 25, 50, 84)}),
    spec("K1-10", 1, ["weights"], "Vendors, flat: Kumo Tabular on as-of features against the GBM baseline",
         [C("tab-vendor-vs-gbm", {"type": "within", "a": "kumo", "b": "gbm", "metric": "auroc", "tol": 0.02})],
         generator=VENDORS, factors={"seed": SEEDS10},
         arms={"kumo": {"model": "KumoTabular", "task": "classification", "size": "large", "num_estimators": 8,
                        "context": "all six train anchors, same rows as the GBM"},
               "gbm": {"baseline": "vendor_gbm_baseline"}}),
    spec("K1-11", 1, ["weights"], "Leak trap: an undated current_risk_rating column",
         [C("leak-static-table", {"type": "greater", "a": "leaking", "b": "clean", "metric": "auroc",
                                  "margin": 0.05}),
          C("leak-static-table", {"type": "all_true", "arm": "leaking", "metric": "guard_fired"})],
         generator=VENDORS, factors={"seed": SEEDS10},
         arms={"clean": {"model": "KumoTabular", "task": "classification", "size": "large", "num_estimators": 8},
               "leaking": {"model": "KumoTabular", "task": "classification", "size": "large", "num_estimators": 8,
                           "extra_feature": "vendors.current_risk_rating"}}),
    spec("K1-12", 1, ["weights"], "Oversampled positives in the context",
         [C("tab-oversample-calibration", {"type": "beats", "a": "oversampled", "b": "natural",
                                           "metric": "mean_pred", "direction": "max"})],
         generator=VENDORS, factors={"seed": SEEDS10},
         arms={"natural": {"model": "KumoTabular", "task": "classification", "size": "large", "num_estimators": 8},
               "oversampled": {"model": "KumoTabular", "task": "classification", "size": "large",
                               "num_estimators": 8, "positive_share": 0.30,
                               "recalibration": "isotonic, fit on the held-out last train anchor"}}),
    spec("K1-13", 1, ["weights"], "Kumo Forecast on a long weekly series: retrieval and cross-channel",
         [C("fc-darr", {"type": "beats", "a": "alpha_0.7", "b": "alpha_1.0", "metric": "mase", "direction": "min"}),
          C("fc-cross-channel", {"type": "all_true", "arm": "covariate_probe", "metric": "matters_only_with_cross_channel"})],
         generator=WEEKLY, factors={"seed": SEEDS10},
         arms={"alpha_1.0": {"model": "KumoForecast", "alpha": 1.0, "cross_channel": True},
               "alpha_0.7": {"model": "KumoForecast", "alpha": 0.7, "cross_channel": True},
               "alpha_0.4": {"model": "KumoForecast", "alpha": 0.4, "cross_channel": True},
               "alpha_1.0_nocc": {"model": "KumoForecast", "alpha": 1.0, "cross_channel": False},
               "alpha_0.7_nocc": {"model": "KumoForecast", "alpha": 0.7, "cross_channel": False},
               "seasonal_naive": {"baseline": "seasonal_naive_52"},
               "ets": {"baseline": "statsmodels ExponentialSmoothing, additive trend and 52-week season"},
               "covariate_probe": {"model": "KumoForecast", "alpha": 1.0,
                                   "probe": "backlog vs permuted backlog, cross_channel on and off"}}),
    spec("K1-14", 1, ["weights"], "Does a scenario path move the forecast?",
         [C("route-chronos-future", {"type": "all_true", "arm": "chronos2", "metric": "moved_true_direction"}),
          C("route-forecast-nofuture", {"type": "all_true", "arm": "kumo_forecast", "metric": "unmoved"})],
         generator=WEEKLY, factors={"seed": SEEDS10},
         arms={"chronos2": {"model": "Chronos2", "shock": "future backlog path +2 sd"},
               "kumo_forecast": {"model": "KumoForecast", "cross_channel": True, "shock": "same"}}),
    spec("K1-15", 1, ["weights"], "In-process Kumo Relational with related tables against flat Kumo Tabular",
         [C("rel-inprocess", {"type": "beats", "a": "relational", "b": "flat_tabular", "metric": "auroc",
                              "direction": "max"})],
         generator=VENDORS, factors={"seed": [0, 1, 2]},
         arms={"relational": {"model": "KumoRelational", "related_tables": "incidents, spend, assessments"},
               "flat_tabular": {"model": "KumoTabular", "task": "classification", "size": "large",
                                "num_estimators": 4}}),
    spec("K1-16", 1, ["weights"], "Do gradient attributions rank true drivers above noise columns?",
         [C("xai-gradient-rank", {"type": "all_true", "arm": "kumo", "metric": "noise_below_gdp_g"})],
         generator={**PANEL, "noise_columns": 3}, factors={"seed": [0, 1, 2]},
         arms={"kumo": {"model": "KumoTabular", "task": "regression", "size": "small", "num_estimators": 1,
                        "query_rows": 16, "context_rows": 300}}),
    spec("K1-17", 1, ["weights"], "Context and query encoded together or separately?",
         [C("api-one-frame", {"type": "beats", "a": "two_frames", "b": "one_frame", "metric": "rmse_y",
                              "direction": "max"}, on_fail="refuted")],
         generator=PANEL, factors={"seed": SEEDS10},
         arms={"one_frame": KUMO_PANEL, "two_frames": KUMO_PANEL}),
    spec("K1-18", 1, ["weights"], "Do the models load with HF_HUB_OFFLINE=1 from a seeded cache?",
         [C("ops-airgap", {"type": "all_true", "arm": "offline", "metric": "all_loaded"})],
         arms={"offline": {"models": ["KumoTabular small", "KumoTabular large", "KumoForecast", "Chronos2"]}}),
]

K2 = [("K2-01", "Do the 8 reference queries run, and what columns come back?", ["api-pql-grammar", "pql-output-columns"]),
      ("K2-02", "Run mode ladder and fan-out", ["pql-run-mode", "pql-neighbors"]),
      ("K2-03", "Are ids that fail the WHERE filter still scored?", ["pql-indices-override"]),
      ("K2-04", "Count target with output_type median, mean, quantiles", ["pql-mean-zero"]),
      ("K2-05", "lag_timesteps and use_prediction_time", ["pql-lag"]),
      ("K2-06", "Change rows dated after the anchor; does the forecast move?", ["route-pql-unconditional"]),
      ("K2-07", "Same call twice with and without random_seed", ["pql-seed"]),
      ("K2-08", "Backtest with and without current_risk_rating on the vendors table", ["leak-static-table"]),
      ("K2-09", "explain=dict(skip_summary=True) for one vendor", ["pql-explain-one"]),
      ("K2-10", "predict_task with labelled rows; exclude_cols_dict", []),
      ("K2-11", "return_embeddings=True; do embeddings add lift to the GBM?", []),
      ("K2-12", "Request size against the 30 MiB limit; batch_size='max'", [])]
SPECS += [spec(i, 2, ["nim"], q, [C(c, {"type": "record"}) for c in cl], generator=VENDORS,
               note="Table level only; full arms are written once a NIM is reachable.") for i, q, cl in K2]


def seed_specs():
    EXPERIMENTS.mkdir(parents=True, exist_ok=True)
    made = 0
    for s in SPECS:
        p = EXPERIMENTS / f"{s['id']}.yaml"
        if p.exists():
            continue
        if "pass_" in s:
            s["pass"] = s.pop("pass_")
        p.write_text(yaml.safe_dump(s, sort_keys=False, allow_unicode=True, width=110))
        made += 1
    print(f"experiment specs: {made} written, {len(SPECS)} total")


if __name__ == "__main__":
    seed_claims()
    seed_specs()
