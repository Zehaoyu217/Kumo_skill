"""Phase 0: reproduce what ran in chat. Each function returns {"data_sha", "arms": {arm: result}}."""
from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

HARNESS = Path(__file__).resolve().parents[1]
REPO = HARNESS.parents[2]
PY = sys.executable

# The brief's K0-03 table (chat sandbox, one pinned core): args -> (predict seconds, peak RSS GB)
BRIEF_BENCH = {
    "tab small regression 2000 8 80 1": (3.2, 1.20), "tab small regression 2000 8 80 8": (24.0, 1.22),
    "tab large regression 2000 8 80 1": (16.1, 2.10), "tab large regression 2000 8 80 8": (131.3, 2.16),
    "tab small classification 10000 30 1000 1": (69.6, 3.30),
    "tab large classification 10000 30 1000 1": (288.0, 5.57),
    "forecast 520 13 1.0": (1.1, 2.13), "forecast 700 13 0.7": (3.0, 2.15),
}


def _ok(metrics, warnings=None):
    return {"metrics": metrics, "warnings": warnings or [], "error": None}


def _sh(args, env=None, timeout=1800):
    import os
    p = subprocess.run(args, cwd=HARNESS, capture_output=True, text=True, timeout=timeout,
                       env={**os.environ, **(env or {})})
    return p.returncode, p.stdout, p.stderr


def k0_01(spec, cell, opts):
    code, out, err = _sh([PY, "reference_check.py"])
    expected = (HARNESS / "expected" / "reference_check.txt").read_text().splitlines()
    got = [re.sub(r" +\[[0-9.]+s\]$", "", line) for line in out.splitlines()]
    part_a = lambda lines: [x for x in lines[:lines.index(next(x for x in lines if x.startswith("== B")))]]
    exact_a = part_a(got) == part_a(expected)
    arms = {}
    for line in got:
        m = re.match(r"(PASS|FAIL)  (B\d|C\d) ", line)
        if m:
            arms[m.group(2)] = _ok({"pass": m.group(1) == "PASS", "line": line[:300]})
    env_line = next((x for x in got if x.startswith("sdm ")), "")
    exp_env = next((x for x in expected if x.startswith("sdm ")), "")
    diffs = [f"{a} != {b}" for a, b in zip(got, expected) if a != b]
    arms["summary"] = _ok({"all_passed": len(arms) == 8 and all(a["metrics"]["pass"] for a in arms.values()),
                           "part_a_exact": exact_a, "exit_code": code, "env_line": env_line,
                           "expected_env_line": exp_env, "differences": diffs})
    return {"data_sha": None, "arms": arms}


def k0_02(spec, cell, opts):
    code, out, err = _sh([PY, "pql_check.py"])
    expected = (HARNESS / "expected" / "pql_check.txt").read_text()
    norm = lambda s: [x.rstrip() for x in s.strip().splitlines()]
    return {"data_sha": None, "arms": {"parser": _ok({
        "all_expected": "== 10 as expected, 0 unexpected ==" in out, "identical_to_expected": norm(out) == norm(expected),
        "exit_code": code}), "client_health_first": _health_first()}}


def _health_first():
    """A malformed and a valid query against an unreachable server must fail the same way, at the
    health check, if the client validates nothing before a server answers."""
    sys.path.insert(0, str(HARNESS))
    import generators as G
    from kumo_relational_client import RelationalClient, relational
    t = G.make_vendor_tables(n_vendors=50, months=12, seed=0)
    T = relational.LocalTable
    g = relational.Graph(tables=[T(t["vendors"], name="vendors", primary_key="vendor_id"),
                                 T(t["incidents"], name="incidents", primary_key="incident_id", time_column="opened_at")])
    g.link("incidents", "vendor_id", "vendors")
    errs = {}
    for name, q in [("malformed", "PREDICT FOR EACH vendors.vendor_id"),
                    ("valid", "PREDICT COUNT(incidents.*, 0, 90, days) > 0 FOR EACH vendors.vendor_id")]:
        try:
            RelationalClient(url="http://127.0.0.1:9").relational(g).predict(q, indices=["V00000"])
            errs[name] = "no error"
        except Exception as error:
            errs[name] = f"{type(error).__name__}: {error}"
    endpoint = "/v1/health/ready" if "/v1/health/ready" in errs["malformed"] else None
    same = errs["malformed"] == errs["valid"]
    return _ok({"health_first": same and "/v1/health" in errs["malformed"], "same_error_for_both": same,
                "endpoint": endpoint, "errors": {k: v[:300] for k, v in errs.items()}})


