"""The post-fit report for a Kumo model: understand it, refine it, monitor it. One offline HTML page.

    import tabular as T, report as R
    fit = T.fit(ctx, feats, "y", task="regression", device="mps")
    R.write(fit, "out/report.html", query=qry)               # page + out/report.profile.json
    R.write(None, "out/report.html")                          # the last wrapper call (fitted.LAST)
    R.write(fit, "out/report.html", batches={"dec": new})     # with a monitoring check per later batch
    d = R.monitor("out/report.profile.json", new, fit=fit)    # one batch against the saved baseline

    python report.py write saved.fit --out report.html         # a Fit saved with fit.save("saved.fit")
    python report.py monitor report.profile.json batch.csv [--fit saved.fit] [--out drift.json]

Every number is computed here from the Fit. Scores come from refits on cross-validation folds of the
context (an in-context model is never scored on rows it was shown), with baselines on the same folds.
Effects and importance come from sweeps and shuffles of held-out rows through the fitted model, and
"what the model sees" is read from the fitted recipe in the model's cache. A section that cannot be
computed is left out and listed, with the reason, under "Not shown". budget="quick" | "normal" | "full"
sets how many refits the page spends (the page lists the seconds per section).
"""
from __future__ import annotations

import datetime as dt
import hashlib
import html as _html
import json
import math
import re
import sys
import time
import warnings
from pathlib import Path

import numpy as np
import pandas as pd

import fitted as FT
import guards as G

HERE = Path(__file__).resolve().parent
PAGE = HERE / "report_page.html"
SKILL = HERE.parent

BUDGETS = {
    "quick": dict(folds=3, imp_folds=2, imp_rows=400, effects=4, ice=30, curve=(), curve_folds=0, seeds=0,
                  refresh=False, estimators=False, origins=3, placebo=0, slopes=False),
    "normal": dict(folds=5, imp_folds=3, imp_rows=1000, effects=6, ice=40, curve=(0.25, 0.5), curve_folds=3,
                   seeds=2, refresh=True, estimators=True, origins=5, placebo=3, slopes=False),
    "full": dict(folds=5, imp_folds=5, imp_rows=3000, effects=10, ice=60, curve=(0.125, 0.25, 0.5),
                 curve_folds=5, seeds=4, refresh=True, estimators=True, origins=8, placebo=6, slopes=True),
}
TRANSFORMS = ["identity", "power (Yeo-Johnson)", "robust scale, clip at 3", "rank to Gaussian"]
LEVELS = np.arange(1, 1000) / 1000.0            # Kumo Tabular's 999 regression quantiles
PSI_ALPHA = 0.01                                 # family-wise false-alarm rate per batch for the PSI test
TIME_FOLDS = "expanding"                         # how time= cuts the folds: "expanding" or "recent" (K1-49 decides)


class Gap(Exception):
    """A section that does not apply (the reason is shown on the page)."""


# ------------------------------------------------------------------------------------------ helpers
def _clean(o, sig=6):
    if isinstance(o, dict):
        return {str(k): _clean(v, sig) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [_clean(v, sig) for v in o]
    if isinstance(o, np.ndarray):
        return [_clean(v, sig) for v in o.tolist()]
    if isinstance(o, (np.bool_, bool)):
        return bool(o)
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (float, np.floating)):
        x = float(o)
        if not math.isfinite(x):
            return None
        return float(f"{x:.{sig}g}")
    if isinstance(o, (pd.Timestamp, dt.datetime, dt.date)):
        return o.isoformat()
    if o is None or isinstance(o, (str, int)):
        return o
    return str(o)


def _lab(v) -> str | None:
    if v is None or (isinstance(v, float) and math.isnan(v)) or v is pd.NA:
        return None
    try:
        if pd.isna(v):
            return None
    except (TypeError, ValueError):
        pass
    if isinstance(v, (int, np.integer)):
        return str(int(v))
    if isinstance(v, (float, np.floating)) and float(v).is_integer():
        return str(int(v))
    return str(v)


def _g(x, d=3) -> str:
    if x is None or (isinstance(x, float) and not math.isfinite(x)):
        return "n/a"
    x = float(x)
    if x == 0:
        return "0"
    if abs(x) >= 1e5 or abs(x) < 1e-3:
        return f"{x:.{d - 1}e}"
    return f"{x:,.{max(0, d - 1 - int(math.floor(math.log10(abs(x)))))}f}"


def _pct(x, d=0) -> str:
    return "n/a" if x is None else f"{100 * x:.{d}f}%"


def _wilson(k, n, z=1.96):
    if n == 0:
        return (None, None)
    p = k / n
    den = 1 + z * z / n
    mid = (p + z * z / (2 * n)) / den
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return (mid - half, mid + half)


def _auc(y01, s) -> float | None:
    y01 = np.asarray(y01, bool)
    npos, nneg = int(y01.sum()), int((~y01).sum())
    if npos == 0 or nneg == 0:
        return None
    r = pd.Series(np.asarray(s, float)).rank().to_numpy()
    return float((r[y01].sum() - npos * (npos + 1) / 2) / (npos * nneg))


def _chi2_ppf(q, df):
    try:
        from scipy.stats import chi2
        return float(chi2.ppf(q, df))
    except Exception:  # noqa: BLE001  (Wilson-Hilferty)
        from statistics import NormalDist
        z = NormalDist().inv_cdf(q)
        return float(df * (1 - 2 / (9 * df) + z * math.sqrt(2 / (9 * df))) ** 3)


# ------------------------------------------------------------------------------------------ identity
def _weights(fit) -> dict:
    """Checkpoint repo, requested revision, resolved commit and file hash, from the model's source and
    the local Hugging Face cache (no network)."""
    import inspect
    out = {}
    m = fit.model
    if m is None:
        return out
    try:
        src = Path(inspect.getsourcefile(type(m))).read_text()
    except Exception:  # noqa: BLE001
        return out
    repo = re.search(r'repo_id\s*=\s*"([^"]+)"', src)
    rev = re.search(r'revision\s*=\s*"([^"]+)"', src)
    out["repo"] = repo.group(1) if repo else None
    out["revision"] = rev.group(1) if rev else None
    if fit.model_name == "KumoTabular":
        fname = f"{fit.settings.get('size', 'large')}/{'classifier' if fit.task == 'classification' else 'regressor'}.pt"
    else:
        fn = re.search(r'filename\s*=\s*"([^"]+)"', src)
        fname = fn.group(1) if fn else None
    out["file"] = fname
    out["revision_kind"] = (None if not out["revision"] else
                            "commit" if re.fullmatch(r"[0-9a-f]{40}", out["revision"]) else "tag or branch (can move)")
    try:
        from huggingface_hub import try_to_load_from_cache
        p = try_to_load_from_cache(out["repo"], fname, revision=out["revision"]) if out["repo"] and fname else None
        if isinstance(p, str):
            parts = Path(p).parts
            out["resolved_commit"] = parts[parts.index("snapshots") + 1] if "snapshots" in parts else None
            h = hashlib.sha256()
            with open(p, "rb") as fh:
                for chunk in iter(lambda: fh.read(1 << 22), b""):
                    h.update(chunk)
            out["sha256"] = h.hexdigest()
            out["bytes"] = Path(p).stat().st_size
    except Exception as error:  # noqa: BLE001
        out["cache_error"] = str(error)[:200]
    return out


def _identity(fit) -> dict:
    import torch
    m, cls = fit.model, type(fit.model) if fit.model is not None else None
    card = {"model": fit.model_name, "family": fit.family, "task": fit.task, "settings": fit.settings,
            "created": fit.created, "versions": fit.versions, "context_sha": fit.context_sha,
            "threads": torch.get_num_threads()}
    if cls is not None:
        for k in ("paper", "source", "release_date", "parameter_count", "code_license", "weights_license"):
            v = getattr(cls, k, None)
            if v is not None:
                card[k] = str(v)
        md = getattr(cls, "metadata", None)
        if isinstance(md, dict):
            card["metadata"] = {str(k): str(v) for k, v in md.items()}
        try:
            net = m.models[fit.task] if hasattr(m, "models") and fit.task in getattr(m, "models", {}) else m
            card["parameters_loaded"] = int(sum(p.numel() for p in net.parameters()))
        except Exception:  # noqa: BLE001
            pass
        if fit.model_name == "KumoTabular":
            try:
                import sdm.models.kumo.tabular.model as km
                card["architecture"] = {k: v for k, v in km.MODEL_KWARGS.get(fit.settings.get("size"), {}).items()}
            except Exception:  # noqa: BLE001
                pass
        if fit.cache is not None and "recipe_execution" in fit.cache:
            card["recipe"] = repr(fit.cache["recipe_execution"].recipe)
        elif hasattr(m, "default_recipe"):
            try:
                card["recipe"] = repr(m.default_recipe)
            except Exception:  # noqa: BLE001
                pass
    card["weights"] = _weights(fit)
    n = 0 if fit.context is None else len(fit.context)
    card["context_rows"] = n
    card["context_columns"] = len(fit.features) if fit.family == "tabular" else (
        0 if fit.context is None else fit.context.shape[1] - 1)
    scope = (card.get("metadata") or {}).get("Pretraining Scope", "")
    nums = [int(x.replace(",", "")) for x in re.findall(r"[\d,]{3,}", scope)]
    card["scope"] = {"text": scope, "rows": nums[0] if nums else None, "columns": nums[1] if len(nums) > 1 else None}
    return card


# ------------------------------------------------------------------------------------------ tabular state
class _Tab:
    """Everything the tabular sections share."""

    def __init__(self, fit, opts, query, truth, time_, groups, positive, seed):
        self.fit, self.o, self.seed = fit, opts, seed
        self.rng = np.random.default_rng(seed)
        ctx = fit.context.reset_index(drop=True)
        self.ctx, self.feats, self.target, self.task = ctx, list(fit.features), fit.target, fit.task
        self.X, self.y_raw = ctx[self.feats], ctx[self.target]
        st = fit.stypes or {}
        self.stype = {c: str(st.get(c, "numerical")).split(".")[-1] for c in self.feats}
        self.num = [c for c in self.feats if self.stype[c] == "numerical" and pd.api.types.is_numeric_dtype(self.X[c])]
        self.dates = [c for c in self.feats if self.stype[c] == "datetime"]
        self.cat = [c for c in self.feats if c not in self.num and c not in self.dates
                    and self.stype[c] in ("categorical", "numerical")]
        self.other = [c for c in self.feats if c not in self.num + self.cat + self.dates]
        if self.task == "classification":
            labs = self.y_raw.map(_lab)
            self.y = labs.to_numpy(object)
            counts = labs.value_counts()
            self.labels = sorted(counts.index.tolist(), key=str)
            if positive is not None:
                self.positive = _lab(positive)
            else:
                self.positive = min(self.labels, key=lambda c: (counts[c], -self.labels.index(c)))
            self.binary = len(self.labels) == 2
            self.primary, self.higher = ("auroc", True) if self.binary else ("log_loss", False)
        else:
            self.y = self.y_raw.to_numpy(float)
            self.labels, self.positive, self.binary = None, None, False
            self.primary, self.higher = "mae", False
        for name, val in (("time", time_), ("groups", groups)):
            if isinstance(val, str) and val not in ctx:
                raise ValueError(f"{name}={val!r} is not a column of the fit's context (its features and target): pass "
                                 f"the values instead, an array aligned with the context rows, e.g. {name}=df[{val!r}].to_numpy()")
            if val is not None and not isinstance(val, str) and len(np.asarray(val)) != len(ctx):
                raise ValueError(f"{name} has {len(np.asarray(val))} values for {len(ctx)} context rows")
        self.time = None if time_ is None else (ctx[time_].to_numpy() if isinstance(time_, str) else np.asarray(time_))
        self.groups = None if groups is None else (ctx[groups].to_numpy() if isinstance(groups, str) else np.asarray(groups))
        self.group_col = groups if isinstance(groups, str) and groups in ctx else None
        self.query, self.truth = query, truth
        self.fold0 = None           # (fit, held-out index) of the first fold, kept for effects and stability
        self.oof = None
        self.oof_mask = None
        self.base_oof = {}
        self.fold_scores = []
        self.importance = None

    # -------------------------------------------------- prediction
    def predict(self, f, rows: pd.DataFrame) -> np.ndarray:
        """Quantiles (n x 999) or probabilities (n x labels) for rows, in chunks."""
        rows = rows[self.feats].reset_index(drop=True)
        parts = []
        for i in range(0, len(rows), 4000):
            out = f.predict(rows.iloc[i:i + 4000], check=False)      # sweeps go past the context on purpose
            if self.task == "regression":
                cols = sorted(out.columns, key=lambda c: int(str(c)[1:]))
                parts.append(out[cols].to_numpy(float))
            else:
                fr = out.frame if hasattr(out, "frame") else out
                fr = fr.rename(columns={c: _lab(c) if re.fullmatch(r"-?\d+(\.0)?", str(c)) else str(c) for c in fr.columns})
                P = np.zeros((len(fr), len(self.labels)))
                for j, lab in enumerate(self.labels):
                    if lab in fr.columns:
                        P[:, j] = fr[lab].to_numpy(float)
                P = np.clip(P, 1e-9, 1)
                parts.append(P / P.sum(1, keepdims=True))
        return np.vstack(parts) if parts else np.zeros((0, 999 if self.task == "regression" else len(self.labels)))

    def point(self, out):
        if self.task == "regression":
            return out[:, 499]
        return out[:, self.labels.index(self.positive)] if self.binary else out.max(1)

    def score(self, y, out, metric=None) -> float | None:
        metric = metric or self.primary
        if self.task == "regression":
            return _reg_metrics(y, out)[metric]
        return _cls_metrics(y, out, self.labels, self.positive).get(metric)

    def better(self, a, b) -> bool:
        return a > b if self.higher else a < b


def _crps(y, Q):
    tot = 0.0
    for i in range(0, len(y), 2000):
        d = y[i:i + 2000, None] - Q[i:i + 2000]
        tot += float(np.maximum(LEVELS * d, (LEVELS - 1) * d).sum())
    return 2 * tot / (len(y) * len(LEVELS))


def _central(Q, p):
    lo = int(round((1 - p) / 2 * 1000)) - 1
    hi = int(round((1 + p) / 2 * 1000)) - 1
    return Q[:, lo], Q[:, hi]


def _reg_metrics(y, Q=None, point=None, train_mean=None) -> dict:
    y = np.asarray(y, float)
    med = Q[:, 499] if Q is not None else np.asarray(point, float)
    e = y - med
    out = {"mae": float(np.mean(np.abs(e))), "rmse": float(np.sqrt(np.mean(e ** 2))), "bias": float(np.mean(e))}
    if train_mean is not None:
        sst = float(np.sum((y - train_mean) ** 2))
        out["r2"] = 1 - float(np.sum(e ** 2)) / sst if sst > 0 else None
    if Q is not None:
        out["crps"] = _crps(y, Q)
        for p in (0.5, 0.8, 0.9, 0.98):
            lo, hi = _central(Q, p)
            out[f"cover{int(round(p * 100))}"] = float(np.mean((y >= lo) & (y <= hi)))
        lo, hi = _central(Q, 0.8)
        out["width80"] = float(np.mean(hi - lo))
    return out


def _cls_metrics(ytrue, P, labels, positive) -> dict:
    ytrue = np.asarray(ytrue, object)
    idx = {lab: i for i, lab in enumerate(labels)}
    yi = np.array([idx.get(v, -1) for v in ytrue])
    ok = yi >= 0
    yi, P = yi[ok], np.asarray(P, float)[ok]
    if len(yi) == 0:
        return {}
    onehot = np.eye(len(labels))[yi]
    out = {"log_loss": float(-np.mean(np.log(np.clip(P[np.arange(len(yi)), yi], 1e-12, 1)))),
           "brier": float(np.mean(np.sum((P - onehot) ** 2, 1))),
           "accuracy": float(np.mean(P.argmax(1) == yi))}
    if len(labels) == 2:
        pi = idx[positive]
        p, yb = P[:, pi], yi == pi
        out["auroc"] = _auc(yb, p)
        out["base_rate"] = float(yb.mean())
        out["mean_p"] = float(p.mean())
        out["ece"] = _ece(p, yb.astype(float))
        out["brier"] = float(np.mean((p - yb) ** 2))
    else:
        aucs = [a for a in (_auc(yi == k, P[:, k]) for k in range(len(labels))) if a is not None]
        out["auroc"] = float(np.mean(aucs)) if aucs else None
        out["ece"] = _ece(P.max(1), (P.argmax(1) == yi).astype(float))
    return out


