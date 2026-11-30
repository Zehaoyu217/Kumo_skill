"""Accuracy of the blind agents' outputs against the truth blind_setup.py wrote (the checklist is graded
by reading the agents' files; this adds the numbers next to it).

python blind_score.py <dir>        <dir> as given to blind_setup.py

Vendors: AUROC, PR-AUC and top-decile lift of ranking.csv's score against truth/vendor_labels.csv.
Revenue: per line, the forecast's annual growth (sum of the four quarterly log growths) under base against
the realised base growth, and the sign and size of adverse minus base against the generator's expectation.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.metrics import average_precision_score, roc_auc_score


def vendors(ws: Path, truth: Path) -> dict:
    r = pd.read_csv(ws / "vendors" / "ranking.csv")
    lab = pd.read_csv(truth / "vendor_labels.csv")
    m = lab.merge(r, on="vendor_id", how="left")
    out = {"n_truth": len(lab), "n_ranked": int(m["score"].notna().sum()), "base_rate": float(m["incident_next_90d"].mean())}
    m = m.dropna(subset=["score"])
    y, s = m["incident_next_90d"].astype(int).to_numpy(), m["score"].to_numpy()
    top = s >= np.quantile(s, 0.9)
    out.update(auroc=float(roc_auc_score(y, s)), pr_auc=float(average_precision_score(y, s)),
               lift_top_decile=float(y[top].mean() / y.mean()))
    return out


def revenue(ws: Path, truth: Path, growth: pd.DataFrame) -> dict:
    """growth: columns scenario, line, annual_growth (log growth summed over the four quarters)."""
    t = json.loads((truth / "revenue_truth.json").read_text())
    g = growth.pivot(index="line", columns="scenario", values="annual_growth")
    actual = pd.Series(t["base_actual_growth"])
    expected_gap = pd.Series(t["adverse_minus_base_expected_per_quarter"]) * 4
    err = g["base"] - actual.reindex(g.index)
    gap = g["adverse"] - g["base"]
    return {"base_rmse_annual_growth": float(np.sqrt((err ** 2).mean())),
            "adverse_below_base_lines": int((gap < 0).sum()), "lines": int(len(gap)),
            "gap_over_expected_median": float((gap / expected_gap.reindex(g.index)).median())}


def growth_from_forecast(ws: Path) -> pd.DataFrame | None:
    """Annual log growth per scenario and line from a forecast.csv with quarterly median log growth."""
    f = pd.read_csv(ws / "revenue" / "forecast.csv")
    col = next((c for c in ("qoq_log_growth_p50", "growth_qoq_p50") if c in f.columns), None)   # agents name it
    if col is None:
        return None
    q = f[(f["line"] != "ALL") & f["period"].astype(str).str.contains("Q")]
    return q.groupby(["scenario", "line"], as_index=False)[col].sum().rename(columns={col: "annual_growth"})


if __name__ == "__main__":
    d = Path(sys.argv[1])
    ws, truth = d / "workspace", d / "truth"
    out = {}
    if (ws / "vendors" / "ranking.csv").exists():
        out["vendors"] = vendors(ws, truth)
    if (ws / "revenue" / "forecast.csv").exists():
        g = growth_from_forecast(ws)
        out["revenue"] = revenue(ws, truth, g) if g is not None else "forecast.csv has no quarterly log growth"
    print(json.dumps(out, indent=1))
