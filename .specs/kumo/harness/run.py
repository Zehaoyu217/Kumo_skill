"""Run experiments and append result records. Never edits or deletes a record.

python run.py --experiment K1-01 --pass first     one experiment
python run.py --phase 1 --pass full               one phase
python run.py --phase 0                           Phase 0 (pass is ignored)
python run.py --all --pass first                  everything the environment can run

--pass first: seeds limited to the first 3, size="small" unless size is the factor under test.
--pass full:  every seed, sizes as specified.
A cell is skipped when records for every arm already exist with the same experiment, cell, pass,
spec hash and package versions. A spec whose `needs` (weights, gpu, nim) are missing gets one
`skipped` record with the reason. K1-00 has stop_on_fail: if it misses, the run stops there.
"""
from __future__ import annotations

import argparse
import itertools
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import kb  # noqa: E402


def registry():
    from experiments import k0, k1, k5, k6, k7, k8
    return {**k0.REGISTRY, **k1.REGISTRY, **k5.REGISTRY, **k6.REGISTRY, **k7.REGISTRY, **k8.REGISTRY}


def cells(spec, pass_name):
    factors = dict(spec.get("factors") or {"seed": [0]})
    if pass_name == "first" and "seed" in factors:
        factors["seed"] = list(factors["seed"])[:3]
    keys = list(factors)
    for values in itertools.product(*(factors[k] for k in keys)):
        yield dict(zip(keys, values))


def key(rec):
    v = {k: rec.get(k) for k in ("sdm", "client", "torch", "python")}
    return json.dumps([rec["experiment"], rec.get("cell"), rec.get("pass"), rec.get("spec_sha"),
                       (rec.get("arm") or {}).get("name"), v], sort_keys=True, default=str)


def run_spec(spec, pass_name, caps, reg, existing):
    sid = spec["id"]
    pass_name = "full" if spec["phase"] == 0 else pass_name
    missing = [n for n in spec.get("needs", []) if not caps.get(n)]
    base = {"experiment": sid, "spec_sha": spec["_sha"], "pass": pass_name, **kb.versions()}
    if missing:
        rec = {**base, "run_id": kb.run_id(), "status": "skipped", "cell": None, "arm": None,
               "reason": f"needs {', '.join(missing)}", "error": None}
        if key(rec) not in existing:
            kb.append_record(rec)
            existing.add(key(rec))
        print(f"{sid}: skipped (needs {', '.join(missing)})")
        return True
    if sid not in reg:
        print(f"{sid}: no implementation registered")
        return True
    for cell in cells(spec, pass_name):
        arm_names = list(spec.get("arms", {})) or ["main"]
        probe = [key({**base, "cell": cell, "arm": {"name": a}}) for a in arm_names]
        if all(p in existing for p in probe):
            print(f"{sid} {cell}: already recorded")
            continue
        t0 = time.time()
        from experiments import common as C
        out = reg[sid](spec, cell, {"pass": pass_name})
        rid = kb.run_id()
        weights = "random" if cell.get("weights") == "random" else ("pretrained" if spec["phase"] else "random")
        for arm_name, res in out["arms"].items():
            rec = {**base, "run_id": rid, "status": "error" if res.get("error") else "ok",
                   "device": C.DEVICE, "threads": C.threads(), "weights": weights, "cell": cell,
                   "arm": {"name": arm_name, **(res.get("arm") or {})}, "data_sha": out.get("data_sha"),
                   "metrics": res.get("metrics", {}), "baseline": out.get("baseline"),
                   "warnings": res.get("warnings", []), "error": res.get("error"),
                   "cell_seconds": round(time.time() - t0, 1)}
            if key(rec) in existing:
                continue
            kb.append_record(rec)
            existing.add(key(rec))
        brief = {a: {k: v for k, v in r.get("metrics", {}).items()
                     if isinstance(v, (int, float, bool)) and not isinstance(v, list)}
                 for a, r in out["arms"].items()}
        errs = {a: r["error"][:120] for a, r in out["arms"].items() if r.get("error")}
        print(f"{sid} {cell} [{time.time() - t0:.0f}s] " + json.dumps(brief, default=str)[:600]
              + (f" ERRORS {errs}" if errs else ""), flush=True)
        if spec.get("stop_on_fail"):
            summary = out["arms"].get("summary", {}).get("metrics", {})
            if not summary.get("smoke_pass"):
                print(f"STOP: {sid} missed its pass rule ({summary}). Every later score depends on it.")
                return False
    return True


def main():
    ap = argparse.ArgumentParser()
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--experiment", nargs="+")
    g.add_argument("--phase", type=int)
    g.add_argument("--all", action="store_true")
    ap.add_argument("--pass", dest="pass_name", choices=["first", "full"], default="first")
    a = ap.parse_args()
    specs = kb.load_specs()
    if a.experiment:
        chosen = [specs[e] for e in a.experiment]
    elif a.phase is not None:
        chosen = [s for s in specs.values() if s["phase"] == a.phase]
    else:
        chosen = list(specs.values())
    caps = kb.capabilities()
    reg = registry()
    existing = {key(r) for r in kb.load_records()}
    print(f"capabilities: {caps} | versions: {kb.versions()} | pass: {a.pass_name}")
    for spec in sorted(chosen, key=lambda s: s["id"]):
        if not run_spec(spec, a.pass_name, caps, reg, existing):
            sys.exit(2)


if __name__ == "__main__":
    main()