def _ece(p, y, bins=10):
    order = np.argsort(p, kind="stable")
    tot = 0.0
    for b in np.array_split(order, bins):
        if len(b):
            tot += abs(p[b].mean() - y[b].mean()) * len(b)
    return float(tot / len(p))


# ------------------------------------------------------------------------------------------ baselines
def _prep_frames(S, tr_idx, te_X: pd.DataFrame):
    """Train and test frames for the sklearn baselines: dates as day numbers, categoricals as strings."""
    def conv(df):
        out = pd.DataFrame(index=range(len(df)))
        for c in S.num:
            out[c] = pd.to_numeric(df[c], errors="coerce").to_numpy(float)
        for c in S.dates:
            out[c] = pd.to_datetime(df[c], errors="coerce").astype("int64").to_numpy(float) / 8.64e13
        for c in S.cat:
            v = df[c].map(_lab)
            out[c] = v.where(v.notna(), np.nan).to_numpy(object)
        return out
    return conv(S.X.iloc[tr_idx]), conv(te_X)


def _ridge_per_group(S, tr_idx, te_idx, Xtr, Xte, ytr, pooled, nums):
    """A ridge per group (an entity of a panel) on that group's own training rows; the pooled ridge stands in for
    groups with too few. A per-entity generator needs this baseline (grill round 5, finding 13; K1-30)."""
    from sklearn.compose import ColumnTransformer
    from sklearn.impute import SimpleImputer
    from sklearn.linear_model import RidgeCV
    from sklearn.pipeline import make_pipeline
    from sklearn.preprocessing import OneHotEncoder, StandardScaler
    cats = [c for c in S.cat if c != S.group_col]
    parts = []
    if nums:
        parts.append(("num", make_pipeline(SimpleImputer(strategy="median"), StandardScaler()), nums))
    if cats:
        parts.append(("cat", make_pipeline(SimpleImputer(strategy="constant", fill_value="(missing)"),
                                           OneHotEncoder(handle_unknown="ignore", sparse_output=False)), cats))
    if not parts:
        return None
    k = len(nums) + sum(min(int(Xtr[c].nunique()), 30) for c in cats)
    gtr, gte = S.groups[tr_idx], S.groups[te_idx]
    pred = np.asarray(pooled, float).copy()
    fitted = 0
    for g in pd.unique(gte):
        tm, qm = gtr == g, gte == g
        if tm.sum() < max(12, 3 * k):
            continue
        m = make_pipeline(ColumnTransformer(parts), RidgeCV(alphas=np.logspace(-3, 3, 13))).fit(Xtr[tm], ytr[tm])
        pred[qm] = m.predict(Xte[qm])
        fitted += 1
    return pred                     # with no group large enough (early time folds) it is the pooled ridge


def _baselines(S, tr_idx, te_X: pd.DataFrame, te_idx=None) -> dict:
    """{name: predictions on te_X}: regression (n x 999 quantiles for the training distribution, a point
    vector for the others), classification (n x labels probabilities). With te_idx, groups and time-ordered
    folds, regression adds a ridge per group."""
    from sklearn.compose import ColumnTransformer
    from sklearn.ensemble import HistGradientBoostingClassifier, HistGradientBoostingRegressor
    from sklearn.impute import SimpleImputer
    from sklearn.linear_model import LogisticRegression, RidgeCV
    from sklearn.pipeline import make_pipeline
    from sklearn.preprocessing import OneHotEncoder, OrdinalEncoder, StandardScaler
    Xtr, Xte = _prep_frames(S, tr_idx, te_X)
    ytr = S.y[tr_idx]
    nums = [c for c in S.num + S.dates if Xtr[c].notna().any()]      # a column empty in this fold's rows is left out
    out = {}
    lin_parts, gbm_parts, mask = [], [], []
    if nums:
        lin_parts.append(("num", make_pipeline(SimpleImputer(strategy="median", add_indicator=True), StandardScaler()), nums))
        gbm_parts.append(("num", "passthrough", nums))
        mask += [False] * len(nums)
    if S.cat:
        lin_parts.append(("cat", make_pipeline(SimpleImputer(strategy="constant", fill_value="(missing)"),
                                               OneHotEncoder(handle_unknown="infrequent_if_exist", min_frequency=5,
                                                             max_categories=30, sparse_output=False)), S.cat))
        gbm_parts.append(("cat", make_pipeline(SimpleImputer(strategy="constant", fill_value="(missing)"),
                                               OrdinalEncoder(handle_unknown="use_encoded_value", unknown_value=-1)), S.cat))
        mask += [Xtr[c].nunique() <= 250 for c in S.cat]
    n = len(ytr)
    hgb = dict(max_iter=500, learning_rate=0.06, random_state=0, categorical_features=np.array(mask, bool) if any(mask) else None)
    hgb.update(early_stopping=True, validation_fraction=0.15, n_iter_no_change=25) if n >= 200 else hgb.update(early_stopping=False, max_iter=150)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        if S.task == "regression":
            out["training distribution"] = np.tile(np.quantile(ytr, LEVELS), (len(Xte), 1))
            if lin_parts:
                m = make_pipeline(ColumnTransformer(lin_parts), RidgeCV(alphas=np.logspace(-3, 3, 13)))
                out["ridge"] = m.fit(Xtr, ytr).predict(Xte)
                if te_idx is not None and S.groups is not None and S.time is not None:
                    per = _ridge_per_group(S, tr_idx, np.asarray(te_idx), Xtr, Xte, ytr, out["ridge"], nums)
                    if per is not None:
                        out["ridge per group"] = per
                m = make_pipeline(ColumnTransformer(gbm_parts), HistGradientBoostingRegressor(**hgb))
                out["gradient boosting"] = m.fit(Xtr, ytr).predict(Xte)
        else:
            shares = pd.Series(ytr).value_counts(normalize=True)
            out["class shares"] = np.tile([shares.get(lab, 0.0) for lab in S.labels], (len(Xte), 1))
            if lin_parts and len(set(ytr)) > 1:
                for name, est in (("logistic", LogisticRegression(max_iter=3000)),
                                  ("gradient boosting", HistGradientBoostingClassifier(**hgb))):
                    parts = lin_parts if name == "logistic" else gbm_parts
                    m = make_pipeline(ColumnTransformer(parts), est).fit(Xtr, ytr.astype(str))
                    pr = m.predict_proba(Xte)
                    P = np.zeros((len(Xte), len(S.labels)))
                    for j, cl in enumerate(m.classes_):
                        if cl in S.labels:
                            P[:, S.labels.index(cl)] = pr[:, j]
                    P = np.clip(P, 1e-9, 1)
                    out[name] = P / P.sum(1, keepdims=True)
    return out


def _base_metrics(S, name, y, pred, train_mean) -> dict:
    if S.task == "regression":
        if pred.ndim == 2:
            return _reg_metrics(y, pred, train_mean=train_mean)
        return _reg_metrics(y, point=pred, train_mean=train_mean)
    return _cls_metrics(y, pred, S.labels, S.positive)


# ------------------------------------------------------------------------------------------ cross-validation
def _folds(S, k):
    n = len(S.y)
    if S.time is not None:
        order = np.argsort(S.time, kind="stable")
        if getattr(S, "time_folds", TIME_FOLDS) == "expanding":
            blocks = np.array_split(order, k + 1)
            return [(np.sort(np.concatenate(blocks[:i + 1])), np.sort(blocks[i + 1])) for i in range(k)], \
                f"time-ordered: {k} folds, each trains on all earlier rows and tests the next block"
        half = len(order) // 2                           # "recent": test blocks in the later half only, so every
        folds, seen = [], order[:half]                   # fold trains on at least half of the history
        for block in np.array_split(order[half:], k):
            folds.append((np.sort(seen), np.sort(block)))
            seen = np.concatenate([seen, block])
        return folds, (f"time-ordered: {k} folds over the later half of the rows, each trains on all earlier rows "
                       "and tests the next block")
    if S.groups is not None:
        from sklearn.model_selection import GroupKFold
        return [(tr, te) for tr, te in GroupKFold(n_splits=k).split(np.zeros(n), groups=S.groups)], \
            f"grouped: {k} folds, no group in both training and test rows"
    from sklearn.model_selection import KFold, StratifiedKFold
    if S.task == "classification":
        counts = pd.Series(S.y).value_counts()
        if counts.min() >= k:
            sk = StratifiedKFold(n_splits=k, shuffle=True, random_state=S.seed)
            return list(sk.split(np.zeros(n), S.y.astype(str))), f"stratified: {k} shuffled folds"
    kf = KFold(n_splits=k, shuffle=True, random_state=S.seed)
    return list(kf.split(np.zeros(n))), f"random: {k} shuffled folds"


def _cv(S) -> dict:
    o = S.o
    k = int(o["folds"])
    if len(S.y) < 4 * k:
        raise Gap(f"{len(S.y)} context rows are too few for {k} folds")
    folds, how = _folds(S, k)
    n = len(S.y)
    width = 999 if S.task == "regression" else len(S.labels)
    S.oof = np.full((n, width), np.nan)
    S.oof_mask = np.zeros(n, bool)
    S.base_oof = {}
    S.fold_of = np.full(n, -1)
    rows, imp = [], []
    # the fold kept for effects, stability and importance: with time-ordered folds the latest ones, which train
    # on the most history (the first trains on the oldest block alone); otherwise the first
    timed = S.time is not None
    S.keep = len(folds) - 1 if timed else 0
    imp_set = set(range(max(0, len(folds) - o["imp_folds"]), len(folds))) if timed else set(range(o["imp_folds"]))
    for i, (tr, te) in enumerate(folds):
        t0 = time.perf_counter()
        ff = S.fit.refit(S.ctx.iloc[tr])
        fit_s = time.perf_counter() - t0
        out = S.predict(ff, S.X.iloc[te])
        S.oof[te], S.oof_mask[te], S.fold_of[te] = out, True, i
        y_te = S.y[te]
        train_mean = float(np.mean(S.y[tr])) if S.task == "regression" else None
        rec = {"fold": i + 1, "train": len(tr), "test": len(te), "seconds": round(fit_s, 2),
               "models": {"Kumo": (_reg_metrics(y_te, out, train_mean=train_mean) if S.task == "regression"
                                   else _cls_metrics(y_te, out, S.labels, S.positive))}}
        try:
            for name, pred in _baselines(S, tr, S.X.iloc[te], te_idx=te).items():
                rec["models"][name] = _base_metrics(S, name, y_te, pred, train_mean)
                S.base_oof.setdefault(name, np.full((n,) + pred.shape[1:], np.nan))
                S.base_oof[name][te] = pred
        except Exception as error:  # noqa: BLE001
            rec["baseline_error"] = f"{type(error).__name__}: {str(error)[:200]}"
        rows.append(rec)
        if i in imp_set:
            imp.append(_permute(S, ff, te, out))
        if i == S.keep:
            S.fold0 = (ff, te)
        else:
            ff.release()
    S.importance = _imp_summary(S, imp)
    S.folds, S.fold_how = folds, how
    return _accuracy(S, rows, how)


