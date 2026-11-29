"""Labels, as-of features, baselines and scores. NumPy, pandas, scikit-learn only."""
from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.linear_model import Ridge
from sklearn.metrics import average_precision_score, roc_auc_score

from generators import FEATS


# ---------- macro panel ----------
def rmse(a, b):
    return float(np.sqrt(np.mean((np.asarray(a) - np.asarray(b)) ** 2)))


def panel_design(df: pd.DataFrame, kink: bool = False) -> pd.DataFrame:
    """Numeric design for linear baselines: line and quarter dummies plus drivers."""
    X = pd.get_dummies(df[FEATS], columns=["line", "qtr"], dtype=float)
    if kink:
        X["vol_kink"] = np.maximum(df["equity_vol"].to_numpy() - 0.25, 0.0)
    return X


def panel_baselines(ctx: pd.DataFrame, qry: pd.DataFrame, truth_mean_qry: np.ndarray) -> dict:
    """RMSE on the query rows for: historical mean, pooled ridge, ridge given the kink, oracle."""
    out = {"mean_by_line": rmse(qry["line"].map(ctx.groupby("line")["y"].mean()), qry["y"]),
           "oracle": rmse(truth_mean_qry, qry["y"])}
    for name, kink in [("ridge_linear", False), ("ridge_with_kink", True)]:
        Xc, Xq = panel_design(ctx, kink), panel_design(qry, kink)
        Xq = Xq.reindex(columns=Xc.columns, fill_value=0.0)
        mu, sd = Xc.mean(), Xc.std().replace(0, 1.0)
        m = Ridge(alpha=1e-3).fit((Xc - mu) / sd, ctx["y"])
        out[name] = rmse(m.predict((Xq - mu) / sd), qry["y"])
    return out


# ---------- vendors ----------
def vendor_label(incidents: pd.DataFrame, anchor: pd.Timestamp, days: int = 90) -> pd.Series:
    """True for vendors with at least one incident in (anchor, anchor + days]."""
    end = anchor + pd.Timedelta(days=days)
    hit = incidents[(incidents["opened_at"] > anchor) & (incidents["opened_at"] <= end)]
    return hit.groupby("vendor_id").size().gt(0)


def vendor_asof_features(tabs: dict, anchor: pd.Timestamp, leak: bool = False) -> pd.DataFrame:
    """Hand-built aggregates using only rows dated at or before the anchor."""
    v = tabs["vendors"].set_index("vendor_id")
    inc = tabs["incidents"][tabs["incidents"]["opened_at"] <= anchor]
    sp = tabs["spend"][tabs["spend"]["invoice_date"] <= anchor]
    ass = tabs["assessments"][tabs["assessments"]["assessed_at"] <= anchor]
    f = pd.DataFrame(index=v.index)
    for d in (90, 180, 365):
        w = inc[inc["opened_at"] > anchor - pd.Timedelta(days=d)]
        f[f"inc_{d}d"] = w.groupby("vendor_id").size()
    hs = inc[(inc["severity"] == "high") & (inc["opened_at"] > anchor - pd.Timedelta(days=365))]
    f["inc_high_365d"] = hs.groupby("vendor_id").size()
    f["days_since_inc"] = (anchor - inc.groupby("vendor_id")["opened_at"].max()).dt.days
    f["spend_180d"] = sp[sp["invoice_date"] > anchor - pd.Timedelta(days=180)].groupby("vendor_id")["amount"].sum()
    f["last_score"] = ass.sort_values("assessed_at").groupby("vendor_id")["score"].last()
    f = f.fillna({c: 0 for c in f.columns if c.startswith("inc_") or c == "spend_180d"})
    for c in ("tier", "category", "country") + (("current_risk_rating",) if leak else ()):
        f[c] = v[c].astype("category").cat.codes
    return f


def vendor_frame(tabs: dict, anchors, leak: bool = False, active_only: bool = True) -> pd.DataFrame:
    rows = []
    for a in anchors:
        a = pd.Timestamp(a)
        f = vendor_asof_features(tabs, a, leak)
        f["y"] = f.index.map(vendor_label(tabs["incidents"], a)).fillna(False).astype(bool)
        f["anchor"] = a
        if active_only:
            f = f[f["spend_180d"] > 0]
        rows.append(f.reset_index())
    return pd.concat(rows, ignore_index=True)


def vendor_gbm_baseline(tabs: dict, train_anchors, test_anchor, leak: bool = False, seed: int = 0) -> dict:
    tr = vendor_frame(tabs, train_anchors, leak)
    te = vendor_frame(tabs, [test_anchor], leak)
    cols = [c for c in tr.columns if c not in ("vendor_id", "y", "anchor")]
    m = HistGradientBoostingClassifier(max_iter=200, learning_rate=0.05, random_state=seed).fit(tr[cols], tr["y"])
    p = m.predict_proba(te[cols])[:, 1]
    return binary_scores(te["y"].to_numpy(), p) | {"n_train": len(tr), "n_test": len(te)}


def binary_scores(y: np.ndarray, p: np.ndarray) -> dict:
    k = max(1, len(y) // 10)
    top = np.argsort(-p)[:k]
    return {"base_rate": float(np.mean(y)), "auroc": float(roc_auc_score(y, p)),
            "pr_auc": float(average_precision_score(y, p)),
            "lift_top_decile": float(np.mean(y[top]) / np.mean(y))}
