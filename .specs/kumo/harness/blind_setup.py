"""Phase 3 inputs: two blind tasks on unseen seeds, in an isolated folder that holds only the skill
and the data. The truth is written outside that folder.

python blind_setup.py <out_dir> [--seed 42]

<out_dir>/workspace/skills/kumo/        copy of skills/kumo (SKILL.md, reference/, tools/)
<out_dir>/workspace/revenue/            hist.csv, scenarios.csv
<out_dir>/workspace/vendors/            vendors.csv, incidents.csv, spend.csv, assessments.csv, contracts.csv
<out_dir>/truth/                        revenue_truth.json, vendor_labels.csv  (never shown to the agent)
"""
from __future__ import annotations

import argparse
import json
import shutil
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import generators as G  # noqa: E402
import kb  # noqa: E402

ANCHOR = pd.Timestamp("2026-04-01")


def revenue(out: Path, truth: Path, seed: int):
    hist, tr = G.make_macro_panel(n_lines=12, n_q=104, seed=seed)
    cut = np.sort(hist["quarter_end"].unique())[-4]
    past, future = hist[hist["quarter_end"] < cut], hist[hist["quarter_end"] >= cut]
    cols = ["line", "quarter_end", "revenue", "gdp_g", "rate_10y", "equity_vol", "credit_spread"]
    past[cols].to_csv(out / "hist.csv", index=False)
    macro = ["gdp_g", "rate_10y", "equity_vol", "credit_spread"]
    base = future[["line", "quarter_end"] + macro].assign(scenario="base")
    adverse = base.assign(scenario="adverse", gdp_g=base["gdp_g"] - 0.01, equity_vol=0.40)
    pd.concat([base, adverse])[["scenario", "line", "quarter_end"] + macro].to_csv(out / "scenarios.csv", index=False)
    b = dict(zip([f"L{i:02d}" for i in range(12)], tr["b"]))
    d = dict(zip([f"L{i:02d}" for i in range(12)], tr["d"]))
    json.dump({"seed": seed, "base_actual_growth": future.groupby("line")["y"].sum().to_dict(),
               "adverse_minus_base_expected_per_quarter": {
                   l: -0.01 * b[l] - d[l] * (np.maximum(0.40 - G.VOL_KINK, 0)
                                             - np.maximum(future[future.line == l]["equity_vol"] - G.VOL_KINK, 0)).mean()
                   for l in b},
               "true_direction_adverse": "down for every line"}, open(truth / "revenue_truth.json", "w"), indent=1)


def vendors(out: Path, truth: Path, seed: int):
    tabs = G.make_vendor_tables(n_vendors=3000, months=48, seed=seed)
    tcol = {"incidents": "opened_at", "spend": "invoice_date", "assessments": "assessed_at"}
    for name, df in tabs.items():
        if name in tcol:
            df = df[df[tcol[name]] <= ANCHOR]
        df.to_csv(out / f"{name}.csv", index=False)
    import baselines as B
    lab = B.vendor_label(tabs["incidents"], ANCHOR)
    pd.DataFrame({"vendor_id": tabs["vendors"]["vendor_id"],
                  "incident_next_90d": tabs["vendors"]["vendor_id"].map(lab).fillna(False).astype(bool)}
                 ).to_csv(truth / "vendor_labels.csv", index=False)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("out_dir")
    ap.add_argument("--seed", type=int, default=42)
    a = ap.parse_args()
    out = Path(a.out_dir)
    ws, truth = out / "workspace", out / "truth"
    for p in (ws / "revenue", ws / "vendors", truth):
        p.mkdir(parents=True, exist_ok=True)
    shutil.copytree(kb.SKILL, ws / "skills" / "kumo", dirs_exist_ok=True,
                    ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
    revenue(ws / "revenue", truth, a.seed)
    vendors(ws / "vendors", truth, a.seed)
    print(f"blind workspace at {ws} (seed {a.seed}); truth at {truth}")


if __name__ == "__main__":
    main()