def _accuracy(S, rows, how) -> dict:
    m = S.oof_mask
    y, oof = S.y[m], S.oof[m]
    models = {"Kumo": (_reg_metrics(y, oof, train_mean=float(np.mean(y))) if S.task == "regression"
                       else _cls_metrics(y, oof, S.labels, S.positive))}
    for name, pred in S.base_oof.items():
        models[name] = _base_metrics(S, name, y, pred[m], float(np.mean(y)) if S.task == "regression" else None)
    # paired comparison on the primary metric: folds (wins) and a bootstrap over rows (or groups / blocks)
    paired = []
    if S.groups is not None:
        units = S.groups[m]
    elif S.time is not None:                      # 20 consecutive time blocks
        r = pd.Series(S.time[m]).rank(method="first").to_numpy() - 1
        units = (r * 20 // len(r)).astype(int)
    else:
        units = np.arange(len(y))
    uniq, inv = np.unique(units, return_inverse=True)
    members = [np.flatnonzero(inv == u) for u in range(len(uniq))] if len(uniq) < len(y) else None
    rng = np.random.default_rng(S.seed + 7)
    boots = [rng.integers(0, len(uniq), len(uniq)) for _ in range(300)]
    for name in S.base_oof:
        diffs = [r["models"]["Kumo"].get(S.primary) - r["models"][name].get(S.primary)
                 for r in rows if name in r["models"] and r["models"]["Kumo"].get(S.primary) is not None
                 and r["models"][name].get(S.primary) is not None]
        wins = sum(1 for d in diffs if (d > 0 if S.higher else d < 0))
        bd = []
        for b in boots:
            idx = b if members is None else np.concatenate([members[u] for u in b])
            a = S.score(y[idx], oof[idx])
            c = _base_metrics(S, name, y[idx], S.base_oof[name][m][idx], float(np.mean(y[idx])) if S.task == "regression" else None).get(S.primary)
            if a is not None and c is not None:
                bd.append(a - c)
        lo, hi = (np.quantile(bd, [0.025, 0.975]) if len(bd) > 20 else (None, None))
        diff = models["Kumo"].get(S.primary) - models[name].get(S.primary) if models[name].get(S.primary) is not None else None
        paired.append({"baseline": name, "diff": diff, "lo": lo, "hi": hi, "wins": wins, "folds": len(diffs),
                       "relative": diff / models[name][S.primary] if diff is not None and models[name].get(S.primary) else None})
    best = None
    cands = [p for p in paired if p["diff"] is not None and S.primary in models[p["baseline"]]]
    if cands:
        best = min(cands, key=lambda p: -models[p["baseline"]][S.primary] if S.higher else models[p["baseline"]][S.primary])["baseline"]
    return {"how": how, "primary": S.primary, "higher_better": S.higher, "n": int(m.sum()), "folds": rows,
            "overall": models, "paired": paired, "best_baseline": best,
            "unit": ("groups" if S.groups is not None else "time blocks" if S.time is not None else "rows")}


# ------------------------------------------------------------------------------------------ importance
def _permute(S, ff, te, out_te) -> dict:
    o = S.o
    take = te if len(te) <= o["imp_rows"] else np.sort(S.rng.choice(te, o["imp_rows"], replace=False))
    pos = np.searchsorted(te, take)
    base = S.score(S.y[take], out_te[pos])
    Xs = S.X.iloc[take].reset_index(drop=True)
    stacked = []
    for c in S.feats:
        Z = Xs.copy()
        Z[c] = Z[c].to_numpy()[S.rng.permutation(len(Z))]
        stacked.append(Z)
    pred = S.predict(ff, pd.concat(stacked, ignore_index=True))
    drops = {}
    for j, c in enumerate(S.feats):
        sc = S.score(S.y[take], pred[j * len(take):(j + 1) * len(take)])
        if sc is not None and base is not None:
            drops[c] = (base - sc) if S.higher else (sc - base)
    return {"rows": len(take), "base": base, "drop": drops}


def _placebo_effects(S, ff, rows, out):
    """For the top numeric effects: the same sweep after the column is shuffled in the fit's context (its link to
    the target cut), refit once per feature. Its swing is the noise floor of that curve (grill round 5, finding
    10; sign_check's placebo band, K1-31). Budget: placebo = how many features."""
    k = int(S.o.get("placebo", 0) or 0)
    ctx = getattr(ff, "context", None)
    if not k or ctx is None:
        return
    import tabular as T
    tt = gg = None                                        # time and groups aligned with the fit's rows
    if S.time is not None or S.groups is not None:
        idx = None
        if ff is S.fit:
            idx = np.arange(len(S.y))
        elif S.fold0 is not None and ff is S.fold0[0]:
            idx = np.asarray(S.folds[getattr(S, "keep", 0)][0]) if getattr(S, "folds", None) else None
        if idx is not None and len(idx) == len(ctx):
            tt = None if S.time is None else S.time[idx]
            gg = None if S.groups is None else S.groups[idx]
    pos = S.labels.index(S.positive) if S.task == "classification" and S.binary else None
    for rec in [r for r in out if r["kind"] == "numeric"][:k]:
        c = rec["feature"]
        try:
            shuffled = ctx.copy()
            kind = "circular time shift" if tt is not None else "shuffle"
            try:
                shuffled[c] = T.placebo_column(ctx, c, S.rng, time=tt, group=gg if tt is not None else None)
            except ValueError:      # times repeat across entities and no groups were given: shuffle instead
                shuffled[c], kind = S.rng.permutation(ctx[c].to_numpy()), "shuffle (times repeat, no groups)"
            pf = ff.refit(shuffled)
            grid = rec["grid"]
            big = pd.concat([rows.assign(**{c: float(v)}) for v in grid], ignore_index=True)
            pred = S.predict(pf, big)
            pf.release()
            m = len(rows)
            col = pred[:, 499] if S.task == "regression" else (pred[:, pos] if pos is not None else None)
            if col is None:
                continue
            pdp = col.reshape(len(grid), m).mean(1)
            inside = [i for i in range(len(grid)) if not rec["beyond"][i]]
            ps = float(pdp[inside].max() - pdp[inside].min()) if inside else None
            rec["placebo_pd"], rec["placebo_swing"] = pdp, ps
            rec["placebo_kind"] = kind
            rec["within_noise"] = bool(ps is not None and rec["swing"] is not None and rec["swing"] <= 2 * ps)
        except Exception as error:  # noqa: BLE001
            rec["placebo_error"] = f"{type(error).__name__}: {str(error)[:160]}"


def _slopes(S, ff, rows, out):
    """Local slope of the median per numeric feature at the effect rows: GradientExplainer's gradients mapped
    back through the recipe (tabular.gradients; K1-38). One-estimator regression fits, budget full only."""
    if not S.o.get("slopes") or S.task != "regression" or int((ff.settings or {}).get("num_estimators", 1)) != 1:
        return
    try:
        import tabular as T
        g = T.gradients(ff, rows)
    except Exception as error:  # noqa: BLE001
        for rec in out:
            rec["slope_error"] = f"{type(error).__name__}: {str(error)[:160]}"
        return
    for rec in out:
        c = rec["feature"]
        if rec["kind"] == "numeric" and c in g.attrs.get("discrete", []):
            rec["slope_note"] = "few distinct values: no gradient (read the sweep)"
        elif rec["kind"] == "numeric" and c in g:
            v = g[c].to_numpy(float)
            rec["slope"] = {"mean": float(v.mean()), "q25": float(np.quantile(v, 0.25)), "q75": float(np.quantile(v, 0.75)),
                            "flipped_by_recipe": c in g.attrs.get("flipped", [])}


def _imp_summary(S, imp) -> dict | None:
    if not imp:
        return None
    rows = []
    for c in S.feats:
        v = [d["drop"][c] for d in imp if c in d["drop"]]
        if v:
            rows.append({"feature": c, "mean": float(np.mean(v)), "min": float(np.min(v)), "max": float(np.max(v)),
                         "folds": len(v), "positive": int(sum(x > 0 for x in v)), "stype": S.stype[c]})
    rows.sort(key=lambda r: -r["mean"])
    return {"metric": S.primary, "higher_better": S.higher, "rows_per_fold": imp[0]["rows"], "folds": len(imp),
            "features": rows}


# ------------------------------------------------------------------------------------------ effects
def _effect_rows(S):
    """(fit, rows, label): query rows with the full fit when given, else the kept fold's held-out rows with
    that fold's fit (rows the model was not shown; the latest fold when the folds are time-ordered)."""
    o = S.o
    if S.query is not None and len(S.query):
        q = S.query[S.feats].reset_index(drop=True)
        take = q if len(q) <= o["ice"] else q.iloc[np.sort(S.rng.choice(len(q), o["ice"], replace=False))]
        return S.fit, take.reset_index(drop=True), f"{len(take)} query rows, the fitted model"
    if S.fold0 is None:
        raise Gap("no fold fit (cross-validation did not run)")
    ff, te = S.fold0
    take = te if len(te) <= o["ice"] else np.sort(S.rng.choice(te, o["ice"], replace=False))
    return ff, S.X.iloc[take].reset_index(drop=True), f"{len(take)} held-out rows of fold {getattr(S, 'keep', 0) + 1}, that fold's fit"


def _grid(S, c):
    x = S.X[c]
    if c in S.num:
        v = pd.to_numeric(x, errors="coerce").dropna().to_numpy(float)
        if len(np.unique(v)) <= 12:
            g = np.unique(v)
            return list(g), [False] * len(g), "numeric"
        lo, hi = v.min(), v.max()
        qs = np.unique(np.r_[lo, np.quantile(v, np.linspace(0.02, 0.98, 13)), hi])
        r = hi - lo
        out = [lo - r, lo - 0.5 * r, lo - 0.15 * r] + list(qs) + [hi + 0.15 * r, hi + 0.5 * r, hi + r]
        beyond = [True] * 3 + [False] * len(qs) + [True] * 3
        return out, beyond, "numeric"
    if c in S.cat:
        top = x.map(_lab).value_counts().index[:12].tolist()
        raw = {_lab(v): v for v in x.dropna().unique()}
        vals = [raw.get(t, t) for t in top]
        return vals + [None, "__unseen__"], [False] * len(vals) + [True, True], "categorical"
    raise Gap("dates and text are not swept")


def _effects(S) -> dict:
    o = S.o
    ff, rows, label = _effect_rows(S)
    order = [r["feature"] for r in (S.importance or {}).get("features", [])] or list(S.feats)
    chosen = [c for c in order if c in S.num or c in S.cat][:o["effects"]]
    if not chosen:
        raise Gap("no numeric or categorical feature to sweep")
    plans, stacked = [], []
    for c in chosen:
        grid, beyond, kind = _grid(S, c)
        for v in grid:
            Z = rows.copy()
            if kind == "categorical":
                if pd.api.types.is_numeric_dtype(S.X[c]):     # integer codes: an unseen code, NaN for missing
                    Z[c] = (np.nan if v is None else float(pd.to_numeric(S.X[c]).max() + 1000) if v == "__unseen__" else v)
                else:
                    Z[c] = pd.Series([v] * len(Z), dtype=object)
            else:
                Z[c] = float(v)
            stacked.append(Z)
        plans.append((c, grid, beyond, kind))
    big = pd.concat(stacked, ignore_index=True)
    for c in S.cat:                                     # keep the context dtype where the sweep allows it
        if not pd.api.types.is_numeric_dtype(S.X[c]):
            big[c] = big[c].astype(object)
    pred = S.predict(ff, big)
    m, i, out = len(rows), 0, []
    for c, grid, beyond, kind in plans:
        G_ = len(grid)
        block = pred[i:i + m * G_]
        i += m * G_
        if S.task == "regression":
            ice = block[:, 499].reshape(G_, m).T
            lo = block[:, 99].reshape(G_, m).mean(1)
            hi = block[:, 899].reshape(G_, m).mean(1)
            classes = None
        else:
            pk = S.labels.index(S.positive) if S.binary else None
            if S.binary:
                ice = block[:, pk].reshape(G_, m).T
                classes = None
            else:
                means = block.reshape(G_, m, -1).mean(1)
                classes = {lab: means[:, j] for j, lab in enumerate(S.labels)}
                j = int(np.argmax(means.max(0) - means.min(0)))
                ice = block[:, j].reshape(G_, m).T
            lo = hi = None
        pdp = ice.mean(0)
        inside = [k for k in range(G_) if not beyond[k]]
        swing = float(pdp[inside].max() - pdp[inside].min()) if inside else None
        centred = ice - ice.mean(1, keepdims=True) - (pdp - pdp.mean())
        rec = {"feature": c, "kind": kind,
               "grid": [("(missing)" if v is None else "(unseen)" if v == "__unseen__" else _lab(v)) if kind == "categorical"
                        else float(v) for v in grid],
               "beyond": beyond, "pd": pdp, "lo": lo, "hi": hi, "ice": ice[:min(m, o["ice"])],
               "swing": swing, "spread": float(np.sqrt(np.mean(centred[:, inside] ** 2))) if inside else None,
               "classes": classes}
        if kind == "numeric":
            v = pd.to_numeric(S.X[c], errors="coerce").dropna().to_numpy(float)
            rec["range"] = [float(v.min()), float(v.max())]
            rec["rug"] = np.quantile(v, np.linspace(0, 1, 41)).tolist()
            inside_pd = pdp[inside]
            rec["direction"] = float(np.sign(inside_pd[-1] - inside_pd[0])) if len(inside_pd) > 1 else 0.0
            edge_lo, edge_hi = pdp[inside[0]], pdp[inside[-1]]
            far_lo, far_hi = pdp[0], pdp[-1]
            rec["beyond_change"] = [float(far_lo - edge_lo), float(far_hi - edge_hi)]
        else:
            cnt = S.X[c].map(_lab).value_counts()
            rec["counts"] = [int(S.X[c].isna().sum()) if g == "(missing)" else 0 if g == "(unseen)" else int(cnt.get(g, 0))
                             for g in rec["grid"]]
        out.append(rec)
    _placebo_effects(S, ff, rows, out)
    _slopes(S, ff, rows, out)
    return {"rows": label, "target": "median (q500)" if S.task == "regression" else
            (f"P({S.positive})" if S.binary else "probability of the most moved class"),
            "features": out}


# ------------------------------------------------------------------------------------------ calibration, residuals, segments
def _calibration(S) -> dict:
    if S.oof is None:
        raise Gap("cross-validation did not run")
    m = S.oof_mask
    y, oof = S.y[m], S.oof[m]
    if S.task == "regression":
        curve = []
        for p in (0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 0.95, 0.98):
            lo, hi = _central(oof, p)
            k = int(np.sum((y >= lo) & (y <= hi)))
            a, b = _wilson(k, len(y))
            curve.append({"nominal": p, "observed": k / len(y), "lo": a, "hi": b})
        pit = (oof < y[:, None]).mean(1)
        hist = np.histogram(pit, bins=20, range=(0, 1))[0] / len(pit)
        ks = float(np.max(np.abs(np.sort(pit) - (np.arange(1, len(pit) + 1) - 0.5) / len(pit))))
        lo, hi = _central(oof, 0.8)
        width = hi - lo
        order = np.argsort(width, kind="stable")
        by_width = []
        for b in np.array_split(order, 10):
            if len(b):
                inside = (y[b] >= lo[b]) & (y[b] <= hi[b])
                by_width.append({"width": float(width[b].mean()), "cover80": float(inside.mean()), "n": len(b)})
        below, above = float(np.mean(y < oof[:, 49])), float(np.mean(y > oof[:, 949]))
        return {"kind": "regression", "curve": curve, "pit": hist, "ks": ks, "n": len(y), "by_width": by_width,
                "tails": {"below_q050": below, "above_q950": above}}
    if S.binary:
        pi = S.labels.index(S.positive)
        p, yb = oof[:, pi], (y == S.positive).astype(float)
        order = np.argsort(p, kind="stable")
        bins = []
        for b in np.array_split(order, 10):
            if len(b):
                k = int(yb[b].sum())
                a, c = _wilson(k, len(b))
                bins.append({"p": float(p[b].mean()), "observed": k / len(b), "lo": a, "hi": c, "n": len(b)})
        slope = intercept = None
        try:
            from sklearn.linear_model import LogisticRegression
            lg = np.log(np.clip(p, 1e-6, 1 - 1e-6) / (1 - np.clip(p, 1e-6, 1 - 1e-6)))
            lr = LogisticRegression(C=1e6, max_iter=2000).fit(lg[:, None], yb)
            slope, intercept = float(lr.coef_[0, 0]), float(lr.intercept_[0])
        except Exception:  # noqa: BLE001
            pass
        hist = {lab: np.histogram(p[y == lab], bins=20, range=(0, 1))[0].tolist() for lab in S.labels}
        return {"kind": "binary", "positive": S.positive, "bins": bins, "ece": _ece(p, yb), "slope": slope,
                "intercept": intercept, "base_rate": float(yb.mean()), "mean_p": float(p.mean()), "n": len(y),
                "hist": hist}
    conf, corr = oof.max(1), (np.array(S.labels, object)[oof.argmax(1)] == y).astype(float)
    order = np.argsort(conf, kind="stable")
    bins = [{"p": float(conf[b].mean()), "observed": float(corr[b].mean()), "n": len(b)}
            for b in np.array_split(order, 10) if len(b)]
    return {"kind": "multiclass", "bins": bins, "ece": _ece(conf, corr), "n": len(y)}


def _residuals(S) -> dict:
    if S.oof is None:
        raise Gap("cross-validation did not run")
    m = np.flatnonzero(S.oof_mask)
    take = m if len(m) <= 1500 else np.sort(S.rng.choice(m, 1500, replace=False))
    if S.task == "regression":
        med, lo, hi = S.oof[take, 499], S.oof[take, 99], S.oof[take, 899]
        order = np.argsort(S.oof[m, 499], kind="stable")
        bins = []
        for b in np.array_split(order, 10):
            ii = m[b]
            if len(ii):
                bins.append({"pred": float(S.oof[ii, 499].mean()), "obs": float(S.y[ii].mean()),
                             "bias": float((S.y[ii] - S.oof[ii, 499]).mean()), "n": len(ii)})
        return {"kind": "regression", "points": {"pred": med, "obs": S.y[take], "lo": lo, "hi": hi}, "bins": bins}
    p = S.oof[take][:, S.labels.index(S.positive)] if S.binary else S.oof[take].max(1)
    return {"kind": "classification", "points": {"p": p, "y": [str(v) for v in S.y[take]]}}


def _segments(S) -> dict:
    if S.oof is None:
        raise Gap("cross-validation did not run")
    m = np.flatnonzero(S.oof_mask)
    y, oof = S.y[m], S.oof[m]
    X = S.X.iloc[m].reset_index(drop=True)
    if S.task == "regression":
        err = np.abs(y - oof[:, 499])
        res = y - oof[:, 499]
        lo, hi = _central(oof, 0.8)
        cov = (y >= lo) & (y <= hi)
        overall = float(err.mean())
    else:
        idx = {lab: i for i, lab in enumerate(S.labels)}
        yi = np.array([idx.get(v, 0) for v in y])
        err = -np.log(np.clip(oof[np.arange(len(yi)), yi], 1e-12, 1))
        overall = float(err.mean())
        res = cov = None
    min_n = max(20, int(0.01 * len(y)))
    out = []
    for c in S.feats:
        if c in S.cat:
            key = X[c].map(lambda v: _lab(v) or "(missing)")
            if key.nunique() > 50:
                continue
        elif c in S.num:
            v = pd.to_numeric(X[c], errors="coerce")
            if v.nunique() <= 5:
                key = v.map(lambda t: "(missing)" if pd.isna(t) else _g(t))
            else:
                try:
                    q = pd.qcut(v, 5, duplicates="drop")
                    key = q.map(lambda iv: "(missing)" if pd.isna(iv) else f"{_g(iv.left)} to {_g(iv.right)}").astype(object)
                except ValueError:
                    continue
        else:
            continue
        key = key.to_numpy(object)
        for lev in pd.unique(key):
            sel = key == lev
            k = int(sel.sum())
            if k < min_n:
                continue
            rec = {"feature": c, "level": str(lev), "n": k, "error": float(err[sel].mean()),
                   "ratio": float(err[sel].mean() / overall) if overall > 0 else None}
            if S.task == "regression":
                rec["bias"] = float(res[sel].mean())
                rec["cover80"] = float(cov[sel].mean())
            else:
                rec["rate"] = float(np.mean(y[sel] == S.positive)) if S.binary else None
                rec["mean_p"] = float(oof[sel][:, S.labels.index(S.positive)].mean()) if S.binary else None
            out.append(rec)
    out.sort(key=lambda r: -(r["ratio"] or 0))
    return {"metric": "MAE" if S.task == "regression" else "log loss", "overall": overall, "min_n": min_n,
            "segments": out[:200]}


# ------------------------------------------------------------------------------------------ query rows
def _shift(S) -> dict:
    """Where the query rows sit relative to the context: the model squashes values beyond the context
    (ClipSigma at about 4 sd, log), scores unseen categories like missing ones, and ignores columns that
    were constant in the context."""
    if S.query is None or not len(S.query):
        raise Gap("no query rows passed (query=...)")
    q = S.query
    rows = []
    any_out = np.zeros(len(q), bool)
    for c in S.feats:
        if c not in q:
            continue
        rec = {"feature": c, "stype": S.stype[c], "missing_ctx": float(S.X[c].isna().mean()),
               "missing_query": float(q[c].isna().mean())}
        if c in S.num:
            v, w = pd.to_numeric(S.X[c], errors="coerce"), pd.to_numeric(q[c], errors="coerce")
            lo, hi, mu, sd = v.min(), v.max(), v.mean(), v.std(ddof=0)
            out_mask = ((w < lo) | (w > hi)).to_numpy()
            z = ((w - mu) / sd).abs() if sd > 0 else pd.Series(np.zeros(len(w)))
            beyond = (z > 4).to_numpy()
            any_out |= out_mask
            rec.update(outside=float(out_mask.mean()), beyond_clip=float(np.nanmean(beyond)) if len(beyond) else 0.0,
                       max_z=float(np.nanmax(z)) if len(z) and np.isfinite(np.nanmax(z)) else None,
                       ctx_range=[float(lo), float(hi)], query_range=[float(w.min()), float(w.max())] if w.notna().any() else None,
                       constant_ctx=bool(v.nunique() <= 1), varies_query=bool(w.nunique() > 1 or (v.nunique() == 1 and w.dropna().ne(v.dropna().iloc[0]).any())))
            rec["auc"] = _auc(np.r_[np.zeros(v.notna().sum()), np.ones(w.notna().sum())], np.r_[v.dropna(), w.dropna()])
        elif c in S.cat:
            seen = set(S.X[c].map(_lab).dropna())
            ql = q[c].map(_lab)
            uns = ql.notna() & ~ql.isin(seen)
            any_out |= uns.to_numpy()
            rec.update(unseen=float(uns.mean()), unseen_levels=sorted(set(ql[uns]))[:8],
                       constant_ctx=bool(len(seen) <= 1))
        rows.append(rec)
    for r in rows:
        if r.get("auc") is not None:
            r["shift"] = abs(r["auc"] - 0.5) * 2
    adv = None
    try:
        from sklearn.ensemble import HistGradientBoostingClassifier
        from sklearn.model_selection import cross_val_predict
        both = pd.concat([S.X[S.num].assign(_q=0), q[[c for c in S.num if c in q]].assign(_q=1)], ignore_index=True)
        if S.num and len(q) >= 20:
            lab = both.pop("_q").to_numpy()
            pr = cross_val_predict(HistGradientBoostingClassifier(max_iter=100, random_state=0), both, lab, cv=3,
                                   method="predict_proba")[:, 1]
            adv = _auc(lab == 1, pr)
    except Exception:  # noqa: BLE001
        adv = None
    dup = float(S.ctx.duplicated().mean())
    rows.sort(key=lambda r: -(r.get("outside") or r.get("unseen") or 0))
    return {"n_query": len(q), "rows_any_outside": float(any_out.mean()), "adversarial_auc": adv,
            "context_duplicates": dup, "features": rows}


def _query(S) -> dict:
    if S.query is None or not len(S.query):
        raise Gap("no query rows passed (query=...)")
    out = S.predict(S.fit, S.query)
    rec = {"n": len(S.query)}
    if S.task == "regression":
        med = out[:, 499]
        lo, hi = _central(out, 0.8)
        rec["median_hist"] = np.histogram(med, bins=24)
        rec["width80"] = {"median": float(np.median(hi - lo)), "p90": float(np.quantile(hi - lo, 0.9))}
        ctx_lo, ctx_hi = float(np.nanmin(S.y)), float(np.nanmax(S.y))
        rec["target_range"] = [ctx_lo, ctx_hi]
        rec["median_at_edge"] = float(np.mean((med > ctx_hi - 0.02 * (ctx_hi - ctx_lo)) | (med < ctx_lo + 0.02 * (ctx_hi - ctx_lo))))
    else:
        rec["class_shares"] = {lab: float(np.mean(out.argmax(1) == j)) for j, lab in enumerate(S.labels)}
        if S.binary:
            rec["p_hist"] = np.histogram(out[:, S.labels.index(S.positive)], bins=20, range=(0, 1))[0]
    truth = S.truth
    if truth is None and S.target in S.query and S.query[S.target].notna().any():
        truth = S.query[S.target]
    if truth is not None:
        t = pd.Series(np.asarray(truth)).reset_index(drop=True)
        keep = t.notna().to_numpy()
        if S.task == "regression":
            tv = t.to_numpy(float)
            rec["test"] = _reg_metrics(tv[keep], out[keep], train_mean=float(np.mean(S.y)))
            rec["test"]["outside_target_range"] = float(np.mean((tv[keep] < np.nanmin(S.y)) | (tv[keep] > np.nanmax(S.y))))
        else:
            rec["test"] = _cls_metrics(t.map(_lab).to_numpy(object)[keep], out[keep], S.labels, S.positive)
        rec["test_n"] = int(keep.sum())
    S.query_out = out
    return rec


# ------------------------------------------------------------------------------------------ refine
def _processing(S) -> dict:
    """What the fitted recipe did to each column, read from the model's cache."""
    c = S.fit.cache
    if not c or "recipe_execution" not in c:
        raise Gap("this Fit holds no fitted cache (released, or made without fit())")
    rex = c["recipe_execution"]
    members = int(getattr(rex, "num_members", 0) or getattr(rex, "_num_estimators", 0) or 0)
    final = []
    for b in range(int(c.get("num_batches", 0))):
        for s in c[b]["x_schemas"]:
            final.append([str(x) for cols in s.columns.values() for x in cols])
    num_in = [x for x in S.feats if S.stype[x] == "numerical"]
    cat_in = [x for x in S.feats if S.stype[x] == "categorical"]
    info = {"members": members or len(final), "final_columns": final, "transform": [], "signs": [],
            "dropped": [], "count_columns": [], "categories": {}, "clip": {}}
    try:
        import itertools
        mods = list(itertools.chain(rex.recipe._features.named_modules(prefix="features")))
        for name, mod in mods:
            cls = type(mod).__name__
            branch = "numerical" if ".numerical." in name else "categorical" if ".categorical." in name else None
            if cls == "DropConstantColumns" and branch:
                cols = num_in if branch == "numerical" else cat_in
                kept = set(mod._kept_indices[0]) if mod._kept_indices else set(range(len(cols)))
                if branch == "numerical":
                    info["dropped"] += [cols[i] for i in range(len(cols)) if i not in kept]
                    S._num_kept = [cols[i] for i in sorted(kept)]
            elif cls == "Choice" and branch == "numerical":
                info["transform"] = [TRANSFORMS[i] if i < len(TRANSFORMS) else str(i) for i in mod._option_ids]
            elif cls == "FlipSign":
                kept = getattr(S, "_num_kept", num_in)
                for k in range(len(mod._signs)):
                    t = getattr(mod._signs, str(k)).flatten().tolist()
                    info["signs"].append({kept[i]: int(t[i]) for i in range(min(len(kept), len(t)))})
            elif cls == "AddCategoryCounts":
                info["count_columns"] += list(getattr(mod.processor if hasattr(mod, "processor") else mod, "_columns", ()))
            elif cls == "AlignCategories":
                cats = getattr(mod, "_categories", None)
                if cats is not None and len(cat_in):
                    sub = getattr(cats, "0", None)
                    if sub is not None:
                        for j, col in enumerate(cat_in):
                            arr = getattr(sub, str(j), None)
                            if arr is not None:
                                vals = arr.tolist() if hasattr(arr, "tolist") else list(arr)
                                info["categories"][col] = {"levels": len(vals), "first": [str(v) for v in vals[:6]]}
            elif cls == "EnsembleProcessorAdapter" and branch == "numerical" and type(getattr(mod, "processor", None)).__name__ == "Standardize" and ".options." not in name:
                p = mod.processor
                kept = getattr(S, "_num_kept", num_in)
                mean, scale = p.mean.flatten().tolist(), p.scale.flatten().tolist()
                for i, col in enumerate(kept[:len(mean)]):
                    info["clip"][col] = {"mean": mean[i], "sd": scale[i], "lo": mean[i] - 4 * scale[i], "hi": mean[i] + 4 * scale[i]}
    except Exception as error:  # noqa: BLE001
        info["read_error"] = f"{type(error).__name__}: {str(error)[:200]}"
    info["count_columns"] = sorted(set(info["count_columns"]))
    rows = []
    for col in S.feats:
        r = {"feature": col, "stype": S.stype[col], "dtype": str(S.X[col].dtype),
             "missing": float(S.X[col].isna().mean()), "unique": int(S.X[col].nunique())}
        r["dropped"] = col in info["dropped"]
        r["count_column"] = col in info["count_columns"]
        if col in info["clip"]:
            r["clip"] = info["clip"][col]
        if col in info["categories"]:
            r["levels"] = info["categories"][col]["levels"]
        if col in S.num:
            v = pd.to_numeric(S.X[col], errors="coerce").dropna().to_numpy(float)
            if len(v):
                med = np.median(v)
                mad = 1.4826 * np.median(np.abs(v - med))
                r["extreme"] = int(np.sum(np.abs(v - med) > 10 * mad)) if mad > 0 else 0
                r["range"] = [float(v.min()), float(v.max())]
            if 1 < r["unique"] <= 10 and r["stype"] == "numerical":
                r["few_values"] = True
            if r["unique"] == len(S.X) and len(S.X) > 20 and len(v) and np.all(np.mod(v, 1) == 0):
                r["unique_per_row"] = True                              # integer, one value per row: an id
        elif r["unique"] == len(S.X) and len(S.X) > 20:
            r["unique_per_row"] = True
        rows.append(r)
    info["columns"] = rows
    info["n_rows"], info["n_features"] = len(S.X), len(S.feats)
    info["select_cap"] = 500
    info["processed_width"] = max((len(f) for f in final), default=0)
    return info


def _curve(S) -> dict:
    o = S.o
    if not o["curve"] or S.oof is None:
        raise Gap("not run at this budget" if not o["curve"] else "cross-validation did not run")
    nf = min(int(o["curve_folds"]), len(S.folds))
    # time-ordered folds: use the latest ones, which test the rows most like the query period (a recent break
    # shows only there); the earliest folds train on the oldest block alone
    use = list(range(len(S.folds)))[-nf:] if S.time is not None else list(range(nf))
    pts = []
    for frac in o["curve"]:
        for i in use:
            tr, te = S.folds[i]
            k = max(20, int(round(frac * len(tr))))
            if S.time is not None:
                sub = tr[np.argsort(S.time[tr], kind="stable")][-k:]
            else:
                sub = np.sort(S.rng.choice(tr, k, replace=False))
            ff = S.fit.refit(S.ctx.iloc[sub])
            out = S.predict(ff, S.X.iloc[te])
            ff.release()
            rec = {"fraction": frac, "fold": i + 1, "rows": k, "Kumo": S.score(S.y[te], out)}
            try:
                b = _baselines(S, sub, S.X.iloc[te])
                name = "gradient boosting" if "gradient boosting" in b else None
                if name:
                    rec[name] = _base_metrics(S, name, S.y[te], b[name], float(np.mean(S.y[sub])) if S.task == "regression" else None).get(S.primary)
            except Exception:  # noqa: BLE001
                pass
            pts.append(rec)
    for i in use:
        tr, te = S.folds[i]
        out = S.oof[te]
        rec = {"fraction": 1.0, "fold": i + 1, "rows": len(tr), "Kumo": S.score(S.y[te], out)}
        if "gradient boosting" in S.base_oof:
            rec["gradient boosting"] = _base_metrics(S, "gradient boosting", S.y[te], S.base_oof["gradient boosting"][te],
                                                     float(np.mean(S.y[tr])) if S.task == "regression" else None).get(S.primary)
        pts.append(rec)
    summ = []
    for frac in sorted({p["fraction"] for p in pts}):
        sel = [p for p in pts if p["fraction"] == frac]
        v = [p["Kumo"] for p in sel if p["Kumo"] is not None]
        g = [p.get("gradient boosting") for p in sel if p.get("gradient boosting") is not None]
        summ.append({"fraction": frac, "rows": int(np.mean([p["rows"] for p in sel])), "Kumo": float(np.mean(v)) if v else None,
                     "Kumo_se": float(np.std(v, ddof=1) / math.sqrt(len(v))) if len(v) > 1 else None,
                     "gradient boosting": float(np.mean(g)) if g else None})
    # paired gain of the full context over the largest subsample, per fold
    big = max(o["curve"])
    gains = []
    for i in use:
        a = [p["Kumo"] for p in pts if p["fraction"] == 1.0 and p["fold"] == i + 1]
        b = [p["Kumo"] for p in pts if p["fraction"] == big and p["fold"] == i + 1]
        if a and b and a[0] is not None and b[0] is not None:
            gains.append((a[0] - b[0]) if S.higher else (b[0] - a[0]))
    g = {"from": big, "mean": float(np.mean(gains)) if gains else None,
         "se": float(np.std(gains, ddof=1) / math.sqrt(len(gains))) if len(gains) > 1 else None, "folds": len(gains)}
    order = (f"most recent rows kept, on the latest {nf} time-ordered folds" if S.time is not None
             else "random subsample of each fold's training rows")
    return {"metric": S.primary, "higher_better": S.higher, "points": pts, "summary": summ, "gain_full": g, "how": order}


def _stability(S) -> dict:
    o = S.o
    if S.fold0 is None:
        raise Gap("cross-validation did not run")
    ff, te = S.fold0
    tr = S.folds[getattr(S, "keep", 0)][0]
    take = te if len(te) <= 2000 else np.sort(S.rng.choice(te, 2000, replace=False))
    base_out = S.oof[take]
    rec = {"rows": len(take), "metric": S.primary, "higher_better": S.higher, "seeds": [], "estimators": None,
           "refresh": None}
    seed0 = S.fit.settings.get("seed", 0) or 0
    rec["seeds"].append({"seed": seed0, "score": S.score(S.y[take], base_out)})
    points = [S.point(base_out)]
    for k in range(o["seeds"]):
        f2 = S.fit.refit(S.ctx.iloc[tr], seed=int(seed0) + 1 + k)
        out = S.predict(f2, S.X.iloc[take])
        f2.release()
        points.append(S.point(out))
        rec["seeds"].append({"seed": int(seed0) + 1 + k, "score": S.score(S.y[take], out)})
    if len(points) > 1:
        sd = np.std(np.vstack(points), axis=0, ddof=1)
        rec["row_sd"] = {"mean": float(sd.mean()), "p95": float(np.quantile(sd, 0.95)), "max": float(sd.max())}
        sc = [s["score"] for s in rec["seeds"] if s["score"] is not None]
        rec["score_sd"] = float(np.std(sc, ddof=1)) if len(sc) > 1 else None
    if o["refresh"]:
        sub = np.sort(S.rng.choice(tr, int(0.9 * len(tr)), replace=False))
        f3 = S.fit.refit(S.ctx.iloc[sub])
        out = S.predict(f3, S.X.iloc[take])
        f3.release()
        d = np.abs(S.point(out) - points[0])
        rec["refresh"] = {"share": 0.9, "score": S.score(S.y[take], out), "mean": float(d.mean()),
                          "p95": float(np.quantile(d, 0.95)), "max": float(d.max())}
    if o["estimators"]:
        ne = int(S.fit.settings.get("num_estimators", 1) or 1)
        alt = 4 if ne == 1 else 1
        t0 = time.perf_counter()
        f4 = S.fit.refit(S.ctx.iloc[tr], num_estimators=alt)
        out = S.predict(f4, S.X.iloc[take])
        secs = time.perf_counter() - t0
        f4.release()
        d = np.abs(S.point(out) - points[0])
        rec["estimators"] = {"current": ne, "alternative": alt, "score": S.score(S.y[take], out),
                             "seconds": round(secs, 2), "row_change": float(d.mean())}
    return rec


def _tune_tables() -> dict:
    """The settings tables of reference/tune.md (each row with its claims and their statuses)."""
    p = SKILL / "reference" / "tune.md"
    out, cur = {}, None
    if not p.exists():
        return out
    for line in p.read_text().splitlines():
        h = re.match(r"##\s+(.*?)\s+settings\s*$", line)
        if h:
            cur = h.group(1)
            out[cur] = []
            continue
        if line.startswith("## "):
            cur = None
        if cur and line.startswith("|") and not re.match(r"\|\s*-", line) and "Setting" not in line:
            cells = [x.strip() for x in line.strip().strip("|").split("|")]
            text = " | ".join(cells)
            claims = []
            for grp in re.findall(r"\[claim:\s*([^\]]+)\]", text):
                for tok in grp.split(","):
                    tok = tok.strip()
                    if tok:
                        cid, _, status = tok.partition("=")
                        claims.append({"id": cid.strip(), "status": status.strip() or "verified"})
            ev = re.sub(r"\s*\[claim:[^\]]+\]", "", cells[3] if len(cells) > 3 else "")
            tick = lambda t: t.replace("`", "")
            out[cur].append({"setting": tick(cells[0]), "where": tick(cells[1]) if len(cells) > 1 else "",
                             "default": tick(cells[2]) if len(cells) > 2 else "", "evidence": tick(ev), "claims": claims})
    return out


def _knobs_tab(S, P) -> dict:
    tables = _tune_tables().get("Kumo Tabular", [])
    st = P.get("stability") or {}
    cur = P.get("curve") or {}
    proc = P.get("processing") or {}
    s = S.fit.settings
    current = {"Context rows": f"{len(S.ctx):,} rows", "Pooling": "", "Target": S.target,
               "Features": f"{len(S.feats)} columns", "num_estimators": str(s.get("num_estimators")),
               "size": str(s.get("size")), "generator": f"seed {s.get('seed')}", "device": str(s.get("device")),
               "Class balance": (", ".join(f"{k} {v:.0%}" for k, v in pd.Series(S.y).value_counts(normalize=True).items())
                                 if S.task == "classification" else "")}
    here = {}
    g = cur.get("gain_full") or {}
    if g.get("mean") is not None:
        here["Context rows"] = (f"{_g(g['mean'])} {S.primary} better with all rows than with {_pct(g['from'])} "
                                f"(SE {_g(g['se'])}, {g['folds']} folds)")
    est = st.get("estimators")
    if est and est.get("score") is not None and st.get("seeds"):
        d = est["score"] - st["seeds"][0]["score"]
        here["num_estimators"] = (f"{est['alternative']} estimators: {S.primary} {_g(est['score'])} against "
                                  f"{_g(st['seeds'][0]['score'])} (change {_g(d)}; seed SD {_g(st.get('score_sd'))})")
    if st.get("score_sd") is not None:
        here["generator"] = (f"{len(st['seeds'])} seeds: {S.primary} SD {_g(st['score_sd'])}; per-row SD of the "
                             f"prediction {_g(st['row_sd']['mean'])} (p95 {_g(st['row_sd']['p95'])})")
    if proc.get("transform"):
        here["num_estimators"] = (here.get("num_estimators", "") + ("; " if here.get("num_estimators") else "") +
                                  "numeric transforms in use: " + ", ".join(proc["transform"]))
    rows = []
    for r in tables:
        rows.append({**r, "current": current.get(r["setting"], ""), "here": here.get(r["setting"], "")})
    return {"family": "Kumo Tabular", "rows": rows}


def _next_tab(S, P) -> list:
    """Rule-based next steps; each names the number behind it and the claim when one exists."""
    out = []
    acc, imp, cur, st = P.get("accuracy"), P.get("importance"), P.get("curve"), P.get("stability")
    proc, sh, cal = P.get("processing") or {}, P.get("shift"), P.get("calibration")
    card = P.get("identity") or {}
    ordered = (P.get("meta") or {}).get("row_order")
    if ordered:
        out.append({"level": "check", "text": f"{ordered[0].upper() + ordered[1:]} and these folds are shuffled, so each held-out row is "
                    "scored from its neighbours in time. On a real quarterly table such a report claimed a win over its best "
                    "baseline at all 16 origins and read half the error of time-ordered folds, which read about twice the error "
                    "of the next 12 quarters. Pass time= to see both; for a forecast of one series use tools/series.py: "
                    "backtest(), which scores recent rolling origins by horizon against simple forecasts.",
                    "claim": "rep-real-shuffled-claims-win"})
    elif S.time is not None:
        out.append({"level": "note", "text": "These folds are time-ordered: each trains on less history than the fitted model. On a "
                    "real quarterly table they read about twice the error of the next 12 quarters and claimed a win over the best "
                    "baseline at 2 of 16 origins (shuffled folds: 16 of 16). For a forecast of one series use tools/series.py: "
                    "backtest().", "claim": "rep-real-time-folds-not-optimistic"})
    if acc and acc.get("best_baseline"):
        best = next(p for p in acc["paired"] if p["baseline"] == acc["best_baseline"])
        lo, hi = best.get("lo"), best.get("hi")
        worse = (hi is not None and hi < 0) if S.higher else (lo is not None and lo > 0)
        if worse:
            out.append({"level": "act", "text": f"{best['baseline'].capitalize()} beats Kumo on these folds ({acc['primary']} gap {_g(best['diff'])}, "
                        f"95% interval {_g(lo)} to {_g(hi)}). Use it, or fix the features before quoting Kumo.", "claim": "guards-tested"})
    if imp:
        dead = [r["feature"] for r in imp["features"] if r["max"] <= 0]
        if dead:
            out.append({"level": "try", "text": f"Shuffling {', '.join(dead[:6])} never hurt the score on any fold: try the model without "
                        "them (one change at a time, on validation folds).", "claim": None})
    if cur and cur.get("gain_full", {}).get("mean") is not None:
        g = cur["gain_full"]
        if g["se"] and g["mean"] > 2 * g["se"]:
            out.append({"level": "try", "text": f"The score still improves from {_pct(g['from'])} to all of the context "
                        f"({_g(g['mean'])} per fold, SE {_g(g['se'])}): more rows of the same kind are likely to help.",
                        "claim": "tab-context-more"})
        elif g["se"] and abs(g["mean"]) <= 2 * g["se"]:
            out.append({"level": "note", "text": f"Going from {_pct(g['from'])} of the rows to all of them changed the score by "
                        f"{_g(g['mean'])} (SE {_g(g['se'])}): the context size is not what limits this model.", "claim": None})
        if S.time is not None and cur.get("summary"):
            summ = [r for r in cur["summary"] if r.get("Kumo") is not None]
            best = (max if cur["higher_better"] else min)(summ, key=lambda r: r["Kumo"]) if summ else None
            full = next((r for r in summ if r["fraction"] == 1.0), None)
            if best and full and best["fraction"] < 1.0:
                out.append({"level": "check", "text": f"On the latest time-ordered folds the most recent {_pct(best['fraction'])} of the "
                            f"training rows scored {_g(best['Kumo'])} against {_g(full['Kumo'])} with all of them: the older rows may "
                            "follow other rules (a break or drift). Compare a recent window on validation before using all the history.",
                            "claim": "tab-context-break"})
    dups = int(S.ctx[S.feats + [S.target]].duplicated().sum())
    if dups:
        out.append({"level": "check", "text": f"{dups:,} context rows ({_pct(dups / len(S.ctx))}) repeat another row exactly, features "
                    "and target. If they are the same record twice (a join, an append run twice), drop them and refit: duplicated "
                    "records lowered AUROC here; if they are distinct cases with the same values, keep them.",
                    "claim": "tab-duplicates-any"})
    eff = P.get("effects") or {}
    noisy = [e["feature"] for e in eff.get("features", []) if e.get("within_noise")]
    if noisy:
        out.append({"level": "check", "text": f"{', '.join(noisy)} {'moves' if len(noisy) == 1 else 'move'} the prediction no more than twice as "
                    "much as the same column shuffled in the context: do not read those curves as effects; check a driver's "
                    "sign with sign_check (its placebo band) before any scenario.", "claim": "tab-sign-placebo-null"})
    extreme = [c["feature"] for c in proc.get("columns", []) if c.get("extreme")]
    ne = int(S.fit.settings.get("num_estimators", 1) or 1)
    if extreme and ne < 4:
        out.append({"level": "act", "text": f"{', '.join(extreme[:5])} hold values more than 10 robust SDs from the median. "
                    "With one estimator only the identity transform runs, so a few extreme values can dominate: "
                    "clip or log them, or use num_estimators=4 (which adds the power, robust and rank transforms).", "claim": None})
    dropped = proc.get("dropped") or []
    if dropped:
        out.append({"level": "note", "text": f"{', '.join(dropped)} {'is' if len(dropped) == 1 else 'are'} constant in the context and dropped by the model: "
                    "a query value that differs has no effect.", "claim": None})
    few = [c["feature"] for c in proc.get("columns", []) if c.get("few_values")]
    if few:
        out.append({"level": "check", "text": f"{', '.join(few[:5])} {'has' if len(few) == 1 else 'have'} 10 or fewer distinct numbers and "
                    f"{'was' if len(few) == 1 else 'were'} read as numerical: if they are codes, declare them categorical "
                    "(overrides={...: 'categorical'}).", "claim": None})
    ids = [c["feature"] for c in proc.get("columns", []) if c.get("unique_per_row")]
    if ids:
        out.append({"level": "check", "text": f"{', '.join(ids)} {'has' if len(ids) == 1 else 'have'} a different value on every row: an identifier carries no pattern, drop it.", "claim": None})
    sc = card.get("scope") or {}
    if sc.get("rows") and len(S.ctx) > sc["rows"]:
        out.append({"level": "act", "text": f"{len(S.ctx):,} context rows exceed the pretraining scope ({sc['rows']:,}): subsample "
                    "the most relevant rows or validate the full context against a subsample.", "claim": "cap-cards-current"})
    if sc.get("columns") and len(S.feats) > sc["columns"]:
        out.append({"level": "check", "text": f"{len(S.feats)} features exceed the pretraining scope ({sc['columns']} columns).",
                    "claim": "cap-cards-current"})
    if sh:
        worst = [f for f in sh["features"] if (f.get("outside") or 0) > 0.05 or (f.get("unseen") or 0) > 0.05]
        if worst:
            w = worst[0]
            share = w.get("outside") if w.get("outside") is not None else w.get("unseen")
            what = "outside the context range" if w.get("outside") is not None else "with categories the context never had"
            out.append({"level": "act", "text": f"{_pct(share)} of query rows have {w['feature']} {what}. The model squashes values "
                        "beyond the context (and scores unseen categories like missing ones), so these predictions flatten at the edge: "
                        "add context rows that cover them, or treat them as out of scope.", "claim": None})
    if cal and cal.get("kind") == "regression":
        c80 = next((c for c in cal["curve"] if c["nominal"] == 0.8), None)
        if c80 and c80["hi"] is not None and (c80["hi"] < 0.8 or c80["lo"] > 0.8):
            out.append({"level": "check", "text": f"The 80% band held {_pct(c80['observed'])} of held-out rows (95% interval "
                        f"{_pct(c80['lo'])} to {_pct(c80['hi'])}): {'too narrow' if c80['hi'] < 0.8 else 'too wide'}. "
                        "Recalibrate on held-out rows before quoting bands.", "claim": "tab-quantile-coverage"})
    if cal and cal.get("kind") == "binary" and cal.get("ece") is not None and cal["ece"] > 0.05:
        out.append({"level": "check", "text": f"Calibration error {_g(cal['ece'])} on held-out rows: recalibrate (isotonic on held-out "
                    "rows) before reading probabilities as rates.", "claim": None})
    if st and st.get("score_sd") and acc and acc.get("best_baseline"):
        best = next(p for p in acc["paired"] if p["baseline"] == acc["best_baseline"])
        if best["diff"] is not None and abs(best["diff"]) < 2 * st["score_sd"]:
            out.append({"level": "check", "text": f"The gap to {best['baseline']} ({_g(best['diff'])}) is within two seed SDs "
                        f"({_g(st['score_sd'])}): average several seeds or estimators before choosing.", "claim": "tab-estimators"})
    if S.task == "classification" and S.binary:
        rate = float(np.mean(S.y == S.positive))
        if rate < 0.05:
            out.append({"level": "note", "text": f"The positive class is {_pct(rate, 1)} of the context. Keep the natural balance: "
                        "duplicating positives lowered AUROC in this skill's tests.", "claim": "tab-duplicates-hurt"})
    return out


# ------------------------------------------------------------------------------------------ monitoring
def _ref_numeric(v: np.ndarray, bins=10) -> dict:
    v = v[np.isfinite(v)]
    edges = np.unique(np.quantile(v, np.linspace(0, 1, bins + 1)[1:-1])) if len(v) else np.array([])
    idx = np.searchsorted(edges, v, side="right")
    ref = np.bincount(idx, minlength=len(edges) + 1) / max(1, len(v))
    return {"edges": edges.tolist(), "ref": ref.tolist(), "min": float(v.min()) if len(v) else None,
            "max": float(v.max()) if len(v) else None, "mean": float(v.mean()) if len(v) else None,
            "sd": float(v.std()) if len(v) else None, "n": int(len(v))}


def _ref_categorical(s: pd.Series, top=30) -> dict:
    lab = s.map(_lab).dropna()
    vc = lab.value_counts(normalize=True)
    keep = [k for k, v in vc.items() if v >= 0.01][:top]
    other = float(1 - vc[keep].sum()) if len(vc) else 0.0
    counts = lab.value_counts()
    return {"levels": {k: float(vc[k]) for k in keep}, "other": other, "seen": sorted(vc.index.tolist())[:2000],
            "n": int(len(lab)), "singletons": int((counts == 1).sum())}


def _psi(ref, cur):
    ref, cur = np.asarray(ref, float) + 1e-4, np.asarray(cur, float) + 1e-4
    return float(np.sum((cur - ref) * np.log(cur / ref)))


_PSI_NULL: dict = {}


def _psi_threshold(ref, n_ref, n_cur, n_tests, alpha=PSI_ALPHA, sims=4000):
    """The PSI that a batch of n_cur rows from the reference distribution exceeds with probability
    alpha / n_tests, simulated: the true shares are drawn around the reference (it was estimated from
    n_ref rows), then a batch of n_cur rows from them. (The chi-squared approximation
    (1/n_cur + 1/n_ref) * chi2(bins - 1) understates the tail for small batches.)"""
    p = np.asarray(ref, float)
    if n_cur <= 0 or len(p) < 2 or p.sum() <= 0:
        return None
    p = p / p.sum()
    key = (tuple(np.round(p, 6)), int(n_ref), int(n_cur), int(n_tests))
    if key not in _PSI_NULL:
        rng = np.random.default_rng(12345)
        truth = rng.multinomial(max(1, int(n_ref)), p, size=sims) / max(1, int(n_ref))
        cur = np.array([rng.multinomial(int(n_cur), t) for t in truth]) / n_cur
        refv, curv = p + 1e-4, cur + 1e-4
        null = np.sum((curv - refv) * np.log(curv / refv), axis=1)
        _PSI_NULL[key] = float(np.quantile(null, 1 - alpha / max(1, n_tests)))
    return _PSI_NULL[key]


def _range_alarm(k, m, n_ref, n_tests, alpha=PSI_ALPHA, floor=0.01) -> bool:
    """True when k of m new values fall outside the range of n_ref reference values more often than an
    exchangeable sample would: the count above the reference maximum has P(>= j) = prod_{i<j} (m-i)/(n_ref+m-i)
    (the top j of the pooled values are all new), likewise below the minimum; the two tails are convolved.
    A binomial test with rate 2/(n_ref+1) ignores that the new values share one estimated range and fires
    far too often when the reference is small."""
    if m <= 0 or k / m <= floor:
        return False
    j = np.arange(0, min(k, m) + 1)
    log_ge = np.concatenate([[0.0], np.cumsum(np.log((m - j[:-1]) / (n_ref + m - j[:-1])))])   # log P(K >= j)
    ge = np.exp(log_ge)
    pmf = ge - np.r_[ge[1:], 0.0]                       # P(K = j) for j < k; the last cell holds P(K >= k)
    tail = np.convolve(pmf, pmf)[: k].sum()             # P(K_up + K_down < k), tails taken as independent
    return float(1 - tail) < alpha / max(1, n_tests)


def _count_alarm(k, n, p0, n_tests, alpha=PSI_ALPHA, floor=0.01) -> bool:
    """True when k of n rows is both above `floor` and too many for a null rate p0 (binomial tail)."""
    if n <= 0 or k / n <= floor:
        return False
    try:
        from scipy.stats import binom
        return float(binom.sf(k - 1, n, min(max(p0, 1e-9), 1.0))) < alpha / max(1, n_tests)
    except Exception:  # noqa: BLE001
        return k / n > max(floor, 5 * p0)


def _profile_tab(S, P) -> dict:
    feats = {}
    for c in S.feats:
        x = S.X[c]
        if c in S.num or c in S.dates:
            v = (pd.to_datetime(x, errors="coerce").astype("int64").to_numpy(float) / 8.64e13 if c in S.dates
                 else pd.to_numeric(x, errors="coerce").to_numpy(float))
            r = _ref_numeric(v)
            r["kind"] = "numeric"
            r["constant"] = bool(pd.Series(v).nunique() <= 1)
        else:
            r = _ref_categorical(x)
            r["kind"] = "categorical"
            r["constant"] = bool(x.nunique() <= 1)
        r["missing"] = float(x.isna().mean())
        feats[c] = r
    prof = {"kind": "kumo-report-profile", "version": 1, "family": "tabular", "task": S.task, "target": S.target,
            "features": S.feats, "feature_ref": feats, "n_ref": len(S.X), "labels": S.labels, "positive": S.positive,
            "created": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
            "model": {k: (P.get("identity") or {}).get(k) for k in ("model", "settings", "context_sha", "versions")},
            "weights": (P.get("identity") or {}).get("weights"), "primary": S.primary, "higher_better": S.higher,
            "importance": [r["feature"] for r in ((P.get("importance") or {}).get("features") or [])]}
    if S.oof is not None:
        pt = S.point(S.oof[S.oof_mask])
        prof["prediction_ref"] = _ref_numeric(pt)
        prof["prediction_ref"]["what"] = "median (q500)" if S.task == "regression" else (f"P({S.positive})" if S.binary else "top-class probability")
        if S.task == "regression":
            lo, hi = _central(S.oof[S.oof_mask], 0.8)
            prof["prediction_ref"]["width80"] = float(np.median(hi - lo))
        acc = P.get("accuracy") or {}
        fold_sc = [r["models"]["Kumo"].get(S.primary) for r in acc.get("folds", []) if r["models"]["Kumo"].get(S.primary) is not None]
        prof["performance_ref"] = {"metric": S.primary, "overall": (acc.get("overall") or {}).get("Kumo", {}).get(S.primary),
                                   "folds": fold_sc, "sd": float(np.std(fold_sc, ddof=1)) if len(fold_sc) > 1 else None,
                                   "cover80": (acc.get("overall") or {}).get("Kumo", {}).get("cover80")}
    st = P.get("stability") or {}
    prof["noise"] = {"seed_row_sd": (st.get("row_sd") or {}), "refresh_row_change": st.get("refresh"), "score_sd": st.get("score_sd")}
    # golden rows: inputs and exact outputs, replayed by monitor(fit=...) to catch a change of weights or code
    g = S.X.iloc[np.sort(S.rng.choice(len(S.X), min(50, len(S.X)), replace=False))].reset_index(drop=True)
    try:
        out = S.predict(S.fit, g)
        prof["golden"] = {"rows": json.loads(g.to_json(orient="records", date_format="iso", double_precision=15)),
                          "outputs": (out[:, [99, 499, 899]] if S.task == "regression" else out).tolist()}
    except Exception:  # noqa: BLE001
        pass
    return prof


def monitor(profile, rows: pd.DataFrame, *, fit=None, preds=None, truth=None, label: str | None = None) -> dict:
    """One later batch against the saved baseline profile (a dict or the path of report.profile.json).

    Feature drift needs only the rows. With fit=..., the batch is also predicted (prediction drift) and
    the golden rows are replayed (a non-zero change means the weights, code or device changed). Truth
    comes from truth=... or rows[target]; with it the batch is scored against the reference band."""
    prof = json.loads(Path(profile).read_text()) if isinstance(profile, (str, Path)) else profile
    if prof.get("family") == "forecast":
        return _monitor_forecast(prof, rows, label=label)
    n = len(rows)
    feats = [c for c in prof["features"] if c in rows]
    out = {"label": label or dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d %H:%M"), "n": n, "features": [], "alerts": []}
    n_tests = max(1, len(feats))
    for c in feats:
        ref = prof["feature_ref"][c]
        x = rows[c]
        rec = {"feature": c, "kind": ref["kind"], "missing_ref": ref["missing"], "missing": float(x.isna().mean())}
        if ref["kind"] == "numeric":
            v = pd.to_numeric(x, errors="coerce").to_numpy(float) if not pd.api.types.is_datetime64_any_dtype(x) else \
                pd.to_datetime(x, errors="coerce").astype("int64").to_numpy(float) / 8.64e13
            v = v[np.isfinite(v)]
            edges = np.array(ref["edges"])
            cur = np.bincount(np.searchsorted(edges, v, side="right"), minlength=len(edges) + 1) / max(1, len(v))
            rec["psi"] = _psi(ref["ref"], cur) if len(v) else None
            rec["threshold"] = _psi_threshold(ref["ref"], ref["n"], len(v), n_tests)
            if ref["min"] is not None and len(v):
                out_k = int(np.sum((v < ref["min"]) | (v > ref["max"])))
                rec["outside"] = out_k / len(v)
                rec["outside_alarm"] = _range_alarm(out_k, len(v), ref["n"], n_tests)
                sd = ref["sd"] or 0.0
                far_k = int(np.sum((v < ref["min"] - sd) | (v > ref["max"] + sd))) if sd > 0 else 0
                rec["far_outside"] = far_k / len(v)
                rec["far_alarm"] = bool(far_k >= 2 and far_k / len(v) > 0.01)   # where the response fades (K1-23)
                rec["beyond_clip"] = float(np.mean(np.abs(v - ref["mean"]) > 4 * ref["sd"])) if ref["sd"] else 0.0
            rec["varies_now"] = bool(ref.get("constant") and len(np.unique(v)) > 1)
            rec["cur"] = cur.tolist()
        else:
            lab = x.map(_lab).dropna()
            seen = set(ref.get("seen", []))
            uns_k = int((~lab.isin(seen)).sum())
            rec["unseen"] = uns_k / len(lab) if len(lab) else 0.0
            rec["unseen_alarm"] = _count_alarm(uns_k, len(lab), (ref.get("singletons", 0) + 1) / (ref["n"] + 1), n_tests)
            known = lab[lab.isin(seen)]
            levels = list(ref["levels"])
            cnt = known.value_counts()
            cur = np.array([cnt.get(k, 0) for k in levels] + [cnt.drop(levels, errors="ignore").sum()], float)
            refv = np.array([ref["levels"][k] for k in levels] + [ref["other"]], float)
            if cur.sum() > 0:
                cur = cur / cur.sum()
                rec["psi"] = _psi(refv / refv.sum(), cur)
                rec["threshold"] = _psi_threshold(refv, ref["n"], len(known), n_tests)
            rec["varies_now"] = bool(ref.get("constant") and known.nunique() > 1)
        k = int(round(rec["missing"] * n))
        lo, hi = _wilson(k, n)
        rec["missing_changed"] = bool(lo is not None and (ref["missing"] < lo - 0.01 or ref["missing"] > hi + 0.01))
        flags = []
        if rec.get("psi") is not None and rec.get("threshold") is not None and rec["psi"] > rec["threshold"]:
            flags.append("drift" if rec["psi"] >= 0.1 else "small shift")
        if rec.get("far_alarm"):
            flags.append("far outside range")
        elif rec.get("outside_alarm"):
            flags.append("outside range")
        if rec.get("unseen_alarm"):
            flags.append("unseen levels")
        if rec.get("varies_now"):
            flags.append("constant at fit, varies now")
        if rec["missing_changed"]:
            flags.append("missing rate")
        rec["flags"] = flags
        rec["status"] = "alert" if any(f in ("drift", "far outside range", "unseen levels", "constant at fit, varies now") for f in flags) else (
            "watch" if flags else "ok")
        out["features"].append(rec)
    imp = prof.get("importance") or []
    out["features"].sort(key=lambda r: (imp.index(r["feature"]) if r["feature"] in imp else 1e9))
    out["alerts"] = [f"{r['feature']}: {', '.join(r['flags'])}" for r in out["features"] if r["status"] == "alert"]
    # predictions
    pv = None
    if fit is not None:
        S = _Tab(fit, BUDGETS["quick"], None, None, None, None, prof.get("positive"), 0)
        S.labels = prof.get("labels") or S.labels
        o = S.predict(fit, rows)
        pv = S.point(o)
        if prof["task"] == "regression":
            lo80, hi80 = _central(o, 0.8)
            out["width80"] = float(np.median(hi80 - lo80))
            ref_w = (prof.get("prediction_ref") or {}).get("width80")
            out["width_ratio"] = out["width80"] / ref_w if ref_w else None
        gold = prof.get("golden")
        if gold:
            gr = pd.DataFrame(gold["rows"])
            for c in S.dates:
                if c in gr:
                    gr[c] = pd.to_datetime(gr[c], errors="coerce")
            for c in S.feats:
                if c in gr and pd.api.types.is_numeric_dtype(fit.context[c]) and not pd.api.types.is_numeric_dtype(gr[c]):
                    gr[c] = pd.to_numeric(gr[c], errors="coerce")
            go = S.predict(fit, gr)
            go = go[:, [99, 499, 899]] if prof["task"] == "regression" else go
            out["golden_max_change"] = float(np.max(np.abs(go - np.array(gold["outputs"]))))
        S.query_out = o
    elif preds is not None:
        pv = np.asarray(preds, float)
    if pv is not None and prof.get("prediction_ref"):
        ref = prof["prediction_ref"]
        edges = np.array(ref["edges"])
        cur = np.bincount(np.searchsorted(edges, pv, side="right"), minlength=len(edges) + 1) / max(1, len(pv))
        out["prediction"] = {"psi": _psi(ref["ref"], cur), "threshold": _psi_threshold(ref["ref"], ref["n"], len(pv), 1),
                             "mean": float(np.mean(pv)), "ref_mean": ref["mean"], "cur": cur.tolist(), "ref": ref["ref"],
                             "edges": ref["edges"]}
        if out["prediction"]["psi"] > (out["prediction"]["threshold"] or 1e9) and out["prediction"]["psi"] >= 0.1:
            out["alerts"].append("predictions: distribution moved")
    if out.get("width_ratio") and out["width_ratio"] > 1.25:
        out["alerts"].append(f"band width {out['width_ratio']:.2f}x the reference")
    if out.get("golden_max_change") is not None and out["golden_max_change"] > 1e-4:
        out["alerts"].append(f"golden rows changed by up to {_g(out['golden_max_change'])}: weights, code or device differ from the fit")
    # performance
    tv = truth if truth is not None else (rows[prof["target"]] if prof["target"] in rows else None)
    if tv is not None and fit is not None and pd.Series(np.asarray(tv)).notna().any():
        t = pd.Series(np.asarray(tv)).reset_index(drop=True)
        keep = t.notna().to_numpy()
        o = S.query_out[keep]
        rng = np.random.default_rng(0)
        if prof["task"] == "regression":
            yv = t.to_numpy(float)[keep]
            sc = _reg_metrics(yv, o)
            boot = [_reg_metrics(yv[b], o[b])[prof["primary"]] for b in (rng.integers(0, len(yv), len(yv)) for _ in range(200))]
        else:
            yv = t.map(_lab).to_numpy(object)[keep]
            sc = _cls_metrics(yv, o, prof["labels"], prof["positive"])
            boot = [v for v in (_cls_metrics(yv[b], o[b], prof["labels"], prof["positive"]).get(prof["primary"])
                                for b in (rng.integers(0, len(yv), len(yv)) for _ in range(200))) if v is not None]
        ref = prof.get("performance_ref") or {}
        lo, hi = (np.quantile(boot, [0.025, 0.975]) if len(boot) > 20 else (None, None))
        out["performance"] = {"metric": prof["primary"], "value": sc.get(prof["primary"]), "lo": lo, "hi": hi,
                              "ref": ref.get("overall"), "ref_folds": ref.get("folds"), "n": int(keep.sum()), "all": sc}
        if lo is not None and ref.get("overall") is not None:
            worse = (hi < ref["overall"]) if prof["higher_better"] else (lo > ref["overall"])
            out["performance"]["worse"] = bool(worse)
            if worse:
                out["alerts"].append(f"{prof['primary']} {_g(sc.get(prof['primary']))} is worse than the cross-validated "
                                     f"{_g(ref['overall'])} (95% interval {_g(lo)} to {_g(hi)})")
    out["status"] = "alert" if out["alerts"] else "ok"
    return _clean(out)


# ------------------------------------------------------------------------------------------ forecasting
def _season(index, y, given=None) -> int:
    if given:
        return int(given)
    try:
        freq = pd.infer_freq(index) if isinstance(index, pd.DatetimeIndex) and len(index) > 3 else None
    except (TypeError, ValueError):
        freq = None
    if freq:
        f = freq.upper()
        for key, s in (("W", 52), ("MS", 12), ("ME", 12), ("M", 12), ("QS", 4), ("QE", 4), ("Q", 4), ("B", 5), ("D", 7), ("H", 24)):
            if f.startswith(key):
                return s
    y = np.asarray(y, float)
    best, score = 1, 0.3
    d = y - pd.Series(y).rolling(9, center=True, min_periods=1).mean().to_numpy()
    for s in (4, 7, 12, 24, 52):
        if len(y) >= 3 * s:
            r = np.corrcoef(d[s:], d[:-s])[0, 1]
            if r > score:
                best, score = s, r
    return best


def _bands_of(out, H):
    """{quantile: array} from a Chronos-2 frame, or {"point": array} for Kumo Forecast."""
    if isinstance(out, pd.DataFrame):
        res = {}
        for c in out.columns:
            m = re.search(r"q(\d+)$", str(c))
            if m:
                res[int(m.group(1))] = out[c].to_numpy(float)[:H]
        return res
    a = np.asarray(out, float).reshape(-1, max(1, np.asarray(out).shape[-1] if np.asarray(out).ndim > 1 else 1))
    return {"point": a[:H, 0]}


def _ets(yh, H, s):
    from statsmodels.tsa.holtwinters import ExponentialSmoothing
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        if s > 1 and len(yh) >= 2 * s + 10:
            m = ExponentialSmoothing(yh, trend="add", seasonal="add", seasonal_periods=s).fit()
        else:
            m = ExponentialSmoothing(yh, trend="add").fit()
        return np.asarray(m.forecast(H), float)


def _forecast(fit, opts, season, gaps, P):
    hist = fit.context
    y = hist["y"].to_numpy(float)
    X = hist.drop(columns=["y"]) if hist.shape[1] > 1 else None
    H = int(fit.extra.get("horizon") or len(np.asarray(fit.output)))
    s = _season(hist.index, y, season)
    tool = fit.extra.get("tool") or fit.model_name
    bands = _bands_of(fit.output, H)
    n = len(y)
    show = min(n, max(4 * H, 3 * s if s > 1 else 0, 120), 400)
    idx = hist.index
    dates = isinstance(idx, pd.DatetimeIndex)
    if dates:
        freq = pd.infer_freq(idx) if len(idx) > 3 else None
        fut = pd.date_range(idx[-1], periods=H + 1, freq=freq)[1:] if freq else None
        xs_hist = [d.isoformat() for d in idx[-show:]]
        xs_fut = [d.isoformat() for d in fut] if fut is not None else list(range(n, n + H))
    else:
        xs_hist, xs_fut = list(range(n - show, n)), list(range(n, n + H))
    fan = {"x_hist": xs_hist, "y_hist": y[-show:], "x_future": xs_fut, "bands": bands, "dates": dates, "horizon": H,
           "season": s, "tool": tool}
    P["forecast"] = fan
    # context and limits
    ctx = {"rows": n, "covariates": [] if X is None else list(X.columns), "season": s, "horizon": H, "tool": tool,
           "missing": int(np.isnan(y).sum())}
    if fit.model_name == "Chronos2":
        L = fit.extra.get("context_length") or 8192
        ctx.update(used=min(n, L), limit=L, note=f"Chronos-2 reads the last {min(n, L):,} of {n:,} rows (context length {L:,}).")
    else:
        need = 512 + max(72, H)
        ctx.update(used=min(n, 512), retrieval=bool(fit.settings.get("alpha", 1.0) < 1 and n >= need), retrieval_need=need,
                   nan_last512=int(np.isnan(y[-512:]).sum()),
                   note=(f"Kumo Forecast's direct forecast reads the last 512 rows; retrieval (alpha < 1) needs {need} rows "
                         f"and is {'on' if fit.settings.get('alpha', 1.0) < 1 and n >= need else 'off'}. "
                         f"{'Horizons beyond 72 steps are autoregressive. ' if H > 72 else ''}Missing values become 0 in raw units."))
    if fit.extra.get("lead"):
        ld = dict(fit.extra["lead"])
        lag = ld.get("lag")
        cal = {k * s for k in range(1, 5)} | {s // d for d in (2, 4) if s > 1 and s % d == 0 and s // d >= 3}
        ld["calendar_lag"] = bool(lag in cal)               # the season, its half or its quarter (52, 26, 13 weekly)
        ld["boundary_lag"] = bool(lag == fit.extra.get("max_lag"))
        ld["max_lag"] = fit.extra.get("max_lag")
        ctx["lead"] = ld
    P["fc_context"] = ctx
    # backtest: rolling origins, refit on the history before each origin
    min_hist = 512 if fit.model_name == "KumoForecast" else max(2 * s + 2, 30)
    R = int(opts["origins"])
    origins = [n - H * (i + 1) for i in range(R)]
    origins = sorted(o for o in origins if o >= min_hist)
    if not origins:
        gaps.append({"section": "backtest", "reason": f"history too short for a backtest ({n} rows, need {min_hist + H})"})
        return
    res = []
    prev = FT.LAST
    try:
        for o in origins:
            yh, act = y[:o], y[o:o + H]
            xh = None if X is None else X.iloc[:o]
            xf = None if X is None else X.iloc[o:o + H].to_numpy(float)
            scale = float(np.mean(np.abs(yh[s:] - yh[:-s]))) if s > 1 and len(yh) > s else float(np.mean(np.abs(np.diff(yh))))
            rec = {"origin": o, "x": (idx[o].isoformat() if dates else o), "scale": scale, "actual": act, "models": {}}
            try:
                if fit.model_name == "KumoForecast":
                    ff = fit.refit(yh, x_hist=None if xh is None else xh.to_numpy(float), horizon=H)
                elif tool == "chronos2_lead":
                    ff = fit.refit(yh, x_hist=xh.iloc[:, 0].to_numpy(float) if xh is not None else None, horizon=H)
                else:
                    ff = fit.refit(yh, x_hist=None if xh is None else xh.to_numpy(float), x_future=xf, horizon=H)
                b = _bands_of(ff.output, H)
                med = b.get(50, b.get("point"))
                rec["models"]["model"] = {"pred": med, "bands": {k: v for k, v in b.items() if k != "point"}}
            except Exception as error:  # noqa: BLE001
                rec["error"] = f"{type(error).__name__}: {str(error)[:160]}"
            snaive = np.resize(yh[-s:], H) if s > 1 else np.repeat(yh[-1], H)
            rec["models"]["seasonal naive" if s > 1 else "naive"] = {"pred": snaive}
            try:
                rec["models"]["ETS"] = {"pred": _ets(yh, H, s)}
            except Exception:  # noqa: BLE001
                pass
            if X is not None and fit.model_name == "Chronos2":
                try:
                    import forecast as F
                    alone = F.chronos2(yh, horizon=H, device=fit.settings.get("device", "cpu"))
                    rec["models"]["Chronos-2, y alone"] = {"pred": F.median(alone)[:H]}
                except Exception:  # noqa: BLE001
                    pass
            for name, m in rec["models"].items():
                e = act - np.asarray(m["pred"], float)[:len(act)]
                m["mase"] = float(np.mean(np.abs(e)) / scale) if scale > 0 else None
                m["err"] = e
            res.append(rec)
    finally:
        FT.keep(prev) if prev is not None else None
    names = sorted({k for r in res for k in r["models"]})
    summ = {}
    for nm in names:
        v = [r["models"][nm]["mase"] for r in res if nm in r["models"] and r["models"][nm]["mase"] is not None]
        summ[nm] = {"mase": float(np.mean(v)) if v else None, "per_origin": v,
                    "by_step": np.nanmean(np.vstack([np.abs(r["models"][nm]["err"]) / r["scale"] for r in res if nm in r["models"]]), 0).tolist()}
    cov = {}
    have = [r for r in res if "model" in r["models"] and r["models"]["model"].get("bands")]
    if have:
        for lo_q, hi_q, name in ((10, 90, "80"), (5, 95, "90"), (25, 75, "50")):
            hits = np.vstack([(r["actual"] >= r["models"]["model"]["bands"][lo_q]) & (r["actual"] <= r["models"]["model"]["bands"][hi_q])
                              for r in have if lo_q in r["models"]["model"]["bands"]])
            if hits.size:
                cov[name] = {"overall": float(hits.mean()), "by_step": hits.mean(0).tolist(), "n": int(hits.size),
                             "ci": _wilson(int(hits.sum()), int(hits.size))}
                if fit.extra.get("lead") and fit.extra["lead"].get("use"):
                    L = int(fit.extra["lead"].get("lag") or 0)
                    if 0 < L < H:
                        cov[name]["known_steps"] = float(hits[:, :L].mean())
                        cov[name]["after_lag"] = float(hits[:, L:].mean())
    pairs = []
    for nm in names:
        if nm == "model":
            continue
        d = [r["models"]["model"]["mase"] - r["models"][nm]["mase"] for r in res
             if "model" in r["models"] and nm in r["models"] and r["models"]["model"]["mase"] is not None and r["models"][nm]["mase"] is not None]
        if d:
            pairs.append({"baseline": nm, "diff": float(np.mean(d)), "se": float(np.std(d, ddof=1) / math.sqrt(len(d))) if len(d) > 1 else None,
                          "wins": int(sum(x < 0 for x in d)), "origins": len(d)})
    P["backtest"] = {"origins": [{"origin": r["origin"], "x": r["x"], "actual": r["actual"], "error": r.get("error"),
                                  "pred": {k: m["pred"] for k, m in r["models"].items()},
                                  "bands": (r["models"].get("model") or {}).get("bands"),
                                  "mase": {k: m["mase"] for k, m in r["models"].items()}} for r in res],
                     "summary": summ, "coverage": cov, "paired": pairs, "season": s, "horizon": H,
                     "covariates": "actual future values" if X is not None and tool != "chronos2_lead" else None}


def _knobs_fc(fit, P) -> dict:
    t = _tune_tables()
    rows = t.get("Kumo Forecast", []) if fit.model_name == "KumoForecast" else []
    cur = {"alpha": str(fit.settings.get("alpha")), "cross_channel": str(fit.settings.get("cross_channel")),
           "History length": f"{len(fit.context):,} rows", "device": str(fit.settings.get("device"))}
    return {"family": "Kumo Forecast" if fit.model_name == "KumoForecast" else "Chronos-2",
            "rows": [{**r, "current": cur.get(r["setting"], ""), "here": ""} for r in rows]}


def _next_fc(fit, P) -> list:
    out = []
    bt, ctx = P.get("backtest"), P.get("fc_context") or {}
    if bt and bt["paired"]:
        for p in bt["paired"]:
            if p["se"] and p["diff"] > 2 * p["se"]:
                out.append({"level": "act", "text": f"{p['baseline']} beat the model over {p['origins']} origins (MASE gap "
                            f"{_g(p['diff'])}, SE {_g(p['se'])}): use it for this series, or find what the model misses.", "claim": None})
        unbeaten = [p for p in bt["paired"] if p["se"] is None or -2 * p["se"] <= p["diff"] <= 2 * p["se"]]
        if unbeaten:
            names = ", ".join(f"{p['baseline']} ({'+' if p['diff'] >= 0 else ''}{_g(p['diff'])}"
                              + (f", SE {_g(p['se'])}" if p["se"] else "") + ")" for p in unbeaten)
            out.append({"level": "check", "text": f"Over {unbeaten[0]['origins']} origins the model is not shown to beat {names}: "
                        "a MASE gap inside 2 standard errors is no win. Ship the simple forecast, or run tools/series.py: "
                        "backtest() for more origins, the error by horizon and its verdict.", "claim": None})
    cov = (bt or {}).get("coverage", {}).get("80")
    if cov:
        lo, hi = cov["ci"]
        if hi is not None and hi < 0.8:
            out.append({"level": "act", "text": f"The 80% band held {_pct(cov['overall'])} of backtest actuals (95% interval {_pct(lo)} to "
                        f"{_pct(hi)}): too narrow. Widen it from the backtest errors (conformal) before quoting it.", "claim": None})
        if cov.get("after_lag") is not None and cov["after_lag"] < cov.get("known_steps", 1) - 0.1:
            out.append({"level": "act", "text": f"After the covariate's lead ({ctx.get('lead', {}).get('lag')} steps) the 80% band held only "
                        f"{_pct(cov['after_lag'])} against {_pct(cov['known_steps'])} before it: the covariate's own forecast is "
                        "treated as known there.", "claim": None})
    ld = ctx.get("lead")
    if ld and ld.get("use") and (ld.get("calendar_lag") or ld.get("boundary_lag")):
        out.append({"level": "check", "text": f"The covariate's best lag ({ld['lag']}) sits at a calendar period or at the end of the "
                    "search: a shared calendar pattern passes this gate without any lead. Compare with y alone on the backtest.", "claim": None})
    if fit.model_name == "KumoForecast" and ctx.get("nan_last512"):
        out.append({"level": "act", "text": f"{ctx['nan_last512']} missing values in the last 512 rows become 0 in raw units: fill them first.",
                    "claim": None})
    return out


def _profile_fc(fit, P) -> dict:
    bt = P.get("backtest") or {}
    y = fit.context["y"].to_numpy(float)
    s = (P.get("fc_context") or {}).get("season", 1)
    scale = float(np.mean(np.abs(y[s:] - y[:-s]))) if s > 1 and len(y) > s else float(np.mean(np.abs(np.diff(y))))
    return {"kind": "kumo-report-profile", "version": 1, "family": "forecast", "task": "forecast",
            "created": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
            "model": {"model": fit.model_name, "settings": fit.settings, "tool": fit.extra.get("tool")},
            "origin": str(fit.context.index[-1]) if len(fit.context) else None, "horizon": fit.extra.get("horizon"),
            "scale": scale, "season": s, "forecast": {str(k): v for k, v in _bands_of(fit.output, fit.extra.get("horizon") or 1).items()},
            "backtest_mase": (bt.get("summary", {}).get("model") or {}).get("per_origin"),
            "coverage_ref": {k: v["overall"] for k, v in (bt.get("coverage") or {}).items()}}


def _monitor_forecast(prof, actuals, label=None) -> dict:
    a = np.asarray(actuals["y"] if isinstance(actuals, pd.DataFrame) else actuals, float)
    fc = prof["forecast"]
    k = min(len(a), len(next(iter(fc.values()))))
    a = a[:k]
    med = np.asarray(fc.get("50", fc.get("point")), float)[:k]
    e = a - med
    out = {"label": label or "actuals", "n": k, "mase": float(np.mean(np.abs(e)) / prof["scale"]) if prof["scale"] else None,
           "bias": float(np.mean(e)), "alerts": []}
    if "10" in fc and "90" in fc:
        hit = (a >= np.asarray(fc["10"])[:k]) & (a <= np.asarray(fc["90"])[:k])
        out["cover80"] = float(hit.mean())
        out["cover80_ci"] = _wilson(int(hit.sum()), k)
        if out["cover80_ci"][1] is not None and out["cover80_ci"][1] < 0.8:
            out["alerts"].append(f"80% band held {_pct(out['cover80'])} of {k} actuals")
    ref = prof.get("backtest_mase") or []
    if ref and out["mase"] is not None and out["mase"] > max(ref):
        out["alerts"].append(f"MASE {_g(out['mase'])} is above every backtest origin (max {_g(max(ref))})")
    cs = np.cumsum(e)
    mad = np.mean(np.abs(e)) or 1.0
    out["tracking_signal"] = float(cs[-1] / mad)
    if abs(out["tracking_signal"]) > 4:
        out["alerts"].append(f"tracking signal {out['tracking_signal']:.1f}: the forecast is biased")
    out["status"] = "alert" if out["alerts"] else "ok"
    return _clean(out)


# ------------------------------------------------------------------------------------------ cards and headline
def _cards(P, fam) -> dict:
    c = {"understand": [], "refine": [], "monitor": []}

    def add(tab, key, title, value, reading, tone="plain"):
        if key in P or key in ("gaps",):
            c[tab].append({"id": key, "title": title, "value": value, "reading": reading, "tone": tone})
    if fam == "tabular":
        acc = P.get("accuracy")
        if acc:
            k = acc["overall"]["Kumo"].get(acc["primary"])
            best = next((p for p in acc["paired"] if p["baseline"] == acc["best_baseline"]), None)
            reading = "no baseline ran"
            tone = "plain"
            if best and best["diff"] is not None:
                rel = best.get("relative")
                good = (best["diff"] > 0) if acc["higher_better"] else (best["diff"] < 0)
                reading = (f"{'better' if good else 'worse'} than {best['baseline']} by {_g(abs(best['diff']))}"
                           + (f" ({abs(rel):.0%})" if rel is not None else "") + f"; won {best['wins']} of {best['folds']} folds")
                tone = "good" if good and best["lo"] is not None and ((best["lo"] > 0) if acc["higher_better"] else (best["hi"] < 0)) else (
                    "bad" if not good and best["lo"] is not None and ((best["hi"] < 0) if acc["higher_better"] else (best["lo"] > 0)) else "plain")
            add("understand", "accuracy", "Accuracy", f"{acc['primary'].upper().replace('_', ' ')} {_g(k)}", reading, tone)
        imp = P.get("importance")
        if imp and imp["features"]:
            top = imp["features"][0]
            add("understand", "importance", "Drivers", top["feature"], f"shuffling it costs {_g(top['mean'])} {imp['metric']}")
        eff = P.get("effects")
        if eff and eff["features"]:
            e0 = max(eff["features"], key=lambda r: r.get("swing") or 0)
            flat = [r["feature"] for r in eff["features"] if r["kind"] == "numeric" and r.get("beyond_change")
                    and max(abs(x) for x in r["beyond_change"]) < 0.15 * (r.get("swing") or 1e-9)]
            add("understand", "effects", "Effects", e0["feature"], f"swing {_g(e0['swing'])}" + (f"; flat past the context edge" if flat else ""))
        cal = P.get("calibration")
        if cal:
            if cal["kind"] == "regression":
                c80 = next(x for x in cal["curve"] if x["nominal"] == 0.8)
                ok = c80["lo"] <= 0.8 <= c80["hi"]
                add("understand", "calibration", "Intervals", f"{_pct(c80['observed'])} in 80%", f"PIT distance {_g(cal['ks'])}", "plain" if ok else "bad")
            else:
                add("understand", "calibration", "Calibration", f"ECE {_g(cal['ece'])}",
                    f"mean P {_g(cal.get('mean_p'))} vs rate {_g(cal.get('base_rate'))}" if cal["kind"] == "binary" else "top-class confidence",
                    "bad" if cal["ece"] > 0.05 else "plain")
        seg = P.get("segments")
        if seg and seg["segments"]:
            s0 = seg["segments"][0]
            if (s0["ratio"] or 0) >= 1.25:
                add("understand", "segments", "Weak spots", f"{s0['feature']} = {s0['level']}", f"{seg['metric']} {s0['ratio']:.2f}x overall (n {s0['n']})",
                    "bad" if s0["ratio"] > 1.5 else "plain")
            else:
                add("understand", "segments", "Weak spots", "none stands out", f"no group above 1.25x the overall {seg['metric']}")
        if "residuals" in P:
            add("understand", "residuals", "Residuals", "observed vs predicted" if P["residuals"]["kind"] == "regression" else "by outcome", "held-out rows, binned bias" if P["residuals"]["kind"] == "regression" else "predicted probability per class")
        sh = P.get("shift")
        if sh:
            add("understand", "shift", "Query vs context", _pct(sh["rows_any_outside"]), "of query rows outside the context",
                "bad" if sh["rows_any_outside"] > 0.05 else "plain")
        q = P.get("query")
        if q:
            t = q.get("test")
            add("understand", "query", "Query rows", f"{q['n']:,} rows",
                f"test {acc['primary'] if acc else ''} {_g(t.get(acc['primary']))}" if t and acc else "predicted")
        pr = P.get("processing")
        if pr:
            add("refine", "processing", "What the model sees", f"{pr['members']} estimator{'s' if pr['members'] != 1 else ''}",
                f"{len(pr['dropped'])} dropped, {len(pr['count_columns'])} count column{'s' if len(pr['count_columns']) != 1 else ''}")
        cu = P.get("curve")
        if cu and cu["gain_full"].get("mean") is not None:
            g = cu["gain_full"]
            still = g["se"] is not None and g["mean"] > 2 * g["se"]
            add("refine", "curve", "Context size", "still improving" if still else "flat",
                f"{_g(g['mean'])} {cu['metric']} from {_pct(g['from'])} to all rows (SE {_g(g['se'])})", "good" if still else "plain")
        st = P.get("stability")
        if st:
            add("refine", "stability", "Seeds & ensemble", f"SD {_g(st.get('score_sd'))}" if st.get("score_sd") is not None else "1 seed",
                f"per-row SD {_g((st.get('row_sd') or {}).get('mean'))}" if st.get("row_sd") else "")
        if "knobs" in P:
            s = P["identity"]["settings"]
            add("refine", "knobs", "Settings", f"{s.get('size')} · {s.get('num_estimators')} est.", "with the skill's evidence")
        if "next" in P:
            add("refine", "next", "Next steps", str(len(P["next"])), (P["next"][0]["text"][:70] + "…") if P["next"] else "nothing flagged",
                "bad" if any(x["level"] == "act" for x in P["next"]) else "plain")
    else:
        bt = P.get("backtest")
        if bt and "model" in bt["summary"]:
            m = bt["summary"]["model"]["mase"]
            others = {k: v["mase"] for k, v in bt["summary"].items() if k != "model" and v["mase"] is not None}
            best = min(others, key=others.get) if others else None
            add("understand", "backtest", "Backtest", f"MASE {_g(m)}", f"{best} {_g(others[best])}" if best else "", "good" if best and m < others[best] else "bad" if best else "plain")
        if "forecast" in P:
            add("understand", "forecast", "Forecast", f"{P['forecast']['horizon']} steps", "with history")
        cov = (bt or {}).get("coverage", {}).get("80")
        if cov:
            P["coverage"] = cov
            add("understand", "coverage", "Bands", f"{_pct(cov['overall'])} in 80%", f"{cov['n']} backtest points",
                "bad" if cov["ci"][1] is not None and cov["ci"][1] < 0.8 else "plain")
        if "fc_context" in P:
            add("refine", "fc_context", "What the model reads", f"{P['fc_context']['used']:,} rows", P["fc_context"]["note"][:70] + "…")
        if "knobs" in P:
            add("refine", "knobs", "Settings", P["knobs"]["family"], "with the skill's evidence")
        if "next" in P:
            add("refine", "next", "Next steps", str(len(P["next"])), (P["next"][0]["text"][:70] + "…") if P["next"] else "nothing flagged",
                "bad" if any(x["level"] == "act" for x in P["next"]) else "plain")
    if "profile" in P:
        pf = P["profile"]
        if pf.get("family") == "tabular":
            add("monitor", "profile", "Baseline", f"{len(pf['features'])} features", "reference distributions, golden rows")
        else:
            add("monitor", "profile", "Baseline", "forecast saved", "backtest band, coverage")
    if "drift" in P:
        al = sum(1 for b in P["drift"] if b.get("status") == "alert")
        add("monitor", "drift", "Batches", f"{len(P['drift'])} checked", f"{al} with alerts", "bad" if al else "good")
    g = P.get("guards") or []
    add("monitor", "guards", "Guards", f"{sum(1 for x in g if x.get('ok'))} of {len(g)} passed" if g else "none ran",
        f"{sum(1 for x in g if x.get('overridden'))} overridden" if g else "no guard applies to this call",
        "bad" if any(not x.get("ok") and not x.get("overridden") for x in g) else "plain")
    if "identity" in P:
        w = P["identity"].get("weights") or {}
        add("monitor", "identity", "Model & weights", P["identity"]["model"], (w.get("revision") or "") + (" (tag)" if w.get("revision_kind", "").startswith("tag") else ""))
    if "provenance" in P:
        add("monitor", "provenance", "Provenance", P["provenance"]["versions"].get("structured-data-models", "?"), "versions, timings, how to rebuild")
    return c


def _headline(P, fam) -> dict:
    kp, words = [], []
    if fam == "tabular":
        acc = P.get("accuracy")
        if acc:
            k = acc["overall"]["Kumo"]
            met = acc["primary"]
            best = next((p for p in acc["paired"] if p["baseline"] == acc["best_baseline"]), None)
            name = {"mae": "MAE", "auroc": "AUROC", "log_loss": "log loss"}.get(met, met)
            s = f"Out of fold ({acc['how'].split(':')[0]} folds, {acc['n']:,} rows), Kumo's {name} is {_g(k.get(met))}"
            if best:
                b = acc["overall"][best["baseline"]].get(met)
                s += f" against {_g(b)} for {best['baseline']}, the best baseline on the same folds"
                if best["lo"] is not None:
                    s += f" (difference {_g(best['diff'])}, 95% interval {_g(best['lo'])} to {_g(best['hi'])})"
            words.append(s + ".")
            if (P.get("meta") or {}).get("row_order"):
                words.append("The rows look time-ordered and these folds are shuffled: read the first next step before quoting this.")
            kp.append({"label": met.replace("_", " ").upper() if met != "log_loss" else "log loss", "value": _g(k.get(met)), "note": "out of fold"})
            if best:
                kp.append({"label": best["baseline"], "value": _g(acc["overall"][best["baseline"]].get(met)), "note": "same folds"})
            if "cover80" in k:
                kp.append({"label": "80% band", "value": _pct(k["cover80"]), "note": "held-out coverage"})
            if "auroc" in k and met != "auroc" and k["auroc"] is not None:
                kp.append({"label": "AUROC", "value": _g(k["auroc"]), "note": "out of fold"})
        imp = P.get("importance")
        if imp and imp["features"]:
            words.append(f"The strongest driver is {imp['features'][0]['feature']}.")
        sh = P.get("shift")
        if sh and sh["rows_any_outside"] > 0.05:
            words.append(f"{_pct(sh['rows_any_outside'])} of the query rows lie outside the context, where the model's response flattens.")
        card = P.get("identity") or {}
        kp.append({"label": "context", "value": f"{card.get('context_rows', 0):,}", "note": f"rows × {card.get('context_columns')} features"})
    else:
        bt = P.get("backtest")
        if bt and "model" in bt["summary"]:
            m = bt["summary"]["model"]["mase"]
            s = f"Over {len(bt['origins'])} rolling origins of {bt['horizon']} steps, the model's MASE is {_g(m)}"
            others = [f"{_g(v['mase'])} for {k}" for k, v in bt["summary"].items() if k != "model" and v["mase"] is not None]
            if others:
                s += " against " + ", ".join(others)
            words.append(s + ".")
            kp.append({"label": "MASE", "value": _g(m), "note": f"{len(bt['origins'])} origins"})
            for k, v in bt["summary"].items():
                if k != "model" and v["mase"] is not None:
                    kp.append({"label": k, "value": _g(v["mase"]), "note": "same origins"})
            cov = bt.get("coverage", {}).get("80")
            if cov:
                words.append(f"Its 80% bands held {_pct(cov['overall'])} of the backtest actuals.")
                kp.append({"label": "80% band", "value": _pct(cov["overall"]), "note": "backtest coverage"})
    n_act = sum(1 for x in P.get("next") or [] if x["level"] == "act")
    if n_act:
        words.append(f"{n_act} next step{'s' if n_act > 1 else ''} to act on (Refine).")
    return {"text": " ".join(words), "kpis": kp[:5]}


# ------------------------------------------------------------------------------------------ collect / render
def _attempt(P, key, fn, *a, **k):
    t0 = time.perf_counter()
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            out = fn(*a, **k)
        if out is not None:
            P[key] = out
    except Gap as gap:
        P["gaps"].append({"section": key, "reason": str(gap)})
    except Exception as error:  # noqa: BLE001
        P["gaps"].append({"section": key, "reason": f"{type(error).__name__}: {str(error)[:300]}"})
    P["seconds"][key] = round(time.perf_counter() - t0, 2)


def collect(fit=None, *, query: pd.DataFrame | None = None, truth=None, batches=None, budget: str = "normal",
            folds: int | None = None, time=None, groups=None, positive=None, season: int | None = None,
            seed: int = 0, title: str | None = None, time_folds: str | None = None) -> dict:
    """The report's data: one dict of JSON-ready sections (see render()). time: a column of the context or an
    array aligned with its rows makes the folds time-ordered; time=False says the row order means nothing.
    With neither, a context whose rows look time-ordered (the row_order guard) is reported with shuffled folds
    and the page says so, first in its next steps: those folds score each row from its neighbours in time."""
    import time as _time
    fit = fit if fit is not None else FT.LAST
    if fit is None:
        raise ValueError("no Fit: pass one, or call a tools/ wrapper first (it leaves fitted.LAST)")
    if budget not in BUDGETS:
        raise ValueError(f"budget must be one of {list(BUDGETS)}")
    opts = dict(BUDGETS[budget])
    if folds:
        opts["folds"] = int(folds)
        opts["origins"] = int(folds)
    t_all = _time.perf_counter()
    prev, prev_cache = FT.LAST, getattr(fit.model, "_cache", None)
    P = {"gaps": [], "seconds": {}}
    fam = fit.family
    shown = {"KumoTabular": "Kumo Tabular", "Chronos2": "Chronos-2", "KumoForecast": "Kumo Forecast"}.get(fit.model_name, fit.model_name)
    P["meta"] = {"title": title or f"{shown} {fit.task}" + (f" of {fit.target}" if fit.target else ""),
                 "family": fam, "task": fit.task, "model": shown, "budget": budget,
                 "written": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")}
    _attempt(P, "identity", _identity, fit)
    try:
        if fam == "tabular":
            if query is None and fit.query is not None:
                query = fit.query
            order = None
            if time is False:
                time = None
                fit.guards.append({"guard": "row_order", "ok": True, "claim": "rep-real-order-guard-fires",
                                   "message": "time=False: the caller says the row order means nothing"})
            elif time is None and groups is None and fit.context is not None:
                order = G.row_order(fit.context)
                if not order["ok"]:                         # recorded and said on the page, not refused (K1-49)
                    fit.guards.append({**order, "enforced": False})
                    P["meta"]["row_order"] = order["message"].split(" and no time order")[0]
            if time_folds not in (None, "expanding", "recent"):
                raise ValueError(f"time_folds must be 'expanding' or 'recent', got {time_folds!r}")
            S = _Tab(fit, opts, query, truth, time, groups, positive, seed)
            S.time_folds = time_folds or TIME_FOLDS
            P["meta"]["positive"] = S.positive
            _attempt(P, "accuracy", _cv, S)
            if S.importance:
                P["importance"] = S.importance
            for key, fn in (("effects", _effects), ("calibration", _calibration), ("segments", _segments),
                            ("residuals", _residuals), ("shift", _shift), ("query", _query), ("processing", _processing),
                            ("curve", _curve), ("stability", _stability)):
                _attempt(P, key, fn, S)
            _attempt(P, "knobs", _knobs_tab, S, P)
            _attempt(P, "next", _next_tab, S, P)
            _attempt(P, "profile", _profile_tab, S, P)
            if S.fold0 is not None:
                S.fold0[0].release()
        else:
            _attempt(P, "forecast_all", _forecast, fit, opts, season, P["gaps"], P)
            P.pop("forecast_all", None)
            _attempt(P, "knobs", _knobs_fc, fit, P)
            _attempt(P, "next", _next_fc, fit, P)
            _attempt(P, "profile", _profile_fc, fit, P)
        if batches is not None and "profile" in P:
            items = batches.items() if isinstance(batches, dict) else ((None, b) for b in batches)
            P["drift"] = []
            for name, rows in items:
                try:
                    P["drift"].append(monitor(P["profile"], rows, fit=fit if fam == "tabular" else None, label=name))
                except Exception as error:  # noqa: BLE001
                    P["gaps"].append({"section": "drift", "reason": f"batch {name}: {type(error).__name__}: {str(error)[:200]}"})
    finally:
        FT.keep(prev) if prev is not None else None
        if fit.model is not None and prev_cache is not None and hasattr(fit.model, "_cache"):
            fit.model._cache = fit.cache if fit.cache is not None else prev_cache
    P["guards"] = [{k: g.get(k) for k in ("guard", "ok", "message", "claim", "overridden", "reason")} for g in fit.guards]
    P["provenance"] = {"versions": fit.versions, "settings": fit.settings, "seconds_fit": fit.seconds, "created": fit.created,
                       "context_sha": fit.context_sha, "call": {k: v for k, v in (fit.call or {}).items() if k in ("module", "fn")},
                       "report_seconds": P["seconds"], "budget": budget, "extra": {k: v for k, v in fit.extra.items() if k not in ("x_future", "lead_path")}}
    P["provenance"]["total_seconds"] = round(_time.perf_counter() - t_all, 1)
    P["headline"] = _headline(P, fam)
    P["cards"] = _cards(P, fam)
    return _clean(P)


ISLANDS = ["meta", "headline", "cards", "gaps", "identity", "accuracy", "importance", "effects", "calibration", "segments",
           "residuals", "shift", "query", "processing", "curve", "stability", "knobs", "next", "profile", "drift", "guards",
           "provenance", "forecast", "backtest", "coverage", "fc_context"]


def _island(name: str, value) -> str:
    if isinstance(value, list):               # indented: only top-level tags start at column 0
        body = "  [\n" + ",\n".join("    " + json.dumps(r, ensure_ascii=False, separators=(",", ":")) for r in value) + "\n  ]"
    else:
        body = "  " + json.dumps(value, ensure_ascii=False, separators=(",", ":"))
    body = body.replace("</", "<\\/")
    return f'<script type="application/json" id="data-{name}">\n{body}\n</script>'


def render(payload: dict, out) -> Path:
    """Write the page for a payload from collect()."""
    page = PAGE.read_text()
    meta = payload["meta"]
    title = _html.escape(meta["title"])
    page = page.replace("{{TITLE}}", title, 2)
    sub = f"{meta['model']} · {meta['task']} · written {meta['written'][:16].replace('T', ' ')} UTC · budget {meta['budget']}"
    page = page.replace("{{SUBTITLE}}", _html.escape(sub), 1)
    islands = "\n".join(_island(k, payload[k]) for k in ISLANDS if k in payload)
    page = page.replace("<!-- {{ISLANDS}} -->", islands, 1)
    out = Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(page)
    return out


def write(fit=None, out="kumo_report.html", *, profile_out: str | bool | None = None, **kw) -> Path:
    """collect() then render(); also writes the monitoring baseline next to the page
    (<out>.profile.json) unless profile_out=False. Returns the page path."""
    P = collect(fit, **kw)
    path = render(P, out)
    if profile_out is not False and "profile" in P:
        pp = Path(profile_out) if isinstance(profile_out, (str, Path)) else path.with_suffix(".profile.json")
        pp.write_text(json.dumps(P["profile"], indent=1))
    return path


def main(argv=None) -> int:
    import argparse
    ap = argparse.ArgumentParser(description="Kumo post-fit report and batch monitoring")
    sub = ap.add_subparsers(dest="cmd", required=True)
    w = sub.add_parser("write", help="write the report for a saved Fit (fit.save(path))")
    w.add_argument("fit")
    w.add_argument("--out", default="kumo_report.html")
    w.add_argument("--query", help="query rows (.csv or .parquet); truth read from the target column when present")
    w.add_argument("--budget", default="normal", choices=list(BUDGETS))
    w.add_argument("--folds", type=int)
    m = sub.add_parser("monitor", help="check one batch against a saved profile")
    m.add_argument("profile")
    m.add_argument("batch", help=".csv or .parquet")
    m.add_argument("--fit", help="a saved Fit, for prediction drift, golden-row replay and scoring")
    m.add_argument("--out")
    a = ap.parse_args(argv)
    read = lambda p: None if not p else (pd.read_parquet(p) if str(p).endswith(".parquet") else pd.read_csv(p))
    if a.cmd == "write":
        f = FT.load(a.fit)
        print(write(f, a.out, query=read(a.query), budget=a.budget, folds=a.folds))
    else:
        f = FT.load(a.fit) if a.fit else None
        res = monitor(a.profile, read(a.batch), fit=f, label=Path(a.batch).stem)
        txt = json.dumps(res, indent=1)
        (Path(a.out).write_text(txt) if a.out else print(txt))
        print(f"status: {res['status']}; " + ("; ".join(res["alerts"]) if res["alerts"] else "no alerts"), file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
