"""Round-5 experiments (after grill round 5): the post-fit report, the monitor, and the traps the four
reviewers found. Same return shape as k1.py: {"data_sha", "arms": {arm: run_arm(...)}, "baseline"}.
"""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np
import pandas as pd

HARNESS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HARNESS))
sys.path.insert(0, str(HARNESS.parents[2] / "skills" / "kumo" / "tools"))
import generators as GEN  # noqa: E402
import kb  # noqa: E402
from experiments import common as C  # noqa: E402
from experiments.k1 import run_arm  # noqa: E402


def linear_rows(seed, n_ctx=600, n_q=200):
    rng = np.random.default_rng(seed)
    n = n_ctx + n_q
    df = pd.DataFrame({"x0": rng.normal(size=n), "x1": rng.normal(size=n)})
    df["y"] = 2 * df.x0 + df.x1 + rng.normal(0, 0.5, n)
    return df.iloc[:n_ctx].reset_index(drop=True), df.iloc[n_ctx:].reset_index(drop=True)


def nonlinear_rows(seed, n_ctx=600, n_q=2000):
    rng = np.random.default_rng(seed)
    n = n_ctx + n_q
    c = rng.choice(list("abcd"), n)
    df = pd.DataFrame({"x0": rng.normal(size=n), "x1": rng.normal(size=n), "x2": rng.normal(size=n), "c": c})
    eff = pd.Series(c).map({"a": 0.0, "b": 1.0, "c": -1.0, "d": 0.5}).to_numpy()
    df["y"] = np.sin(2 * df.x0) + 0.5 * df.x1 ** 2 + (df.x2 > 0) + 0.5 * eff + rng.normal(0, 0.3, n)
    return df.iloc[:n_ctx].reset_index(drop=True), df.iloc[n_ctx:].reset_index(drop=True)


def monitor_rows(rng, n, x0_shift=0.0, cat_a=0.2):
    p = np.array([cat_a] + [(1 - cat_a) / 4] * 4)
    return pd.DataFrame({"x0": rng.normal(x0_shift, 1, n), "x1": rng.normal(size=n), "x2": rng.exponential(size=n),
                         "c": rng.choice(list("abcde"), n, p=p), "k": rng.integers(0, 10, n)})


def _fit(T, ctx, feats, target, task="regression", **kw):
    kw.setdefault("size", "large")
    kw.setdefault("device", C.DEVICE)
    return T.fit(ctx, feats, target, task=task, **kw)


# ---------------------------------------------------------------- K1-23 the response beyond the context
def k5_23(spec, cell, opts):
    import guards as G
    import tabular as T
    seed = cell["seed"]
    ctx, qry = linear_rows(seed)
    feats = ["x0", "x1"]
    f = _fit(T, ctx, feats, "y")
    sd = float(ctx.x0.std())
    hi = float(ctx.x0.max())

    def med(rows):
        return f.predict(rows, check=False)["q500"].to_numpy()

    def inside(m):
        with C.timed(m):
            keep = qry[qry.x0 + 0.5 * sd <= hi].reset_index(drop=True)
            d = med(keep.assign(x0=keep.x0 + 0.5 * sd)) - med(keep)
            m["ratio_inside"] = float(d.mean() / (2 * 0.5 * sd))
            m["inside_err"] = abs(m["ratio_inside"] - 1)
            m["rows"] = len(keep)

    def beyond(m):
        with C.timed(m):
            base = med(qry.assign(x0=hi))
            for k in (1, 2, 4):
                d = med(qry.assign(x0=hi + k * sd)) - base
                m[f"ratio_beyond_{k}"] = float(d.mean() / (2 * k * sd))
            m["guard_fires"] = not G.feature_range(ctx[feats], qry.assign(x0=hi + 2 * sd), feats)["ok"]

    arms = {"inside": run_arm(dict(spec["arms"]["inside"]), inside), "beyond": run_arm(dict(spec["arms"]["beyond"]), beyond)}
    return {"data_sha": kb.data_sha(ctx), "arms": arms, "baseline": None}


