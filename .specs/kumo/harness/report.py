"""Compile .specs/kumo/RESULTS.md and build-spec.md from kb/ (records, verdicts, claims, specs, sources).

python report.py
"""
from __future__ import annotations

import json
import re
import statistics as st
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import kb  # noqa: E402
from promote import current_records  # noqa: E402

SKIP_METRICS = {"line", "env_line", "expected_env_line", "differences", "check_output", "errors", "rows",
                "feature_order", "importance", "loaded", "pit_hist_10", "guard_message", "models",
                "cells_where_a_better", "unseeded_counts", "seeded_order", "rss_rel_dev_vs_brief",
                "speedup_vs_chat", "large_over_small", "stderr_tail", "attribution_shape", "names_source"}


def fmt(v):
    if isinstance(v, bool):
        return "yes" if v else "no"
    if isinstance(v, float):
        return f"{v:.4g}"
    return str(v)


def arm_summary(recs):
    """{arm: {metric: mean over cells}} plus error counts."""
    vals, errs, n = defaultdict(lambda: defaultdict(list)), defaultdict(int), defaultdict(int)
    for r in recs:
        a = (r.get("arm") or {}).get("name")
        n[a] += 1
        if r.get("error"):
            errs[a] += 1
            continue
        for k, v in (r.get("metrics") or {}).items():
            if k in SKIP_METRICS or isinstance(v, (list, dict, str)) or v is None:
                continue
            vals[a][k].append(float(v))
    out = {}
    for a in n:
        out[a] = {k: (st.mean(v), st.stdev(v) if len(v) > 1 else None, len(v)) for k, v in vals[a].items()}
        out[a]["_errors"] = errs[a]
        out[a]["_n"] = n[a]
    return out


def skill_sha():
    """The recipe recorded with each blind run: from the repository root,
    find skills/kumo -type f -not -name '*.pyc' | sort | xargs shasum -a 256 | shasum -a 256 (first 16 hex)."""
    import subprocess
    out = subprocess.run("find skills/kumo -type f -not -name '*.pyc' | sort | xargs shasum -a 256 | shasum -a 256",
                         shell=True, cwd=kb.REPO, capture_output=True, text=True)
    return out.stdout[:16]


def latest_verdicts():
    p = kb.RESULTS / "verdicts.jsonl"
    if not p.exists():
        return {}
    out = {}
    for line in p.read_text().splitlines():
        v = json.loads(line)
        out[v["claim"]] = v
    return out


