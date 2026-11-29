"""Recompute every claim verdict from the result records; append them to kb/results/verdicts.jsonl and
set each claim file's status. Only this script writes a claim's status.

python promote.py           # recompute, write, print a table
python promote.py --dry     # print only

Evidence used per experiment: records for the current spec hash and current package versions,
from the full pass when it exists, else the first pass. An arm whose call raised scores as a loss.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import math
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import kb  # noqa: E402

OPS = {"ge": lambda a, b: a >= b, "le": lambda a, b: a <= b, "gt": lambda a, b: a > b,
       "lt": lambda a, b: a < b, "eq": lambda a, b: a == b}


def current_records(spec, records):
    v = kb.versions()
    mine = [r for r in records if r["experiment"] == spec["id"] and r.get("spec_sha") == spec["_sha"]
            and all(r.get(k) == v[k] for k in ("sdm", "client", "torch", "python"))]
    if any(r.get("status") == "skipped" for r in mine):
        return "skipped", [r for r in mine if r.get("status") == "skipped"]
    for p in ("full", "first"):
        chosen = [r for r in mine if r.get("pass") == p and r.get("status") in ("ok", "error")]
        if chosen:
            return p, chosen
    return None, []


def by_cell(records, arm, metric):
    """{cell json: value or None (error / missing)}"""
    out = {}
    for r in records:
        if (r.get("arm") or {}).get("name") != arm:
            continue
        val = None if r.get("error") else (r.get("metrics") or {}).get(metric)
        out[json.dumps(r["cell"], sort_keys=True)] = val
    return out


def evaluate(rule, records):
    """-> (outcome pass|fail|mixed|untested, detail)"""
    t = rule["type"]
    if t == "record":
        return "untested", {"reason": "recorded only, no pass rule"}
    if t in ("beats", "within", "greater"):
        a, b = by_cell(records, rule["a"], rule["metric"]), by_cell(records, rule["b"], rule["metric"])
        cells = sorted(set(a) | set(b))
        if not cells:
            return "untested", {"reason": "no records"}
        if t == "beats":
            sign = 1 if rule["direction"] == "min" else -1
            diffs, wins = [], []
            for c in cells:
                va, vb = a.get(c), b.get(c)
                if va is None and vb is None:
                    continue
                if va is None:                      # a raised: a loss for a
                    diffs.append(math.inf)
                    wins.append(False)
                    continue
                if vb is None:
                    diffs.append(-math.inf)
                    wins.append(True)
                    continue
                d = sign * (va - vb)                # negative = a better
                diffs.append(d)
                wins.append(d < 0)
            finite = [d for d in diffs if math.isfinite(d)]
            n = len(finite)
            mean = sum(finite) / n if n else math.nan
            se = (math.sqrt(sum((d - mean) ** 2 for d in finite) / (n - 1)) / math.sqrt(n)) if n > 1 else math.inf
            infs_against = sum(d == math.inf for d in diffs)
            passed = n > 0 and infs_against == 0 and mean < 0 and abs(mean) > 2 * se
            reverse = n > 0 and (infs_against > 0 or (mean > 0 and abs(mean) > 2 * se))
            share = sum(wins) / len(wins) if wins else 0.0
            detail = {"n_cells": len(diffs), "mean_paired_diff": mean, "se": se, "a_better_share": share,
                      "a_errors": infs_against, "cells_where_a_better": [c for c, w in zip(cells, wins) if w]}
            if passed:
                return "pass", detail
            if reverse:
                return "fail", detail             # b wins by the same rule, or a raised
            if 0.2 <= share <= 0.8 and n >= 3:
                return "mixed", detail
            detail["reason"] = (f"inconclusive: a better in {sum(wins)}/{len(wins)} cells but |mean| "
                                f"{abs(mean):.3g} <= 2 se {2 * se:.3g}; needs more cells")
            return "untested", detail
        va = [v for v in a.values() if v is not None]
        vb = [v for v in b.values() if v is not None]
        if not va or not vb:
            return "fail", {"reason": "an arm has no successful cell", "a_n": len(va), "b_n": len(vb)}
        ma, mb = sum(va) / len(va), sum(vb) / len(vb)
        if t == "within":
            ok = abs(ma - mb) <= rule["tol"]
            return ("pass" if ok else "fail"), {"mean_a": ma, "mean_b": mb, "diff": ma - mb, "tol": rule["tol"],
                                                 "n": min(len(va), len(vb))}
        ok = ma - mb > rule["margin"]
        return ("pass" if ok else "fail"), {"mean_a": ma, "mean_b": mb, "diff": ma - mb, "margin": rule["margin"]}
    if t == "threshold":
        vals = by_cell(records, rule["arm"], rule["metric"])
        good = [v for v in vals.values() if v is not None]
        if not vals:
            return "untested", {"reason": "no records"}
        if len(good) < len(vals):
            return "fail", {"reason": "an arm call raised or the metric is missing", "n": len(vals), "ok_n": len(good)}
        agg = {"mean": sum(good) / len(good), "min": min(good), "max": max(good)}
        if rule.get("agg", "mean") == "all":
            ok = all(OPS[rule["op"]](v, rule["value"]) for v in good)
            return ("pass" if ok else "fail"), {"values": good}
        x = agg[rule.get("agg", "mean")]
        ok = OPS[rule["op"]](x, rule["value"])
        held = [c for c, v in vals.items() if v is not None and OPS[rule["op"]](v, rule["value"])]
        detail = {"agg": rule.get("agg", "mean"), "value": x, "threshold": rule["value"], "n": len(good),
                  "cells_where_held": held, **{f"cell_{k}": v for k, v in agg.items()}}
        if ok:
            return "pass", detail
        if 0.2 <= len(held) / len(good) <= 0.8 and len(good) >= 3:
            return "mixed", detail
        return "fail", detail
    if t == "all_true":
        vals = by_cell(records, rule["arm"], rule["metric"])
        if not vals:
            return "untested", {"reason": "no records"}
        good = [v for v in vals.values() if v is not None]
        ok = len(good) == len(vals) and all(bool(v) for v in good)
        return ("pass" if ok else "fail"), {"values": list(vals.values()), "n": len(vals)}
    raise ValueError(f"unknown rule type {t}")


def combine(outcomes):
    """outcomes: [(experiment, verdict_if_pass_or_fail, outcome, detail)] -> (status, scope)"""
    tested = [o for o in outcomes if o[2] != "untested"]
    untested = [o for o in outcomes if o[2] == "untested"]
    if not tested:
        reasons = sorted({f"{o[0]}: {o[3].get('reason', 'untested')}" for o in untested})
        return "untested", "; ".join(reasons)
    statuses = {o[1] for o in tested}
    note = "; ".join(sorted({f"{o[0]} untested ({o[3].get('reason', '')})" for o in untested}))
    if statuses == {"verified"}:
        return "verified", note or None
    if statuses == {"refuted"}:
        return "refuted", note or None
    held = "; ".join(f"{o[0]}: {o[2]}" for o in tested)
    return "mixed", (held + ("; " + note if note else ""))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry", action="store_true")
    a = ap.parse_args()
    specs, claims, records = kb.load_specs(), kb.load_claims(), kb.load_records()
    per_claim = defaultdict(list)
    for spec in specs.values():
        pass_used, recs = current_records(spec, records)
        for chk in spec.get("checks", []):
            if pass_used == "skipped":
                outcome, detail = "untested", {"reason": recs[0].get("reason", "skipped")}
            elif not recs:
                outcome, detail = "untested", {"reason": "not run"}
            else:
                outcome, detail = evaluate(chk["rule"], recs)
            if outcome == "pass":
                verdict = chk["on_pass"]
            elif outcome == "fail":
                verdict = chk["on_fail"]
            elif outcome == "mixed":
                verdict = "mixed"
            else:
                verdict = "untested"
            per_claim[chk["claim"]].append((spec["id"], verdict, outcome,
                                            {**detail, "pass": pass_used, "rule": chk["rule"]}))
    now = dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")
    rows = []
    for cid in sorted(claims):
        outs = per_claim.get(cid, [])
        if not outs:
            status, scope = "untested", "no experiment checks this claim"
        else:
            status, scope = combine(outs)
        rows.append((cid, status, scope, outs))
        if a.dry:
            continue
        with (kb.RESULTS / "verdicts.jsonl").open("a") as f:
            f.write(json.dumps({"time": now, "claim": cid, "status": status, "scope": scope,
                                "evidence": [{"experiment": e, "verdict": v, "outcome": o, "detail": d}
                                             for e, v, o, d in outs]}, default=str) + "\n")
        if claims[cid].get("status") != status or claims[cid].get("scope") != scope:
            kb.write_claim_status(cid, status, scope if status in ("mixed", "untested", "verified") else None)
    width = max(len(r[0]) for r in rows)
    for cid, status, scope, outs in rows:
        ev = ", ".join(f"{e}:{o}" for e, v, o, d in outs)
        print(f"{cid.ljust(width)}  {status:9s}  {ev}" + (f"  [{scope[:90]}]" if scope else ""))
    counts = defaultdict(int)
    for r in rows:
        counts[r[1]] += 1
    print("== " + ", ".join(f"{k} {v}" for k, v in sorted(counts.items())) + " ==")


if __name__ == "__main__":
    main()
