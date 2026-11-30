"""Recompute every claim verdict from the result records; append them to kb/results/verdicts.jsonl and
set each claim file's status. Only this script writes a claim's status.

python promote.py           # recompute, write, print a table
python promote.py --dry     # print only
python promote.py --dry --no-gate   # what the rules alone conclude, before multiplicity control

Evidence used per experiment: records for the current spec hash and current package versions,
from the full pass when it exists, else the first pass. An arm whose call raised makes its checks untested.

Multiplicity control (grill round 5, finding 16): every Phase-1 check with sampling error (beats, within,
greater, threshold) gets one-sided p-values for its pass and its fail direction from the per-cell values, and
a two-sided p = 2 min(p_pass, p_fail). Benjamini-Hochberg at q = 0.05 runs over that family; a pass or a fail
whose q exceeds 0.05 becomes untested (inconclusive), with the reason recorded. Holm's family-wise decision is
recorded beside it. Outside the family: Phase 0 (software and environment checks), all_true (facts that do not
vary by seed), one-cell checks (no error estimate) and universal rules that failed in a cell (a counterexample).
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
OPS.update({">=": OPS["ge"], "<=": OPS["le"], ">": OPS["gt"], "<": OPS["lt"], "==": OPS["eq"]})   # symbol spellings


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
    """{cell json: value or None (metric missing or undefined in that cell)}"""
    out = {}
    for r in records:
        if (r.get("arm") or {}).get("name") != arm:
            continue
        val = None if r.get("error") else (r.get("metrics") or {}).get(metric)
        if isinstance(val, float) and not math.isfinite(val):     # NaN or inf: undefined in that cell
            val = None
        out[json.dumps(r["cell"], sort_keys=True)] = val
    return out


def arm_errors(records, arms):
    """[(arm, cell, error)] for records of these arms whose call raised."""
    return [((r.get("arm") or {}).get("name"), r.get("cell"), r["error"]) for r in records
            if (r.get("arm") or {}).get("name") in arms and r.get("error")]


def too_sparse(vals):
    """True when fewer than half the cells (and fewer than one) carry a value."""
    good = sum(v is not None for v in vals.values())
    return good == 0 or good < len(vals) / 2


def evaluate(rule, records):
    """-> (outcome pass|fail|mixed|untested, detail)

    An arm that raised makes the check untested: a broken run (a missing package, a device error)
    is fixed and rerun, never scored as evidence about the claim. A metric that is missing or
    undefined in a cell (for example a gap share where there was no gap) drops that cell; with
    values in fewer than half the cells the check is untested.
    """
    t = rule["type"]
    if t == "record":
        return "untested", {"reason": "recorded only, no pass rule"}
    involved = [rule[k] for k in ("a", "b", "arm") if k in rule]
    errs = arm_errors(records, involved)
    if errs:
        arm, cell, err = errs[0]
        return "untested", {"reason": f"{arm} raised in {len(errs)} cell(s), first {cell}: {err[:120]}",
                            "n_errors": len(errs)}
    if t in ("beats", "within", "greater"):
        a, b = by_cell(records, rule["a"], rule["metric"]), by_cell(records, rule["b"], rule["metric"])
        cells = sorted(set(a) | set(b))
        if not cells:
            return "untested", {"reason": "no records"}
        if t == "beats":
            sign = 1 if rule["direction"] == "min" else -1
            diffs, wins = [], []
            paired, skipped = [], []
            for c in cells:
                va, vb = a.get(c), b.get(c)
                if va is None or vb is None:        # metric missing in one arm: no pair in this cell
                    skipped.append(c)
                    continue
                paired.append(c)
                d = sign * (va - vb)                # negative = a better
                diffs.append(d)
                wins.append(d < 0)
            if len(paired) == 0 or len(paired) < len(cells) / 2:
                return "untested", {"reason": f"paired values in {len(paired)} of {len(cells)} cells",
                                    "skipped_cells": skipped}
            n = len(diffs)
            mean = sum(diffs) / n
            se = (math.sqrt(sum((d - mean) ** 2 for d in diffs) / (n - 1)) / math.sqrt(n)) if n > 1 else math.inf
            passed = mean < 0 and abs(mean) > 2 * se
            reverse = mean > 0 and abs(mean) > 2 * se
            share = sum(wins) / len(wins)
            detail = {"n_cells": n, "mean_paired_diff": mean, "se": se, "a_better_share": share,
                      "skipped_cells": skipped, "cells_where_a_better": [c for c, w in zip(paired, wins) if w]}
            if passed:
                return "pass", detail
            if reverse:
                return "fail", detail             # b wins by the same rule
            if 0.2 <= share <= 0.8 and n >= 3:
                return "mixed", detail
            detail["reason"] = (f"inconclusive: a better in {sum(wins)}/{len(wins)} cells but |mean| "
                                f"{abs(mean):.3g} <= 2 se {2 * se:.3g}; needs more cells")
            return "untested", detail
        va = [v for v in a.values() if v is not None]
        vb = [v for v in b.values() if v is not None]
        if too_sparse(a) or too_sparse(b):
            return "untested", {"reason": "metric missing in more than half the cells of an arm",
                                "a_n": len(va), "b_n": len(vb), "cells": len(cells)}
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
        missing = [c for c, v in vals.items() if v is None]
        if too_sparse(vals):
            return "untested", {"reason": f"metric in {len(good)} of {len(vals)} cells", "missing_cells": missing}
        agg = {"mean": sum(good) / len(good), "min": min(good), "max": max(good)}
        if rule.get("agg", "mean") == "all":
            ok = all(OPS[rule["op"]](v, rule["value"]) for v in good)
            return ("pass" if ok else "fail"), {"values": good, "missing_cells": missing}
        x = agg[rule.get("agg", "mean")]
        ok = OPS[rule["op"]](x, rule["value"])
        held = [c for c, v in vals.items() if v is not None and OPS[rule["op"]](v, rule["value"])]
        detail = {"agg": rule.get("agg", "mean"), "value": x, "threshold": rule["value"], "n": len(good),
                  "missing_cells": missing, "cells_where_held": held, **{f"cell_{k}": v for k, v in agg.items()}}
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
        if too_sparse(vals):
            return "untested", {"reason": f"metric in {len(good)} of {len(vals)} cells"}
        ok = all(bool(v) for v in good)
        return ("pass" if ok else "fail"), {"values": list(vals.values()), "n": len(good),
                                             "missing_cells": [c for c, v in vals.items() if v is None]}
    raise ValueError(f"unknown rule type {t}")


# ---------------------------------------------------------------- uncertainty and multiplicity
Q_LEVEL = 0.05
FAMILY_RULES = ("beats", "within", "greater", "threshold")
PASS_SIDE = {"ge": "gt", "gt": "gt", ">=": "gt", ">": "gt", "le": "lt", "lt": "lt", "<=": "lt", "<": "lt"}


def _tdist():
    from scipy import stats
    return stats.t, stats.binom


def _mean_se(xs):
    n = len(xs)
    m = sum(xs) / n
    sd = math.sqrt(sum((x - m) ** 2 for x in xs) / (n - 1)) if n > 1 else math.nan
    return m, sd / math.sqrt(n) if n > 1 else math.nan


def _t_one_sided(xs, side):
    """p for H0 mean = 0 against mean > 0 (side "gt") or mean < 0 (side "lt"), t with n-1 df.
    -> (p_side, p_other) or None with fewer than 2 values."""
    if len(xs) < 2:
        return None
    t_, _ = _tdist()
    m, se = _mean_se(xs)
    if max(xs) == min(xs) or se == 0 or math.isnan(se):   # identical values (rates of 1.0): a sign test, not p = 0
        if m == 0:
            return 1.0, 1.0
        p_sign = float(0.5 ** len(xs))
        gt, lt = (p_sign, 1.0) if m > 0 else (1.0, p_sign)
        return (gt, lt) if side == "gt" else (lt, gt)
    z = m / se
    p_gt, p_lt = float(t_.sf(z, len(xs) - 1)), float(t_.cdf(z, len(xs) - 1))
    return (p_gt, p_lt) if side == "gt" else (p_lt, p_gt)


def _paired(records, rule, shift=0.0, sign=1.0):
    a, b = by_cell(records, rule["a"], rule["metric"]), by_cell(records, rule["b"], rule["metric"])
    return [sign * (a[c] - b[c]) - shift for c in sorted(set(a) & set(b))
            if a.get(c) is not None and b.get(c) is not None]


def _is_bool(vals):
    """Yes/no cells (JSON true/false). A rate that happens to be 0.0 or 1.0 is not one."""
    return all(isinstance(v, bool) for v in vals)


def p_values(rule, records):
    """One-sided p-values of a check: p_pass (the data favour the rule's pass side by chance alone at the
    boundary) and p_fail (the same for the fail side). -> dict, or None when the check has no sampling error
    to test (see the module docstring)."""
    t = rule["type"]
    if t == "beats":
        sign = 1.0 if rule["direction"] == "min" else -1.0
        d = _paired(records, rule, sign=sign)          # negative = a better
        r = _t_one_sided(d, "lt")
        return None if r is None else {"p_pass": r[0], "p_fail": r[1], "n": len(d), "test": "paired t"}
    if t == "greater":
        d = _paired(records, rule, shift=rule["margin"])
        r = _t_one_sided(d, "gt")
        return None if r is None else {"p_pass": r[0], "p_fail": r[1], "n": len(d), "test": "paired t"}
    if t == "within":
        d = _paired(records, rule)
        tol = rule["tol"]
        lo, hi = _t_one_sided([x + tol for x in d], "gt"), _t_one_sided([x - tol for x in d], "lt")
        if lo is None or hi is None:
            return None
        # TOST: equivalent when both one-sided tests reject; different when either opposite side does
        return {"p_pass": max(lo[0], hi[0]), "p_fail": min(lo[1], hi[1]), "n": len(d), "test": "TOST"}
    if t == "threshold":
        side = PASS_SIDE.get(rule["op"])
        vals = [v for v in by_cell(records, rule["arm"], rule["metric"]).values() if v is not None]
        n = len(vals)
        if side is None or n < 2:
            return None
        agg, v0 = rule.get("agg", "mean"), rule["value"]
        _, binom = _tdist()
        every = agg == "all" or (agg == "min" and side == "gt") or (agg == "max" and side == "lt")
        if agg in ("min", "max") and not every:   # "some cell holds": existence needs no test either way
            return None
        if every:                                 # every cell must hold: a sign test against a coin flip
            held = sum(OPS[rule["op"]](v, v0) for v in vals)
            if held < n:
                return None                       # a counterexample decides a universal rule
            return {"p_pass": float(0.5 ** n), "p_fail": 1.0, "n": n, "test": "sign test, every cell held"}
        if _is_bool(vals) and ((side == "gt" and v0 >= 1) or (side == "lt" and v0 <= 0)):
            held = sum(OPS[rule["op"]](float(v), v0) for v in vals)      # a share of 1 (or 0): every cell
            if held < n:
                return None
            return {"p_pass": float(0.5 ** n), "p_fail": 1.0, "n": n, "test": "sign test, every cell held"}
        if _is_bool(vals):                        # a share of yes/no cells: exact binomial at the threshold
            k = int(sum(bool(v) for v in vals))
            p_ge, p_le = float(binom.sf(k - 1, n, v0)), float(binom.cdf(k, n, v0))
            pp, pf = (p_ge, p_le) if side == "gt" else (p_le, p_ge)
            return {"p_pass": pp, "p_fail": pf, "n": n, "test": "exact binomial"}
        r = _t_one_sided([v - v0 for v in vals], side)
        return None if r is None else {"p_pass": r[0], "p_fail": r[1], "n": n, "test": "one-sample t"}
    return None


def bh_adjust(ps):
    """Benjamini-Hochberg adjusted p-values (q-values), in the input order."""
    m = len(ps)
    order = sorted(range(m), key=lambda i: ps[i])
    q = [0.0] * m
    best = 1.0
    for rank in range(m, 0, -1):
        i = order[rank - 1]
        best = min(best, ps[i] * m / rank)
        q[i] = min(1.0, best)
    return q


def holm_reject(ps, alpha=Q_LEVEL):
    m = len(ps)
    out = [False] * m
    for rank, i in enumerate(sorted(range(m), key=lambda i: ps[i])):
        if ps[i] > alpha / (m - rank):
            break
        out[i] = True
    return out


def gate(items, q=Q_LEVEL, enabled=True):
    """items: [{"outcome", "detail", "pv"}]. BH over the items with p-values; outcomes whose q exceeds q
    become untested. Returns the items that changed."""
    fam = [it for it in items if it.get("pv") is not None]
    if not fam:
        return []
    for it in fam:
        pv = it["pv"]
        pv["p_two"] = min(1.0, 2 * min(pv["p_pass"], pv["p_fail"]))
    qs = bh_adjust([it["pv"]["p_two"] for it in fam])
    holm = holm_reject([it["pv"]["p_two"] for it in fam], q)
    changed = []
    for it, qq, hr in zip(fam, qs, holm):
        pv = it["pv"]
        side = "pass" if pv["p_pass"] <= pv["p_fail"] else "fail"
        it["detail"].update({"p_pass": pv["p_pass"], "p_fail": pv["p_fail"], "p_two": pv["p_two"], "q_bh": qq,
                             "holm_reject": hr, "family": len(fam), "test": pv["test"], "test_n": pv["n"]})
        if enabled and it["outcome"] in ("pass", "fail") and (qq > q or side != it["outcome"]):
            it["detail"]["ungated_outcome"] = it["outcome"]
            it["detail"]["reason"] = (f"{it['outcome']}es its rule, but q = {qq:.3g} after Benjamini-Hochberg over "
                                      f"{len(fam)} checks (two-sided p = {pv['p_two']:.3g}, {pv['test']}, "
                                      f"n = {pv['n']}): inconclusive").replace("failes", "fails")
            it["outcome"] = "untested"
            changed.append(it)
    return changed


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


def verdict_of(chk, outcome):
    return {"pass": chk["on_pass"], "fail": chk["on_fail"], "mixed": "mixed"}.get(outcome, "untested")


def first_pass_records(spec, records):
    """First-pass records under the current spec hash and versions (for the first -> full comparison)."""
    v = kb.versions()
    return [r for r in records if r["experiment"] == spec["id"] and r.get("spec_sha") == spec["_sha"]
            and r.get("pass") == "first" and r.get("status") in ("ok", "error")
            and all(r.get(k) == v[k] for k in ("sdm", "client", "torch", "python"))]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry", action="store_true")
    ap.add_argument("--no-gate", action="store_true", help="the rules alone, without multiplicity control")
    a = ap.parse_args()
    specs, claims, records = kb.load_specs(), kb.load_claims(), kb.load_records()
    per_claim = defaultdict(list)
    flips = []
    items = []
    for spec in specs.values():
        pass_used, recs = current_records(spec, records)
        first = first_pass_records(spec, records) if pass_used == "full" else []
        for chk in spec.get("checks", []):
            if pass_used == "skipped":
                outcome, detail = "untested", {"reason": recs[0].get("reason", "skipped")}
            elif not recs:
                outcome, detail = "untested", {"reason": "not run"}
            else:
                outcome, detail = evaluate(chk["rule"], recs)
            verdict = verdict_of(chk, outcome)
            if first:                         # what 3 seeds and the small model would have concluded (rules alone)
                f_out, _ = evaluate(chk["rule"], first)
                detail = {**detail, "first_pass_outcome": f_out, "first_pass_verdict": verdict_of(chk, f_out)}
                if verdict_of(chk, f_out) != verdict:
                    flips.append(f"{chk['claim']} ({spec['id']}): first pass {verdict_of(chk, f_out)}, "
                                 f"full pass {verdict}")
            pv = None
            inconclusive = outcome == "untested" and "inconclusive" in str(detail.get("reason", ""))
            if spec.get("phase") == 1 and chk["rule"]["type"] in FAMILY_RULES and (
                    outcome in ("pass", "fail", "mixed") or inconclusive):
                pv = p_values(chk["rule"], recs)
            items.append({"spec": spec["id"], "chk": chk, "outcome": outcome, "detail": detail, "pv": pv,
                          "pass": pass_used})
    gated = gate(items, enabled=not a.no_gate)
    for it in items:
        chk = it["chk"]
        per_claim[chk["claim"]].append((it["spec"], verdict_of(chk, it["outcome"]), it["outcome"],
                                        {**it["detail"], "pass": it["pass"], "rule": chk["rule"]}))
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
    if flips:
        print("first pass -> full pass changed the verdict:\n  " + "\n  ".join(flips))
    fam = [it for it in items if it["pv"] is not None]
    print(f"multiplicity: {len(fam)} checks in the Benjamini-Hochberg family (q = {Q_LEVEL}); "
          f"{sum(1 for it in fam if it['detail'].get('holm_reject'))} also pass Holm"
          + ("" if not a.no_gate else "; gate OFF (--no-gate)"))
    for it in gated:
        d = it["detail"]
        print(f"  gated: {it['chk']['claim']} ({it['spec']}) {d['ungated_outcome']} -> untested: "
              f"p = {d['p_two']:.3g}, q = {d['q_bh']:.3g}, {d['test']}, n = {d['test_n']}")


if __name__ == "__main__":
    main()