# ---------------------------------------------------------------- K1-24 seed spread
def k5_24(spec, cell, opts):
    import tabular as T
    seed = cell["seed"]
    ctx, qry = linear_rows(seed)
    feats = ["x0", "x1"]

    def run(m):
        meds, rmses = [], []
        with C.timed(m):
            for s in spec["arms"]["seeds"]["model_seeds"]:
                f = _fit(T, ctx, feats, "y", seed=s)
                q = f.predict(qry, check=False)["q500"].to_numpy()
                meds.append(q)
                rmses.append(float(np.sqrt(np.mean((qry.y.to_numpy() - q) ** 2))))
                f.release()
        sd = np.std(np.vstack(meds), axis=0, ddof=1)
        m["row_max_over_rmse"] = float(sd.max() / rmses[0])
        m["row_mean_over_rmse"] = float(sd.mean() / rmses[0])
        m["row_max"] = float(sd.max())
        m["rmse_seed0"] = rmses[0]
        m["score_sd"] = float(np.std(rmses, ddof=1))

    return {"data_sha": kb.data_sha(ctx), "arms": {"seeds": run_arm(dict(spec["arms"]["seeds"]), run)}, "baseline": None}


# ---------------------------------------------------------------- K1-25 a missing value in the history
def k5_25(spec, cell, opts):
    import forecast as F
    import guards as G
    seed = cell["seed"]
    df, _ = GEN.make_weekly_series(n_weeks=spec["generator"]["n_weeks"], seed=seed)
    o, H = 587, 13
    y = df["y"].to_numpy()[:o].astype(float)
    holed = y.copy()
    holed[o - 3] = np.nan
    level = float(np.mean(y[-52:]))

    def kumo(m):
        with C.timed(m):
            a = F.kumo_forecast(y, H, device="cpu")[:, 0]
            b = F.kumo_forecast(holed, H, device="cpu", allow={"forecast_nan": "K1-25 measures the effect"})[:, 0]
        m["shift_rel"] = float(np.mean(np.abs(b - a)) / level)
        m["shift_abs"] = float(np.mean(np.abs(b - a)))
        m["guard_fires"] = not G.forecast_nan(holed)["ok"]

    def chronos(m):
        with C.timed(m):
            a = F.median(F.chronos2(y, horizon=H, device=C.DEVICE))
            b = F.median(F.chronos2(holed, horizon=H, device=C.DEVICE))
        m["shift_rel"] = float(np.mean(np.abs(b - a)) / level)
        m["shift_abs"] = float(np.mean(np.abs(b - a)))

    arms = {"kumo_nan": run_arm(dict(spec["arms"]["kumo_nan"]), kumo), "chronos_nan": run_arm(dict(spec["arms"]["chronos_nan"]), chronos)}
    return {"data_sha": kb.data_sha(df), "arms": arms, "baseline": None}


# ---------------------------------------------------------------- K1-26 the monitor's false alarms and power
def k5_26(spec, cell, opts):
    import report as R
    import tabular as T
    seed = cell["seed"]
    rng = np.random.default_rng(seed)
    ref = monitor_rows(rng, 2000)
    ref["y"] = ref.x0 + 0.5 * ref.x1 + (ref.c == "a") + rng.normal(0, 0.5, len(ref))
    feats = ["x0", "x1", "x2", "c", "k"]
    f = T.fit(ref, feats, "y", task="regression", size="small", device=C.DEVICE)
    prof = R.collect(f, budget="quick")["profile"]
    f.release()
    brng = np.random.default_rng(50_000 + seed)

    def alerts(batch):
        return R.monitor(prof, batch)

    def clean(m):
        with C.timed(m):
            for n in (100, 500, 2000):
                res = [alerts(monitor_rows(brng, n)) for _ in range(200)]
                m[f"false_alarm_{n}"] = float(np.mean([r["status"] == "alert" for r in res]))
        m["false_alarm_max"] = max(m[f"false_alarm_{n}"] for n in (100, 500, 2000))

    def shifted(m):
        with C.timed(m):
            hit = [any(r["feature"] == "x0" and "drift" in r["flags"] for r in alerts(monitor_rows(brng, 500, x0_shift=0.5))["features"])
                   for _ in range(100)]
            m["detect_mean_shift"] = float(np.mean(hit))
            hit = [any(r["feature"] == "c" and "drift" in r["flags"] for r in alerts(monitor_rows(brng, 500, cat_a=0.35))["features"])
                   for _ in range(100)]
            m["detect_cat_shift"] = float(np.mean(hit))

    def naive(m):
        nrng = np.random.default_rng(60_000 + seed)
        with C.timed(m):
            res = [alerts(monitor_rows(nrng, 100)) for _ in range(200)]
            m["false_alarm_100"] = float(np.mean([any((r.get("psi") or 0) > 0.1 for r in x["features"]) for x in res]))

    def small_ref(m):
        srng = np.random.default_rng(80_000 + seed)
        sref = monitor_rows(srng, 400)
        sref["y"] = sref.x0 + 0.5 * sref.x1 + (sref.c == "a") + srng.normal(0, 0.5, len(sref))
        sf = T.fit(sref, feats, "y", task="regression", size="small", device=C.DEVICE)
        sprof = R.collect(sf, budget="quick")["profile"]
        sf.release()
        with C.timed(m):
            res = [R.monitor(sprof, monitor_rows(srng, 300)) for _ in range(200)]
        m["false_alarm_300"] = float(np.mean([r["status"] == "alert" for r in res]))

    arms = {"clean": run_arm(dict(spec["arms"]["clean"]), clean), "shifted": run_arm(dict(spec["arms"]["shifted"]), shifted),
            "naive_psi": run_arm(dict(spec["arms"]["naive_psi"]), naive)}
    if "small_ref" in spec["arms"]:
        arms["small_ref"] = run_arm(dict(spec["arms"]["small_ref"]), small_ref)
    return {"data_sha": kb.data_sha(ref), "arms": arms, "baseline": None}