def k0_03(spec, cell, opts):
    import os
    load_before = os.getloadavg()
    code, out, err = _sh(["bash", "bench_all.sh", PY], timeout=3600)
    load_after = os.getloadavg()
    rows = {}
    for line in out.splitlines():
        m = re.match(r"TAB size=(\w+) task=(\w+) ctx=(\d+)x(\d+) query=(\d+) est=(\d+) .*predict=([\d.]+)s "
                     r"peak_rss=([\d.]+)GB", line)
        f = re.match(r"FORECAST R=(\d+) H=(\d+) alpha=([\d.]+) .*predict=([\d.]+)s peak_rss=([\d.]+)GB", line)
        if m:
            key = f"tab {m[1]} {m[2]} {m[3]} {m[4]} {m[5]} {m[6]}"
            rows.setdefault(key, (float(m[7]), float(m[8])))      # first run of a repeated row
        elif f:
            rows[f"forecast {f[1]} {f[2]} {f[3]}"] = (float(f[4]), float(f[5]))
    t = {k: v[0] for k, v in rows.items()}
    r_small = t["tab small regression 2000 8 80 8"] / t["tab small regression 2000 8 80 1"]
    r_large = t["tab large regression 2000 8 80 8"] / t["tab large regression 2000 8 80 1"]
    size = [t["tab large regression 2000 8 80 1"] / t["tab small regression 2000 8 80 1"],
            t["tab large regression 2000 8 80 8"] / t["tab small regression 2000 8 80 8"],
            t["tab large classification 10000 30 1000 1"] / t["tab small classification 10000 30 1000 1"]]
    rss_dev = {k: round(rows[k][1] / BRIEF_BENCH[k][1] - 1, 3) for k in BRIEF_BENCH if k in rows}
    speed = {k: round(BRIEF_BENCH[k][0] / rows[k][0], 2) for k in BRIEF_BENCH if k in rows and rows[k][0] > 0}
    panel_rows = ["tab small regression 2000 8 80 8", "tab large regression 2000 8 80 8"]   # panel-sized: 2,000 x 8
    panel_ok = all(rows[k][0] < 600 and rows[k][1] < 3.0 for k in panel_rows if k in rows)
    # Timing verdicts need a machine that is not oversubscribed: above one runnable process per core the
    # single-core times measure the other jobs, so the timing metrics are undefined (None) and their claims
    # stay untested. Peak RSS does not depend on load and is always scored.
    loaded = max(load_before[0], load_after[0]) > (os.cpu_count() or 1)
    return {"data_sha": None, "arms": {"structure": _ok({
        "est8_over_est1_small": round(r_small, 2), "est8_over_est1_large": round(r_large, 2),
        "machine_loaded": loaded,
        "estimators_linear": None if loaded else (6 <= r_small <= 10 and 6 <= r_large <= 10),
        "large_over_small": [round(x, 2) for x in size],
        "size_ratio_ok": None if loaded else all(3 <= x <= 7 for x in size),
        "rss_rel_dev_vs_brief": rss_dev, "rss_outside_25pct_any": any(abs(x) > 0.25 for x in rss_dev.values()),
        "rss_rows_outside_25pct": sum(abs(x) > 0.25 for x in rss_dev.values()),
        "speedup_vs_chat": speed, "panel_scale_minutes_under_3gb": None if loaded else panel_ok,
        "load_avg_1m_before_after": [round(load_before[0], 2), round(load_after[0], 2)],
        "cores": os.cpu_count(), "rows": {k: {"seconds": v[0], "peak_rss_gb": v[1]} for k, v in rows.items()},
        "exit_code": code})}}


def k0_04(spec, cell, opts):
    import os
    arm = spec["arms"]["order"]
    args = [PY, "k0_04_class_order.py", "--unseeded", str(arm["unseeded"]), "--seeded", str(arm["seeded"])]
    if cell["weights"] == "pretrained":
        args.append("--real")
    code, out, err = _sh(args, env={"KUMO_THREADS": os.environ.get("KUMO_THREADS", "1")})
    rec = json.loads(out[out.index("{"):])
    seeded = rec["seeded"]
    return {"data_sha": None, "arms": {"order": _ok({
        "unseeded_orders_distinct": rec["unseeded_orders_distinct"],
        "seeded_orders_distinct": rec["seeded_orders_distinct"],
        "unstable_unseeded_stable_seeded": rec["unseeded_orders_distinct"] >= 2 and rec["seeded_orders_distinct"] == 1,
        "seeded_order": seeded[0], "seeded_not_sorted": seeded[0] != sorted(seeded[0]),
        "unseeded_counts": {o: sum(",".join(u) == o for u in rec["unseeded"])
                            for o in {",".join(u) for u in rec["unseeded"]}}})}}