def results_md():
    env = kb.environment()
    specs, claims, records = kb.load_specs(), kb.load_claims(), kb.load_records()
    verdicts = latest_verdicts()
    L = ["# Kumo skill: results", "",
         "Compiled by `harness/report.py` from `kb/results/*.jsonl`; do not edit by hand.", "",
         "## Environment", "",
         f"Python {env['python']} on {env['os']}, {env['cores']} cores, {env['ram_gb']} GB RAM, "
         f"CUDA {fmt(env['cuda_available'])}, MPS {fmt(env['mps_available'])}. NIM URL: {env['nim_url'] or 'none'}. "
         f"Real weights load: {fmt((env.get('weights') or {}).get('loaded'))}.", "",
         "Packages: " + ", ".join(f"{k} {v}" for k, v in env["packages"].items() if v) + ".", ""]
    counts = defaultdict(int)
    for c in claims.values():
        counts[c.get("status")] += 1
    L += ["## Claims", "", "Status counts: " + ", ".join(f"{k} {v}" for k, v in sorted(counts.items())) + ".", "",
          "| Claim | Status | Level | Evidence | Scope or reason |", "| --- | --- | --- | --- | --- |"]
    for cid, c in sorted(claims.items()):
        v = verdicts.get(cid, {})
        ev = ", ".join(f"{e['experiment']} {e['outcome']}" for e in v.get("evidence", []))
        scope = (c.get("scope") or "").replace("|", "/")[:160]
        L.append(f"| `{cid}` | {c.get('status')} | {c.get('level')} | {ev} | {scope} |")
    flips = [(cid, e["experiment"], e["detail"].get("first_pass_verdict"), e["verdict"])
             for cid, v in sorted(verdicts.items()) for e in v.get("evidence", [])
             if e.get("detail", {}).get("first_pass_verdict") not in (None, e["verdict"])]
    L += ["", "## First pass against full pass", "",
          "The first pass runs 3 seeds with the small model; the full pass every seed at the specified size. "
          "Checks whose verdict changed between them:", ""]
    if flips:
        L += ["| Claim | Experiment | First pass | Full pass |", "| --- | --- | --- | --- |"]
        L += [f"| `{c}` | {e} | {f} | {t} |" for c, e, f, t in flips]
    else:
        L.append("None.")
    L += ["", "## Experiments", ""]
    skipped = []
    for sid, spec in sorted(specs.items()):
        pass_used, recs = current_records(spec, records)
        if pass_used == "skipped":
            skipped.append((sid, spec["question"], recs[0].get("reason")))
            continue
        if not recs:
            L += [f"### {sid}: {spec['question']}", "", "Not run.", ""]
            continue
        cells = sorted({json.dumps(r["cell"], sort_keys=True) for r in recs})
        L += [f"### {sid}: {spec['question']}", "",
              f"Pass `{pass_used}`, {len(cells)} cell(s), spec `{spec['_sha'][:12]}`. Mean over cells (sd):", ""]
        summ = arm_summary(recs)
        for arm, ms in summ.items():
            parts = [f"{k} {fmt(v[0])}" + (f" ({fmt(v[1])})" if v[1] is not None else "")
                     for k, v in ms.items() if not k.startswith("_")]
            err = f"; **{ms['_errors']} error(s)**" if ms["_errors"] else ""
            L.append(f"- `{arm}`: " + ("; ".join(parts[:9]) or "no numeric metrics") + err)
        errs = [r for r in recs if r.get("error")]
        for r in errs[:3]:
            L.append(f"  - error in `{r['arm']['name']}` {r['cell']}: {r['error'][:200]}")
        L.append("")
    L += ["## Not run: missing capability", "", "| Experiment | Question | Missing |", "| --- | --- | --- |"]
    L += [f"| {s} | {q} | {why} |" for s, q, why in skipped]
    blind = kb.RESULTS / "blind.jsonl"
    L += ["", "## Blind-agent test (Phase 3)", ""]
    if blind.exists():
        L += ["| Prompt | Seed | Skill | Score | Failed items | Accuracy against truth |", "| --- | --- | --- | --- | --- | --- |"]
        notes = []
        for line in blind.read_text().splitlines():
            b = json.loads(line)
            acc = ", ".join(f"{k} {fmt(v)}" for k, v in (b.get("accuracy") or {}).items())
            L.append(f"| {b['prompt']} | {b.get('seed')} | `{b.get('skill_sha', '')}` | {b['score']}/{b['out_of']} | "
                     f"{', '.join(b.get('failed', [])) or 'none'} | {acc} |")
            notes += [f"- {b['prompt']}: {n}" for n in b.get("agent_findings", []) + b.get("protocol_notes", [])]
        if notes:
            L += ["", "Findings and protocol notes (evidence per checklist item in `kb/results/blind.jsonl`):", ""] + notes
        tested = {json.loads(line).get("skill_sha") for line in blind.read_text().splitlines()}
        now = skill_sha()
        if tested != {now}:
            L += ["", f"The skill now is `{now}`; the blind test ran on {', '.join(f'`{t}`' for t in sorted(tested))}. "
                  "Rerun Phase 3 on the current build before quoting the score for it."]
    else:
        L.append("Not run yet.")
    (kb.SPECS / "RESULTS.md").write_text("\n".join(L) + "\n")
    return len(L)


def build_spec_md():
    claims = kb.load_claims()
    L = ["# Build spec: the claims each skill file relies on", "",
         "Compiled by `harness/report.py` from the citations in `src/`; do not edit by hand.", ""]
    for src in [kb.SPECS / "src" / "SKILL.src.md"] + sorted((kb.SPECS / "src" / "reference").glob("*.md")):
        cited = defaultdict(int)
        docs = 0
        for line in src.read_text().splitlines():
            m = re.search(r"\[claim: ([^\]]+)\]\s*$", line)
            if m:
                for part in m.group(1).split(","):
                    cited[part.strip()] += 1
            docs += bool(re.search(r"\[doc: [^\]]+\]\s*$", line))
        L += [f"## {src.relative_to(kb.SPECS)}", "", f"Upstream-only lines: {docs}.", "",
              "| Citation | Lines | Current status |", "| --- | --- | --- |"]
        for c, n in sorted(cited.items()):
            cid = c.split("=")[0]
            L.append(f"| `{c}` | {n} | {claims.get(cid, {}).get('status', 'UNKNOWN')} |")
        L.append("")
    (kb.SPECS / "build-spec.md").write_text("\n".join(L) + "\n")


if __name__ == "__main__":
    n = results_md()
    build_spec_md()
    print(f"wrote RESULTS.md ({n} lines) and build-spec.md")