# ---------------------------------------------------------------- K1-27 out of fold against fresh rows
def k5_27(spec, cell, opts):
    import report as R
    import tabular as T
    seed = cell["seed"]
    ctx, fresh = nonlinear_rows(seed)
    feats = ["x0", "x1", "x2", "c"]
    f = _fit(T, ctx, feats, "y")
    q = f.predict(fresh, check=False)
    yv = fresh.y.to_numpy()
    test_mae = float(np.mean(np.abs(yv - q["q500"].to_numpy())))
    test_cov = float(np.mean((yv >= q["q100"].to_numpy()) & (yv <= q["q900"].to_numpy())))

    def report(m):
        with C.timed(m):
            P = R.collect(f, budget="quick", folds=spec["arms"]["report"]["folds"])
        acc = P["accuracy"]["overall"]
        m["oof_mae"] = acc["Kumo"]["mae"]
        m["test_mae"] = test_mae
        m["oof_gap"] = abs(m["oof_mae"] / test_mae - 1)
        m["oof_cover80"] = acc["Kumo"]["cover80"]
        m["test_cover80"] = test_cov
        m["gbm_oof_mae"] = (acc.get("gradient boosting") or {}).get("mae")
        m["ridge_oof_mae"] = (acc.get("ridge") or {}).get("mae")

    def insample(m):
        with C.timed(m):
            qi = f.predict(ctx, check=False)
        m["insample_mae"] = float(np.mean(np.abs(ctx.y.to_numpy() - qi["q500"].to_numpy())))
        m["insample_over_test"] = m["insample_mae"] / test_mae

    arms = {"report": run_arm(dict(spec["arms"]["report"]), report), "insample": run_arm(dict(spec["arms"]["insample"]), insample)}
    return {"data_sha": kb.data_sha(ctx), "arms": arms, "baseline": None}


# ---------------------------------------------------------------- K1-28 extreme values and the estimator count
def k5_28(spec, cell, opts):
    import tabular as T
    seed = cell["seed"]
    ctx, fresh = linear_rows(seed, n_ctx=400, n_q=400)
    dirty = ctx.copy()
    idx = np.random.default_rng(70_000 + seed).choice(len(ctx), 3, replace=False)
    dirty.loc[idx, "x0"] = 1e6
    feats = ["x0", "x1"]

    def arm(frame, ne):
        def f(m):
            with C.timed(m):
                fit = _fit(T, frame, feats, "y", num_estimators=ne)
                q = fit.predict(fresh, check=False)["q500"].to_numpy()
                fit.release()
            m["rmse"] = float(np.sqrt(np.mean((fresh.y.to_numpy() - q) ** 2)))
        return f

    arms = {"est1": run_arm(dict(spec["arms"]["est1"]), arm(dirty, 1)), "est4": run_arm(dict(spec["arms"]["est4"]), arm(dirty, 4)),
            "clean1": run_arm(dict(spec["arms"]["clean1"]), arm(ctx, 1))}
    return {"data_sha": kb.data_sha(dirty), "arms": arms, "baseline": None}