def k0_05(spec, cell, opts):
    cap = REPO / "skills" / "kumo" / "tools" / "capabilities.py"
    code, out, err = _sh([PY, str(cap), "--check"])
    cards = json.loads((REPO / "skills" / "kumo" / "reference" / "capabilities.json").read_text())
    e = cards["relational_engine"]
    brief = spec["brief_limits"]
    diffs = []
    if e["_MAX_CONTEXT_SIZE"] != brief["context_by_mode"]:
        diffs.append(f"context sizes {e['_MAX_CONTEXT_SIZE']} vs brief {brief['context_by_mode']}")
    if e["_DEFAULT_NUM_NEIGHBORS"] != brief["fanout"]:
        diffs.append("fan-out differs")
    for k, b in [("_MAX_HOPS", "max_hops"), ("_MAX_SUBGRAPH_TABLES", "max_tables")]:
        if e[k] != brief[b]:
            diffs.append(f"{k} {e[k]} vs brief {brief[b]}")
    if e["_MAX_SIZE"] != brief["request_mib"] * 2**20:
        diffs.append(f"request size {e['_MAX_SIZE']} vs brief {brief['request_mib']} MiB")
    pred = e["_MAX_PRED_SIZE"]
    pred_ok = pred.get("default") == 1000 and pred.get("temporal_link_prediction") == 200
    diffs.append(f"prediction rows per call {pred} vs brief '200 calls' for forecast or ranking steps")
    ne = e["inference_configs"]["InferenceConfig"]["num_estimators"]["constraints"]
    if not any("le=4" in c for c in ne):
        diffs.append(f"server estimators constraint {ne} vs brief 1 to 4")
    import torch
    import sdm
    small = sdm.models.KumoTabular(task="regression", size="small")
    n_small = sum(p.numel() for p in small.parameters())
    diffs.append(f"KumoTabular small parameters {n_small:,} vs brief {brief['tabular_small_params_m']}M")
    tfm = cards["models"].get("TimesFM3", {}).get("init") or ""
    return {"data_sha": None, "arms": {"cards": _ok({
        "current": code == 0, "check_output": out.strip()[:300], "differences": diffs,
        "pred_size_1000_200": pred_ok, "timesfm_needs_licence": "accept_license" in tfm,
        "small_params": n_small, "small_params_28_47m": abs(n_small / 1e6 - 28.47) < 0.01,
        "models": sorted(cards["models"]), "torch": torch.__version__})}}


def k0_06(spec, cell, opts):
    """Apple MPS against CPU on one K1-01 cell (large, 8 estimators)."""
    code, out, err = _sh([PY, "mps_probe.py"], timeout=1800)
    rec = json.loads(out.strip().splitlines()[-1])
    cpu, mps = rec.get("cpu", {}), rec.get("mps", {})
    ok = "rmse_y" in cpu and "rmse_y" in mps
    rel = abs(mps["rmse_y"] / cpu["rmse_y"] - 1) if ok else None
    return {"data_sha": None, "arms": {"mps_vs_cpu": _ok({
        "mps_runs": "rmse_y" in mps, "cpu_seconds": cpu.get("seconds"), "mps_seconds": mps.get("seconds"),
        "speedup": round(cpu["seconds"] / mps["seconds"], 2) if ok else None, "rmse_rel_diff": rel,
        "max_abs_diff_q500": rec.get("max_abs_diff_q500"),
        "mps_matches_cpu": bool(ok and rel < 0.01), "mps_error": mps.get("error")})}}


def k0_07(spec, cell, opts):
    code, out, err = _sh([PY, "-m", "unittest", "discover", "-s", "tests", "-v"])
    lines = (out + err).splitlines()
    ran = next((x for x in lines if x.startswith("Ran ")), "")
    names = [x.split(" (")[0] for x in lines if x.endswith("... ok")]
    return {"data_sha": None, "arms": {"unittest": _ok({
        "all_passed": code == 0, "summary": ran, "tests_ok": len(names), "tests": names,
        "failures": [x for x in lines if x.endswith(("FAIL", "ERROR"))][:10]})}}