# ---------------------------------------------------------------- K0-10 fit/predict parity and the report pages
def _habits(page: str) -> list[str]:
    """Column-0 tags must be top-level elements with ids, closed at column 0; islands must parse."""
    import re
    bad, ids = [], set()
    lines = page.split("\n")
    body = False
    for i, line in enumerate(lines):
        if line.startswith("<body"):
            body = True
            continue
        if not body or not line.startswith("<") or line.startswith("</") or line.startswith("<!--"):
            continue
        m = re.match(r"<(\w+)([^>]*)>", line)
        if not m:
            bad.append(f"L{i + 1}: unparsed column-0 text")
            continue
        tag, attrs = m.group(1), m.group(2)
        idm = re.search(r'\bid="([^"]+)"', attrs)
        if not idm:
            bad.append(f"L{i + 1}: <{tag}> at column 0 without an id")
            continue
        if idm.group(1) in ids:
            bad.append(f"L{i + 1}: duplicate id {idm.group(1)}")
        ids.add(idm.group(1))
        if not line.rstrip().endswith(f"</{tag}>"):
            j = next((k for k in range(i + 1, len(lines)) if lines[k].startswith(f"</{tag}>")), None)
            if j is None:
                bad.append(f"L{i + 1}: <{tag} id={idm.group(1)}> never closed at column 0")
    for ident, body_ in re.findall(r'<script type="application/json" id="([^"]+)">\n(.*?)\n</script>', page, re.S):
        try:
            json.loads(body_)
        except ValueError as error:
            bad.append(f"{ident}: island does not parse ({error})")
    return bad


def _tour(page_path: Path) -> dict:
    """Open every card on every tab in headless Chromium; None when node or playwright is missing."""
    node = shutil.which("node")
    script = HARNESS / "report_tour.cjs"
    if not node or not script.exists():
        return {"skipped": "node or report_tour.cjs missing"}
    r = subprocess.run([node, str(script), str(page_path)], capture_output=True, text=True, timeout=300)
    if r.returncode != 0 and "Cannot find module" in r.stderr:
        return {"skipped": "playwright missing"}
    try:
        return json.loads(r.stdout.strip().splitlines()[-1])
    except (ValueError, IndexError):
        return {"error": (r.stderr or r.stdout)[-400:]}


EXPECTED = {
    "tabular": {"identity", "accuracy", "importance", "effects", "calibration", "segments", "residuals", "shift", "query",
                "processing", "curve", "stability", "knobs", "next", "profile", "guards", "provenance"},
    "forecast": {"identity", "forecast", "backtest", "fc_context", "knobs", "next", "profile", "guards", "provenance"},
}