def k0_08(spec, cell, opts):
    """MPS and float64: from_pandas(device='mps') on diabetes (a float64 categorical column), the
    float32 cast, and the CPU-then-.to('mps') route."""
    import torch
    import sdm
    from sklearn.datasets import load_diabetes
    df = load_diabetes(as_frame=True).frame

    def mae(t, dev):
        ctx, qry = t[:300], t[300:]
        mdl = sdm.models.KumoTabular(task="regression", size="small", device=dev)
        with torch.no_grad():
            q = mdl(x_context=ctx.drop_columns("target"), y_context=ctx["target"],
                    x_query=qry.drop_columns("target"), generator=torch.Generator(device=dev).manual_seed(0))
        med = q["q500"].numerical.squeeze(-1).float().cpu()
        return float((med - qry["target"].numerical.squeeze(-1).float().cpu()).abs().mean())

    def attempt(fn):
        try:
            return {"ok": True, "mae": round(fn(), 3)}
        except Exception as error:
            return {"ok": False, "error": f"{type(error).__name__}: {str(error)[:160]}"}

    f32 = df.astype("float32")
    direct = attempt(lambda: mae(sdm.TableTensor.from_pandas(df, stypes=sdm.infer_stypes(df), device="mps"), "mps"))
    moved = attempt(lambda: mae(sdm.TableTensor.from_pandas(df, stypes=sdm.infer_stypes(df), device="cpu").to("mps"), "mps"))
    cast = attempt(lambda: mae(sdm.TableTensor.from_pandas(f32, stypes=sdm.infer_stypes(f32), device="mps"), "mps"))
    cpu = attempt(lambda: mae(sdm.TableTensor.from_pandas(df, stypes=sdm.infer_stypes(df), device="cpu"), "cpu"))
    return {"data_sha": None, "arms": {"float64_on_mps": _ok({
        "direct_fails": not direct["ok"], "moved_fails": not moved["ok"], "float32_cast_works": cast["ok"],
        "float32_mae": cast.get("mae"), "cpu_mae": cpu.get("mae"), "direct": direct, "moved": moved,
        "trap_and_fix": (not direct["ok"]) and (not moved["ok"]) and cast["ok"]}),
        "forecast_on_mps": _ok(forecast_on_mps())}}


def forecast_on_mps():
    """The forecast models on MPS with float32 inputs already on the device: Kumo Forecast against its CPU
    run, Chronos-2 against its CPU run (same series, same covariate path)."""
    import numpy as np
    import torch
    import sdm
    rng = np.random.default_rng(0)
    y = np.cumsum(rng.normal(size=600)).astype(np.float32)[:, None]
    x = rng.normal(size=(600, 1)).astype(np.float32)
    xf = rng.normal(size=(8, 1)).astype(np.float32)

    def run(cls, dev, **kw):
        m = getattr(sdm.models, cls)(device=dev, **kw)
        t = lambda a: torch.tensor(a).to(dev)
        with torch.no_grad():
            if cls == "KumoForecast":
                return m(x_context=t(x), y_context=t(y), x_query=torch.empty(13, 0).to(dev)).numerical.cpu().numpy()
            return m(x_context=t(x[-120:]), y_context=t(y[-120:]), x_query=t(xf)).to_arrow().to_pandas().to_numpy()

    out = {}
    for cls in ("KumoForecast", "Chronos2"):
        ref = run(cls, "cpu")
        try:
            got = run(cls, "mps")
            out[cls] = {"mps_ok": True, "max_abs_diff_vs_cpu": float(np.abs(got - ref).max())}
        except Exception as error:
            out[cls] = {"mps_ok": False, "error": f"{type(error).__name__}: {str(error)[:200]}"}
    kf, c2 = out["KumoForecast"], out["Chronos2"]
    return {"kumo_forecast": kf, "chronos2": c2,
            "kumo_forecast_mps_float64_error": (not kf["mps_ok"]) and "float64" in kf.get("error", ""),
            "chronos2_mps_matches_cpu": c2["mps_ok"] and c2["max_abs_diff_vs_cpu"] < 1e-3}


def examples_sha(folder) -> str:
    """Hash of every example script; harness/manual.py refuses to quote outputs recorded for other scripts."""
    import hashlib
    h = hashlib.sha256()
    for f in sorted(Path(folder).glob("*.py")):
        h.update(f.name.encode() + b"\0" + f.read_bytes())
    return h.hexdigest()[:16]


def k0_09(spec, cell, opts):
    """Run every script in skills/kumo/examples from its own folder and keep what it prints."""
    import time
    folder = REPO / "skills" / "kumo" / "examples"
    m = {"outputs": {}, "seconds": {}, "failed": []}
    for name in spec["arms"]["examples"]["scripts"]:
        t0 = time.time()
        p = subprocess.run([PY, str(folder / f"{name}.py")], cwd=folder, capture_output=True, text=True,
                           timeout=1800)
        m["seconds"][name] = round(time.time() - t0, 1)
        m["outputs"][name] = p.stdout
        if p.returncode:
            m["failed"].append({"script": name, "stderr_tail": p.stderr[-800:]})
    m["all_ok"] = not m["failed"]
    m["scripts_run"] = len(m["outputs"])
    m["examples_sha"] = examples_sha(folder)
    return {"data_sha": None, "arms": {"examples": _ok(m)}}


REGISTRY = {"K0-08": k0_08, "K0-01": k0_01, "K0-02": k0_02, "K0-03": k0_03, "K0-04": k0_04, "K0-05": k0_05, "K0-06": k0_06,
            "K0-07": k0_07, "K0-09": k0_09}