def k0_10(spec, cell, opts):
    import re
    import torch
    import fitted as FT
    import forecast as F
    import report as R
    import sdm
    import tabular as T
    dev = C.DEVICE

    def parity(m):
        rng = np.random.default_rng(0)
        n = 500
        df = pd.DataFrame({"a": rng.normal(size=n), "b": rng.normal(size=n), "c": rng.choice(list("pqr"), n)})
        df["y"] = df.a - 2 * df.b + (df.c == "q") + rng.normal(0, 0.3, n)
        df["cls"] = (df.y > 0).astype(int)
        diffs = {}
        for task, target in (("regression", "y"), ("classification", "cls")):
            over = {target: "categorical"} if task == "classification" else None
            xc, yc, xq = T.tables(df[:400], df[400:], ["a", "b", "c"], target, overrides=over, device=dev)
            mdl = sdm.models.KumoTabular(task=task, size="small", device=dev)
            with torch.no_grad():
                fwd = mdl(x_context=xc, y_context=yc, x_query=xq, num_estimators=2,
                          generator=torch.Generator(device=dev).manual_seed(0)).to_arrow().to_pandas()
            mdl.fit(xc, yc, num_estimators=2, generator=torch.Generator(device=dev).manual_seed(0))
            prd = mdl.predict(xq).to_arrow().to_pandas()
            cols = sorted(fwd.columns, key=str)
            diffs[task] = float(np.max(np.abs(fwd[cols].to_numpy(float) - prd[cols].to_numpy(float))))
        y = np.cumsum(rng.normal(size=300)) + 50
        ch = sdm.models.Chronos2(device=dev)
        yt = torch.tensor(y, dtype=torch.float32).reshape(-1, 1).to(dev)
        xc, xq = torch.empty(300, 0).to(dev), torch.empty(13, 0).to(dev)
        with torch.no_grad():
            fwd = ch(x_context=xc, y_context=yt, x_query=xq).to_arrow().to_pandas()
        ch.fit(xc, yt)
        prd = ch.predict(xq).to_arrow().to_pandas()
        diffs["chronos2"] = float(np.max(np.abs(fwd.to_numpy(float) - prd.to_numpy(float))))
        m.update({f"diff_{k}": v for k, v in diffs.items()})
        m["max_diff"] = max(diffs.values())

    def renders(m):
        out = Path(tempfile.mkdtemp(prefix="k0_10_"))
        rng = np.random.default_rng(1)
        n = 700
        df = pd.DataFrame({"a": rng.normal(size=n), "b": rng.exponential(size=n), "c": rng.choice(list("pqrs"), n), "k": 1.0})
        df["y"] = 2 * df.a - df.b + (df.c == "q") * 2 + rng.normal(0, 0.5, n)
        df["cls"] = np.where(df.y + rng.normal(size=n) > 1.0, "yes", "no")
        idx = pd.date_range("2012-01-01", periods=640, freq="W")
        yw = pd.Series(10 + 3 * np.sin(np.arange(640) * 2 * np.pi / 52) + rng.normal(size=640), index=idx)
        xw = pd.Series(rng.normal(size=640).cumsum() * 0.3, index=idx, name="backlog")
        yl = yw + np.r_[np.zeros(4), xw.to_numpy()[:-4]] * 2
        pages = {}
        for fam in ("regression", "classification", "chronos2", "chronos2_lead", "kumo_forecast"):
            try:
                if fam == "regression":
                    fit = T.fit(df[:550], ["a", "b", "c", "k"], "y", task="regression", size="small", device=dev)
                    path = R.write(fit, out / f"{fam}.html", query=df[550:], budget="quick", batches={"next": df[550:]})
                elif fam == "classification":
                    fit = T.fit(df[:550], ["a", "b", "c", "k"], "cls", task="classification", size="small", device=dev)
                    path = R.write(fit, out / f"{fam}.html", query=df[550:], budget="quick")
                elif fam == "chronos2":
                    F.chronos2(yw, horizon=13, device=dev)
                    path = R.write(None, out / f"{fam}.html", budget="quick")
                elif fam == "chronos2_lead":
                    F.chronos2_lead(yl, xw, 13, device=dev)
                    path = R.write(None, out / f"{fam}.html", budget="quick")
                else:
                    F.kumo_forecast(yw, 13, device="cpu")
                    path = R.write(None, out / f"{fam}.html", budget="quick")
                page = path.read_text()
                isl = set(re.findall(r'<script type="application/json" id="data-([^"]+)">', page))
                gaps = {g["section"] for g in json.loads(re.search(r'id="data-gaps">\n(.*?)\n</script>', page, re.S).group(1))}
                kind = "tabular" if fam in ("regression", "classification") else "forecast"
                missing = sorted(EXPECTED[kind] - isl - gaps)
                tour = _tour(path)
                habits = _habits(page)
                ok = not missing and not habits and not tour.get("errors") and not tour.get("failed") and "error" not in tour
                pages[fam] = {"ok": ok, "missing": missing, "gaps": sorted(gaps), "habits": habits[:5], "tour": tour,
                              "bytes": len(page)}
            except Exception as error:  # noqa: BLE001
                pages[fam] = {"ok": False, "error": f"{type(error).__name__}: {str(error)[:300]}"}
        m["pages"] = pages
        m["all_ok"] = all(p["ok"] for p in pages.values())
        m["tour_skipped"] = any("skipped" in (p.get("tour") or {}) for p in pages.values())

    arms = {"parity": run_arm(dict(spec["arms"]["parity"]), parity), "renders": run_arm(dict(spec["arms"]["renders"]), renders)}
    return {"data_sha": None, "arms": arms, "baseline": None}


REGISTRY = {"K0-10": k0_10, "K1-23": k5_23, "K1-24": k5_24, "K1-25": k5_25, "K1-26": k5_26, "K1-27": k5_27, "K1-28": k5_28}
