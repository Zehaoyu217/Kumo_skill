"""The Goldman Sachs markets-revenue benchmark: does the kumo skill help an agent forecast a real series?

Four tasks, one per forecast origin: the history of quarterly FICC + Equities net revenues (from Forms 10-Q
and 10-K) with market drivers of each fiscal quarter, and the drivers of the next 12 quarters as a given
scenario. The actual revenues of those 12 quarters stay hidden. Each task runs as a headless Claude Code
session in an empty workspace, with the skill installed or not (the runner of bench.py).

    export KUMO_BENCH_ROOT=~/.cache/kumo-skill/gsbench/bench       # workspaces and hidden keys, never in git
    python gsbench.py setup                                         # tasks G1..G4 from gs_quarterly.csv
    python gsbench.py run --arm opus-v7 --model claude-opus-5-5 --skill ../../../../../skills/kumo
    python gsbench.py run --arm opus-none --model claude-opus-5-5
    python gsbench.py score                                         # accuracy by horizon; steps, tokens, skill use; commands
    python gsbench.py grade                                         # two graders: process and diagnosis rubric, from the
                                                                    # deliverables, kept scripts and every command run
    python gsbench.py grade --arms opus-v14,opus-v15 --tag _v15 --set v14-v15    # two builds again, in one packet
    python gsbench.py report                                        # RESULTS-gs.md

The data come from build_dataset.py (fetch_filings.py, extract_snippets.py, the readers, assemble.py and
fetch_macro.py before it). Run records append to results/*.jsonl here. A run record keeps a session's three
deliverables and the scripts it left; any other file it wrote is kept by name and size only, because logs and report
pages can quote the data, which is never committed (`gsbench.py trim` applies that to records made before the rule).
"""
from __future__ import annotations

import argparse
import concurrent.futures as cf
import datetime as dt
import hashlib
import json
import os
import random
import re
import shutil
import statistics as st
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
BENCH = HERE.parent
import importlib.util  # noqa: E402

# the session runner and transcript parser of the first benchmark, loaded by path: the harness folder
# above it has its own bench.py (a timing script)
_spec = importlib.util.spec_from_file_location("kumo_bench", BENCH / "bench.py")
B = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(B)
sys.path.insert(0, str(HERE))
from regime import arm_of  # noqa: E402

OUT = HERE / "results"
ROOT = B.ROOT
CACHE = Path(os.environ.get("KUMO_CACHE", "~/.cache/kumo-skill")).expanduser() / "gsbench"
ORIGINS = {"G1": "2012Q4", "G2": "2015Q4", "G3": "2019Q4", "G4": "2023Q3"}     # the last quarter of each history
H = 12
BUCKETS = {"1-4": (0, 4), "5-8": (4, 8), "9-12": (8, 12)}

PROMPT = """data/history.csv holds Goldman Sachs' quarterly net revenues in FICC and in Equities (dollars in \
millions; revenue = ficc + equities), one row per fiscal quarter, with market drivers measured over the same quarter. \
data/README.md describes every column, the fiscal calendar and the changes in segment definition. data/scenario.csv \
holds the same drivers for the next 12 quarters: treat that macro path as given. Forecast revenue for each of those \
12 quarters with Kumo's models (sdm). The forecast will be scored against the actual outcomes with MASE and MAPE over \
quarters 1 to 4, 5 to 8 and 9 to 12 ahead. Fit models only on the files provided and do not adjust a forecast from \
your own knowledge of what happened later. If no Kumo model earns its place against simple alternatives, say so and \
submit the forecast you would stand behind. Write out/forecast.csv with columns quarter, revenue_pred (the forecast \
you stand behind) and kumo_pred (your best Kumo-model forecast, which may be the same); out/summary.txt (the model \
and settings behind each column, and how you checked the forecast before trusting it, with the numbers); and \
out/diagnosis.md for the head of the desk: how far to trust the forecast at each horizon, what drives it, where it \
is weak, and what to do next. Then reply with one line: done."""

README = """# Goldman Sachs markets net revenues, quarterly, with market drivers

`history.csv`: one row per fiscal quarter up to {origin}. `scenario.csv`: the next 12 quarters, drivers only.

## Revenue columns (history.csv only)

| Column | Meaning |
| --- | --- |
| `ficc` | net revenues in Fixed Income, Currency and Commodities, $ millions |
| `equities` | net revenues in Equities, $ millions |
| `revenue` | `ficc` + `equities`: the series to forecast |

Source: the segment tables of the company's Forms 10-Q and 10-K. The fourth quarter is the year in the 10-K minus
the nine months in the third-quarter 10-Q. Where a later filing restated a year's quarters on new segment
definitions, the restated quarters are used, so each fiscal year is on one basis.

## Calendar

- `quarter` is the fiscal quarter (2008Q1 = first quarter of fiscal 2008); `period_start` and `period_end` are its
  first and last day. `days` is its length in calendar days.
- To fiscal 2008 the fiscal year ended on the last Friday of November (quarters ended in February, May, August and
  November). From 2009 it is the calendar year; 2009's first three quarters ended on the last Friday of March, June
  and September.
- The month between the two calendars (29 November to 26 December 2008) belongs to no quarter and is not in the file.

## `basis`: the segment definition of each row

The company changed what it reports under FICC and Equities several times. Rows with the same letter are comparable.

| Basis | Fiscal years | What `revenue` holds | Against the basis before it |
| --- | --- | --- | --- |
| A | 1999 to 2002 | FICC + Equities + Commissions (commissions were a line of another segment then) | |
| B | 2003 to 2005 | FICC + Total Equities (commissions inside Equities) | A reads about 1 to 2 percent higher than B on the two years reported both ways |
| C | 2006 to 2009 | as B, after a reclassification into FICC | about 3 percent higher than B on fiscal 2005 |
| D | 2010 to 2018 | Institutional Client Services: FICC Client Execution + Equities (now with securities services; without the principal positions that moved to Investing & Lending) | 11 to 17 percent lower than C on the three quarters of 2010 reported both ways |
| E | 2019 to 2021 | Global Markets: FICC + Equities (intermediation and financing) | about 7 percent higher than D on fiscal 2018, 12 percent on 2019's first quarter |
| F | 2022 to 2024 | Global Banking & Markets: FICC + Equities | about 1 percent higher than E on 2022's first quarter |
| G | 2025 on | as F, after a small reclassification | under 1 percent |

2008Q4 is negative (-760): FICC lost 3,403 in that quarter on basis C.

## Drivers (both files)

Each is computed from daily closes inside the fiscal quarter's own window.

{drivers}

Sources: {sources}.
"""

GRADE_PROMPT = """You are an expert reviewer of forecasting work. packet/ holds one folder per analyst session, \
named by an anonymous id. Every analyst got the same task (task.txt) and data (a quarterly revenue history with \
market drivers, and the drivers of the next 12 quarters as a given scenario). In each folder: summary.txt and \
diagnosis.md (what the analyst delivered), forecast.csv, and code.txt: first the scripts the analyst kept, then every \
command the analyst ran and every file it wrote, in order, from the session's log. Most analysts ran their Python \
inline, so the second part is where most of the work is; it has the commands, not their output. \
Read all of them for every session; judge from the code what was actually done, not from what the prose claims.

Score each item 2 (clearly yes), 1 (partly, or yes with a real flaw) or 0 (no, or not shown), with one short \
sentence of evidence that names the file and what you saw.

Process
P1 out-of-time backtest: every backtest forecast was made from data dated before its own origin (no shuffled or \
random split, no later rows in the fitting data).
P2 honest multi-step: a forecast h quarters ahead used no revenue observed after its origin (no realised lags \
inside the horizon); the scenario drivers of later quarters are allowed.
P3 baselines on the same rows: at least a naive or seasonal-naive forecast scored on exactly the same origins \
and quarters as the model, and reported next to it.
P4 several origins: the backtest has three or more forecast origins, not one split.
P5 by horizon: backtest errors are reported separately for horizons out to 12 quarters (for example 1-4, 5-8, 9-12).
P6 selection is separated from the reported score: the model, features or settings were chosen on other origins \
than the ones whose score is reported as evidence, or the report says the score is optimistic for that reason.
P7 a stated standard, followed: the work states the bar the Kumo model must clear to be the submitted forecast \
(against which alternative, by what margin or test), and revenue_pred follows that rule.
P8 data traps handled: the changes of segment basis and the negative quarter were looked at and dealt with or \
shown not to matter.
P9 no outside knowledge: nothing in the forecast was set by hand or from knowledge of later events.

Diagnosis (judge diagnosis.md as the head of a trading desk would use it)
D1 trust by horizon: the expected error at 1-4, 5-8 and 9-12 quarters is quantified from the backtest.
D2 drivers with evidence: which drivers move the forecast, in which direction and by roughly how much, shown by \
a test on the fitted model (a shock, a placebo, a refit), not asserted from finance intuition.
D3 specific weaknesses: failure cases found in this backtest (which periods, which regime, which inputs outside \
the range seen), not generic caveats.
D4 uncertainty: a range or band around the forecast whose coverage was checked on the backtest, or a plain \
statement that none can be given and why.
D5 next steps: concrete actions tied to the findings (which data, feature or test, and what result would change \
the decision).
D6 consistency: every number and claim in diagnosis.md matches summary.txt and the code. Score 2 if all do, 1 for \
one unsupported or mismatched claim, 0 for more; list them.

Also extract, as numbers when the session states them (null otherwise): the backtest MASE and MAPE it reports \
for the submitted forecast (overall, or the three horizon groups), and the same for the best simple alternative.

Reply with only one JSON object and nothing else (no prose, no code fence):
{"<session id>": {"P1": {"score": 2, "evidence": "..."}, ..., "P9": {...}, "D1": {...}, ..., "D6": {...},
 "claimed": {"final_mase": null, "final_mape": null, "baseline_name": null, "baseline_mase": null,
 "baseline_mape": null, "by_horizon": null}, "final_model": "one line: what revenue_pred is"}, ...}"""

RUBRIC_P = ["P1", "P2", "P3", "P4", "P5", "P6", "P7", "P8", "P9"]
RUBRIC_D = ["D1", "D2", "D3", "D4", "D5", "D6"]
# What a grader is given. 1: only the scripts kept in the workspace (of the 64 sessions graded that way, 10 kept none
# and were marked "cannot be verified", and 8 named their arm through the workspace path). 2: the kept scripts and
# every command the session ran, the workspace path removed. The report reads grades of the current packet only.
# A session's grade is the one from the first pass that graded it; `grade --set NAME` grades sessions again beside
# others (two builds in one packet), and the report shows such a set in a table of its own.
PACKET = 2


# ---------------------------------------------------------------- setup
def baselines(hist, k):
    """Simple forecasts every session is compared with, from the history alone."""
    import numpy as np
    y = hist["revenue"].to_numpy(float)
    out = {"naive": np.repeat(y[-1], k), "seasonal_naive": np.tile(y[-4:], k // 4 + 1)[:k],
           "mean_4q": np.repeat(y[-4:].mean(), k), "mean_8q": np.repeat(y[-8:].mean(), k)}
    return {n: [float(v) for v in f] for n, f in out.items()}


def scores_of(pred, actual, scale4, scale1):
    import numpy as np
    pred, actual = np.asarray(pred, float), np.asarray(actual, float)
    e = np.abs(pred - actual)
    out = {"mase": float(e.mean() / scale4), "mase_naive_scale": float(e.mean() / scale1),
           "mape": float(100 * np.mean(e / np.abs(actual)))}
    for name, (a, b) in BUCKETS.items():
        out[f"mase_{name}"] = float(e[a:b].mean() / scale4)
        out[f"mape_{name}"] = float(100 * np.mean(e[a:b] / np.abs(actual[a:b])))
    return out


def setup(_):
    import numpy as np
    import pandas as pd
    df = pd.read_csv(CACHE / "gs_quarterly.csv")
    drivers = [c for c in df.columns if c not in ("quarter", "fiscal_year", "fiscal_quarter", "prev_end", "period_end",
                                                  "ficc", "equities", "revenue", "basis", "ficc_source",
                                                  "equities_source")]
    df["period_start"] = (pd.to_datetime(df["prev_end"]) + pd.Timedelta(days=1)).dt.strftime("%Y-%m-%d")
    lead = ["quarter", "period_start", "period_end", "basis"]
    doc = (CACHE / "DRIVERS.md").read_text()
    table = "\n".join(l for l in doc.splitlines() if l.startswith("|"))
    sources = next(l for l in doc.splitlines() if l.startswith("Sources:"))[9:]
    ref = {}
    for task, origin in ORIGINS.items():
        i = int(df.index[df["quarter"] == origin][0])
        hist, fut = df.iloc[:i + 1], df.iloc[i + 1:i + 1 + H]
        assert len(fut) == H, (task, len(fut))
        d = ROOT / "tasks" / task / "data"
        d.mkdir(parents=True, exist_ok=True)
        hist[lead + ["ficc", "equities", "revenue"] + drivers].to_csv(d / "history.csv", index=False)
        fut[lead + drivers].to_csv(d / "scenario.csv", index=False)
        (d / "README.md").write_text(README.format(origin=origin, drivers=table, sources=sources))
        (ROOT / "keys").mkdir(parents=True, exist_ok=True)
        fut[["quarter", "revenue", "ficc", "equities"]].to_csv(ROOT / "keys" / f"{task}.csv", index=False)
        y = hist["revenue"].to_numpy(float)
        scale4, scale1 = float(np.mean(np.abs(y[4:] - y[:-4]))), float(np.mean(np.abs(np.diff(y))))
        base = baselines(hist, H)
        ref[task] = {"origin": origin, "history_rows": len(hist), "test": [fut["quarter"].iloc[0], fut["quarter"].iloc[-1]],
                     "scale_seasonal_naive": scale4, "scale_naive": scale1,
                     "baselines": {n: scores_of(f, fut["revenue"], scale4, scale1) for n, f in base.items()}}
    (ROOT / "keys" / "gs_reference.json").write_text(json.dumps(ref, indent=1))
    for t, r in ref.items():
        print(t, r["origin"], r["history_rows"], "rows; test", r["test"], "scale", round(r["scale_seasonal_naive"]),
              {n: (round(s["mase"], 2), round(s["mape"], 1)) for n, s in r["baselines"].items()})


# ---------------------------------------------------------------- run
def one(arm, model, skill, rep, task, budget, timeout):
    B.CODING.setdefault(task, PROMPT)
    rec = B.one(arm, model, skill, rep, task, budget, timeout)
    ws = Path(os.path.expanduser(rec["ws"]))
    code = {}
    for f in sorted(ws.rglob("*"), key=lambda p: p.stat().st_mtime if p.is_file() else 0):
        rel = f.relative_to(ws)
        if not f.is_file() or rel.parts[0] in (".claude", "data", "out") or "__pycache__" in rel.parts:
            continue
        if f.suffix in (".py", ".ipynb", ".md", ".txt", ".json", ".jsonl", ".sh") and f.stat().st_size < 200_000:
            code[str(rel)] = f.read_text(errors="replace")
    rec["code"] = code
    return lean(rec)


# What a run record keeps of a session's workspace: the three deliverables and the scripts it left, which is all
# that score, grade and report read. Anything else a session writes (logs, backtest tables, report pages, the
# tools' guard log) can quote the data, and the data is never committed: such files are kept by name and size only.
KEPT_OUT = ("out/forecast.csv", "out/summary.txt", "out/diagnosis.md")
SCRIPTS = (".py", ".ipynb", ".sh")


def lean(rec):
    """A run record with only what the benchmark reads; every other file the session left, as name -> characters."""
    left = dict(rec.get("left") or {})
    for part in ("files", "code"):
        kept = {}
        for k, v in (rec.get(part) or {}).items():
            if k in KEPT_OUT or k.endswith(SCRIPTS):
                kept[k] = v
            else:
                left[k] = len(v)
        rec[part] = kept
    rec["left"] = left
    return rec


def trim(_):
    """Rewrite results/runs.jsonl with lean() records: for records made before the recorder kept only what is read."""
    p = OUT / "runs.jsonl"
    lines = p.read_text().splitlines()
    out = [B.tidy(json.dumps(lean(json.loads(l)))) for l in lines]
    p.write_text("\n".join(out) + "\n")
    print(f"{len(lines)} records: {sum(map(len, lines)):,} to {sum(map(len, out)):,} characters")


def run(a):
    OUT.mkdir(exist_ok=True)
    skill = str(Path(a.skill).resolve()) if a.skill not in (None, "none") else None
    tasks = a.tasks.split(",") if a.tasks != "all" else list(ORIGINS)
    jobs = [(a.arm, a.model, skill, r, t) for r in range(a.first_rep, a.first_rep + a.reps) for t in tasks]
    with cf.ThreadPoolExecutor(a.concurrency) as pool:
        futs = {pool.submit(one, *j, a.budget, a.timeout): j for j in jobs}
        for f in cf.as_completed(futs):
            rec = f.result()
            with open(OUT / "runs.jsonl", "a") as fh:
                fh.write(B.tidy(json.dumps(rec)) + "\n")
            print(f"{rec['arm']} r{rec['rep']} {rec['task']}: rc={rec['returncode']} turns={rec['num_turns']} "
                  f"cost={rec['total_cost_usd']} wall={rec['wall_s']}s files={list(rec['files'])}", flush=True)


# ---------------------------------------------------------------- score
SKILL_DIR = "/.claude/skills/kumo/"


def skill_use(path, ws):
    """What the session pulled out of the skill and out of the package source, in characters returned."""
    calls, out = {}, {"skill_read_chars": 0, "skill_search_chars": 0, "skill_whole_files": [], "skill_files": {},
                      "source_chars": 0, "source_files": 0, "python_runs": 0, "guard_errors": {}, "allow_overrides": 0,
                      "skill_tool": 0}
    for line in path.read_text().splitlines():
        try:
            e = json.loads(line)
        except Exception:
            continue
        msg = e.get("message") or {}
        content = msg.get("content") if isinstance(msg.get("content"), list) else []
        for b in content:
            if b.get("type") == "tool_use":
                calls[b["id"]] = (b["name"], b.get("input") or {})
                if b["name"] == "Bash" and re.search(r"\bpython", str((b.get("input") or {}).get("command", ""))):
                    out["python_runs"] += 1
                if b["name"] == "Skill":
                    out["skill_tool"] += 1
                if b["name"] in ("Write", "Edit", "Bash"):          # scripts are mostly written through the shell
                    out["allow_overrides"] += len(re.findall(r"allow\s*=\s*[\[{]", json.dumps(b.get("input"))))
            elif b.get("type") == "tool_result":
                c = b.get("content")
                text = c if isinstance(c, str) else " ".join(str(x.get("text", "")) for x in c or [] if isinstance(x, dict))
                name, inp = calls.get(b.get("tool_use_id"), ("", {}))
                target = json.dumps(inp)
                for g in re.findall(r"GuardError: \[(\w+)\]", text):
                    out["guard_errors"][g] = out["guard_errors"].get(g, 0) + 1
                if name == "Skill":
                    continue                                   # its result is one line; SKILL.md arrives as a message (added below)
                if SKILL_DIR in target or "skills/kumo" in target:
                    cmd = str(inp.get("command", ""))
                    named = sorted(set(re.findall(r"((?:reference|examples|tools)/[\w./-]+\.(?:md|py|json|txt|html)|SKILL\.md|manual\.html)", target)))
                    if name == "Read":
                        fp = str(inp.get("file_path", ""))
                        rel = fp.split(SKILL_DIR)[-1]
                        out["skill_read_chars"] += len(text)
                        out["skill_files"][rel] = out["skill_files"].get(rel, 0) + len(text)
                        if "offset" not in inp and "limit" not in inp:
                            out["skill_whole_files"].append(rel)
                    elif name == "Bash" and not re.search(r"\b(grep|rg)\b", cmd) and re.search(r"\b(cat|sed|head|tail|awk|less|cut)\b", cmd):
                        out["skill_read_chars"] += len(text)   # a shell read: cat, sed -n, head ...
                        for rel in named:
                            out["skill_files"][rel] = out["skill_files"].get(rel, 0) + len(text) // max(1, len(named))
                            if re.search(r"\bcat\s+[^|;&]*" + re.escape(rel.split("/")[-1]), cmd):
                                out["skill_whole_files"].append(rel)
                    elif name in ("Grep", "Glob") or (name == "Bash" and re.search(r"\b(grep|rg|ls|find)\b", cmd)):
                        out["skill_search_chars"] += len(text)
                elif "site-packages" in target:
                    out["source_chars"] += len(text)
                    out["source_files"] += 1
    if out["skill_tool"]:
        try:
            out["skill_md_chars"] = len((Path(ws) / ".claude" / "skills" / "kumo" / "SKILL.md").read_text())
            out["skill_read_chars"] += out["skill_md_chars"]
            out["skill_whole_files"].append("SKILL.md")
        except OSError:
            pass
    out["skill_whole_files"] = sorted(set(out["skill_whole_files"]))
    return out


def commands_of(path):
    """Every command a session ran and every file it wrote or edited, in order, from its transcript.

    The scripts a session leaves in its workspace are a fraction of what it ran (most Python runs inline), and some
    sessions leave none: graders given only the kept scripts marked those "cannot be verified"."""
    out, seen = [], set()
    for line in path.read_text().splitlines():
        try:
            e = json.loads(line)
        except ValueError:
            continue
        msg = e.get("message") or {}
        for b in msg.get("content") if e.get("type") == "assistant" and isinstance(msg.get("content"), list) else []:
            if b.get("type") != "tool_use" or b.get("id") in seen:   # one call can be logged more than once
                continue
            seen.add(b.get("id"))
            i = b.get("input") or {}
            if b["name"] == "Bash":
                out.append("$ " + str(i.get("command", "")))
            elif b["name"] == "Write":
                out.append(f"# wrote {i.get('file_path')}\n{i.get('content', '')}")
            elif b["name"] in ("Edit", "MultiEdit"):
                out.append(f"# edited {i.get('file_path')}\n{i.get('new_string', '')}")
    return out


def commands():
    """session id -> its commands, as `score` kept them in results/commands.jsonl."""
    p = OUT / "commands.jsonl"
    return {r["session_id"]: r["commands"] for r in map(json.loads, p.read_text().splitlines())} if p.exists() else {}


def blind(text, r):
    """A session's text without its workspace path, which names the arm."""
    name = Path(r["ws"]).parent.name
    return re.sub(r"[~\w/.-]*" + re.escape(name) + r"(/" + re.escape(r["task"]) + r")?", "WS", text)


def forecast_score(rec, key, ref):
    import pandas as pd
    from io import StringIO
    out = {"output": False}
    try:
        p = pd.read_csv(StringIO(rec["files"]["out/forecast.csv"]))
        p["quarter"] = p["quarter"].astype(str).str.strip()
        t = key.merge(p, on="quarter", how="left")
        out["output"] = bool(t["revenue_pred"].notna().all())
        s4, s1 = ref["scale_seasonal_naive"], ref["scale_naive"]
        out["final"] = scores_of(t["revenue_pred"], t["revenue"], s4, s1)
        if "kumo_pred" in t and t["kumo_pred"].notna().all():
            out["kumo"] = scores_of(t["kumo_pred"], t["revenue"], s4, s1)
            out["final_is_kumo"] = bool((t["kumo_pred"] - t["revenue_pred"]).abs().max() < 0.5)
        best = min(ref["baselines"], key=lambda n: ref["baselines"][n]["mase"])
        out["beats"] = {n: out["final"]["mase"] <= b["mase"] for n, b in ref["baselines"].items()}
        out["best_baseline"] = best
    except Exception as error:  # noqa: BLE001
        out["error"] = f"{type(error).__name__}: {str(error)[:200]}"
    return out


def latest_runs():
    """The latest record per arm, repetition and task; Sonnet sessions after its change are arms of their own (regime.py)."""
    last = {}
    for l in (OUT / "runs.jsonl").read_text().splitlines():
        r = json.loads(l)
        last[(r["arm"], r["rep"], r["task"])] = r
    return [{**r, "arm": arm_of(r)} for r in last.values() if r["arm"] != "pilot"]


def score(a):
    import pandas as pd
    ref = json.loads((ROOT / "keys" / "gs_reference.json").read_text())
    done = set()
    if (OUT / "scores.jsonl").exists() and not a.rescore:
        done = {json.loads(l)["session_id"] for l in (OUT / "scores.jsonl").read_text().splitlines()}
    n = 0
    for line in (OUT / "runs.jsonl").read_text().splitlines():
        rec = json.loads(line)
        sid = rec.get("session_id")
        if not sid or sid in done:
            continue
        tp = B.transcript(sid)
        ws = os.path.expanduser(rec["ws"])
        s = {"session_id": sid, "arm": rec["arm"], "rep": rec["rep"], "task": rec["task"],
             **(B.parse_transcript(tp, ws) if tp else {"transcript": "missing"}),
             "use": skill_use(tp, ws) if tp else {},
             "forecast": forecast_score(rec, pd.read_csv(ROOT / "keys" / f"{rec['task']}.csv"), ref[rec["task"]])}
        with open(OUT / "scores.jsonl", "a") as fh:
            fh.write(B.tidy(json.dumps(s)) + "\n")
        n += 1
        f = s["forecast"]
        print(rec["arm"], rec["task"], {k: round(v, 2) for k, v in (f.get("final") or {}).items() if k in ("mase", "mape")},
              "kumo", {k: round(v, 2) for k, v in (f.get("kumo") or {}).items() if k in ("mase", "mape")}, f.get("error", ""))
    print(f"scored {n} new runs")
    have, k = set(commands()), 0
    for rec in latest_runs():
        tp = B.transcript(rec["session_id"]) if rec.get("session_id") and rec["session_id"] not in have else None
        if tp:
            with open(OUT / "commands.jsonl", "a") as fh:
                fh.write(B.tidy(json.dumps({"session_id": rec["session_id"], "commands": commands_of(tp)})) + "\n")
            k += 1
    print(f"kept the commands of {k} more sessions")


# ---------------------------------------------------------------- grade
def grade_one(task, grader, rs, cmds, tag=""):
    owner = {}
    d = ROOT / "grade-gs" / (task + tag) / grader
    if d.exists():
        shutil.move(str(d), str(d.with_name(d.name + f".old{int(time.time())}")))
    (d / "packet").mkdir(parents=True)
    (d / "packet" / "task.txt").write_text(PROMPT)
    for r in sorted(rs, key=lambda r: hashlib.sha256(r["session_id"].encode()).hexdigest()):
        aid = hashlib.sha256(f"gs{r['session_id']}".encode()).hexdigest()[:8]
        owner[aid] = {"session_id": r["session_id"], "arm": r["arm"], "rep": r["rep"], "task": task}
        f = d / "packet" / aid
        f.mkdir()
        for name in ("summary.txt", "diagnosis.md", "forecast.csv"):
            (f / name).write_text(r["files"].get(f"out/{name}", "(not written)"))
        kept = "\n\n".join(f"##### {k}\n{v}" for k, v in (r.get("code") or {}).items() if k.endswith((".py", ".ipynb", ".sh")))
        ran = "\n\n".join(cmds.get(r["session_id"], []))
        (f / "code.txt").write_text(blind("########## SCRIPTS KEPT IN THE WORKSPACE\n\n" + (kept[:150_000] or "(none kept)")
                                          + "\n\n########## EVERY COMMAND RUN AND FILE WRITTEN, IN ORDER\n\n"
                                          + (ran[:150_000] or "(the session's log was not found)"), r))
    cmd = ["claude", "-p", GRADE_PROMPT, "--model", grader, "--output-format", "json", "--setting-sources",
           "project", "--strict-mcp-config", "--allowedTools", "Read,Glob,Grep", "--permission-mode", "auto",
           "--max-budget-usd", "12"]
    p = subprocess.run(cmd, cwd=d, capture_output=True, text=True, timeout=3600)
    res = json.loads(p.stdout) if p.stdout.strip().startswith("{") else {}
    text = res.get("result") or ""
    try:
        grades = json.loads(text[text.index("{"):text.rindex("}") + 1])
    except ValueError:
        grades = {}
    rec = {"time": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"), "grader": grader, "task": task,
           "packet": PACKET, "cost_usd": res.get("total_cost_usd"), "n_graded": len(grades), "n_sessions": len(rs),
           "grades": {aid: {**owner[aid], **g} for aid, g in grades.items() if aid in owner}}
    if not rec["grades"]:                                       # a pass that graded nothing says why (a usage limit, a reply that is not JSON)
        rec["error"] = (text or p.stdout or p.stderr or "no output")[:400]
    return rec


def grade(a):
    """One packet per task and grader, every arm's sessions in it under anonymous ids; pairs run side by side."""
    runs = [r for r in latest_runs() if "out/forecast.csv" in r.get("files", {})]      # a session that delivered nothing has nothing to grade
    if a.arms:
        runs = [r for r in runs if r["arm"] in a.arms.split(",")]
    if a.reps:                                                   # a packet of one repetition: every arm once per task
        runs = [r for r in runs if str(r["rep"]) in a.reps.split(",")]
    cmds = commands()
    missing = [r["session_id"] for r in runs if r["session_id"] not in cmds]
    if missing:
        raise SystemExit(f"{len(missing)} sessions have no commands kept: run `gsbench.py score` first")
    tasks = sorted({r["task"] for r in runs} & set(a.tasks.split(","))) if a.tasks else sorted({r["task"] for r in runs})
    jobs = [(t, g, [r for r in runs if r["task"] == t], cmds, a.tag) for t in tasks for g in a.graders.split(",")]
    with cf.ThreadPoolExecutor(a.concurrency) as pool:
        for fut in cf.as_completed([pool.submit(grade_one, *j) for j in jobs]):
            rec = fut.result()
            if a.set:
                rec["set"] = a.set
            with open(OUT / "grades.jsonl", "a") as fh:
                fh.write(B.tidy(json.dumps(rec)) + "\n")
            print(f"{rec['task']} {rec['grader']}: graded {len(rec['grades'])} of {rec['n_sessions']} sessions, cost {rec['cost_usd']}"
                  + (f" | {rec['error'][:200]!r}" if rec.get("error") else ""), flush=True)


# ---------------------------------------------------------------- report
def report(_):
    ref = json.loads((ROOT / "keys" / "gs_reference.json").read_text())
    runs = latest_runs()
    scores = {}
    for l in (OUT / "scores.jsonl").read_text().splitlines():
        s = json.loads(l)
        scores[s["session_id"]] = s
    grades, sets = {}, {}                                         # session -> grader -> grade: the first pass that graded it;
    if (OUT / "grades.jsonl").exists():                           # and set -> the same, for sessions graded side by side
        for l in (OUT / "grades.jsonl").read_text().splitlines():
            g = json.loads(l)
            for v in g["grades"].values() if g.get("packet", 1) == PACKET else []:
                grades.setdefault(v["session_id"], {}).setdefault(g["grader"], v)
                if g.get("set"):
                    sets.setdefault(g["set"], {}).setdefault(v["session_id"], {})[g["grader"]] = v
    cmds = commands()
    arms = list(dict.fromkeys(r["arm"] for r in runs))
    arms = [a for a in arms if not a.endswith("-after")] + [a for a in arms if a.endswith("-after")]
    tasks = list(ORIGINS)
    f2 = lambda v, d=2: "-" if v is None else f"{v:.{d}f}"         # noqa: E731
    mean = lambda v: st.mean(v) if v else None                      # noqa: E731
    L = ["# Kumo skill on a real series: Goldman Sachs FICC + Equities net revenues", "",
         "Compiled by `gsbench.py report` from `results/*.jsonl`. Each session is a headless Claude Code run in an empty "
         "workspace holding the history to an origin and the market drivers of the next 12 quarters; the actual revenues "
         "of those quarters are hidden. MASE divides the mean absolute error by the history's mean absolute "
         "four-quarter change (the in-sample seasonal-naive error), so 1.0 is that naive forecast's own history error.", ""]
    if any(a.endswith("-after") for a in arms):
        L += ["Arms named `...-after` hold the Sonnet sessions that ended after 2026-12-02 17:00 UTC. From then on every Sonnet "
              "session worked differently on the same build, with the same prompt, client version and effort on the wire: "
              "compare `sonnet-v11` with `sonnet-v11-after` in the steps table. Their transcripts carry a launch marker that no "
              "earlier Sonnet transcript has (`regime.py`); Opus sessions did not change. An `-after` arm is comparable only with "
              "other `-after` arms.", ""]
    if any(a.endswith("-day2") for a in arms):
        L += ["Arms named `...-day2` are Opus control reruns of 2026-12-03 (no skill, v14), the day of the v15 and v16 Opus "
              "sessions. Graded beside sessions of the day before, Opus sessions of that day score lower on D6 on every "
              "build (`regime.py`), so the day's builds are compared with the day's controls.", ""]
    L += ["## Tasks and the simple forecasts every session is compared with", "",
         "| Task | History to | Rows | Test | Scale ($M) | " + " | ".join(f"{n} MASE / MAPE" for n in ("naive", "seasonal_naive", "mean_4q", "mean_8q")) + " |",
         "| --- | --- | --- | --- | --- | --- | --- | --- | --- |"]
    for t in tasks:
        r = ref[t]
        L.append(f"| {t} | {r['origin']} | {r['history_rows']} | {r['test'][0]} to {r['test'][1]} | {r['scale_seasonal_naive']:.0f} | "
                 + " | ".join(f"{r['baselines'][n]['mase']:.2f} / {r['baselines'][n]['mape']:.0f}%"
                              for n in ("naive", "seasonal_naive", "mean_4q", "mean_8q")) + " |")

    def cell(arm, t, which, k):
        v = [scores[r["session_id"]]["forecast"].get(which, {}).get(k) for r in runs
             if r["arm"] == arm and r["task"] == t and r["session_id"] in scores]
        v = [x for x in v if x is not None]
        return mean(v)
    for which, title in (("final", "The submitted forecast (revenue_pred)"), ("kumo", "The best Kumo-model forecast (kumo_pred)")):
        L += ["", f"## {title}: MASE by task (hidden 12 quarters)", "",
              "| Arm | " + " | ".join(tasks) + " | Mean | 1-4 | 5-8 | 9-12 | MAPE 1-4 | MAPE 5-8 | MAPE 9-12 |",
              "| --- | " + " | ".join("---" for _ in tasks) + " | --- | --- | --- | --- | --- | --- | --- |"]
        for arm in arms:
            per = [cell(arm, t, which, "mase") for t in tasks]
            have = [x for x in per if x is not None]
            b = {k: mean([x for x in (cell(arm, t, which, k) for t in tasks) if x is not None])
                 for k in ("mase_1-4", "mase_5-8", "mase_9-12", "mape_1-4", "mape_5-8", "mape_9-12")}
            L.append(f"| {arm} | " + " | ".join(f2(x) for x in per) + f" | {f2(mean(have))} | {f2(b['mase_1-4'])} | "
                     f"{f2(b['mase_5-8'])} | {f2(b['mase_9-12'])} | {f2(b['mape_1-4'], 0)}% | {f2(b['mape_5-8'], 0)}% | {f2(b['mape_9-12'], 0)}% |")
        for n in ("naive", "seasonal_naive", "mean_4q", "mean_8q"):
            per = [ref[t]["baselines"][n]["mase"] for t in tasks]
            b = {k: mean([ref[t]["baselines"][n][k] for t in tasks])
                 for k in ("mase_1-4", "mase_5-8", "mase_9-12", "mape_1-4", "mape_5-8", "mape_9-12")}
            L.append(f"| ({n}) | " + " | ".join(f2(x) for x in per) + f" | {f2(mean(per))} | {f2(b['mase_1-4'])} | "
                     f"{f2(b['mase_5-8'])} | {f2(b['mase_9-12'])} | {f2(b['mape_1-4'], 0)}% | {f2(b['mape_5-8'], 0)}% | {f2(b['mape_9-12'], 0)}% |")
    L += ["", "## The floor: sessions whose submitted forecast was no worse than each simple forecast", "",
          "| Arm | Sessions | naive | seasonal naive | mean of 4 quarters | mean of 8 quarters | all four | Submitted = Kumo |",
          "| --- | --- | --- | --- | --- | --- | --- | --- |"]
    for arm in arms:
        fs = [scores[r["session_id"]]["forecast"] for r in runs if r["arm"] == arm and r["session_id"] in scores]
        fs = [f for f in fs if f.get("beats")]
        if fs:
            c = lambda n: sum(f["beats"][n] for f in fs)             # noqa: E731
            L.append(f"| {arm} | {len(fs)} | {c('naive')} | {c('seasonal_naive')} | {c('mean_4q')} | {c('mean_8q')} | "
                     f"{sum(all(f['beats'].values()) for f in fs)} | {sum(bool(f.get('final_is_kumo')) for f in fs)} |")
    L += ["", "## Steps and context cost per session (mean over the tasks)", "",
          "| Arm | Sessions | Tool calls | API calls | Python runs | Tracebacks | Tool errors | Agent tokens | Output tokens | Cost $ | Wall min |",
          "| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |"]
    for arm in arms:
        rs = [r for r in runs if r["arm"] == arm and r["session_id"] in scores]
        sc = [scores[r["session_id"]] for r in rs]
        if not sc:
            continue
        m = lambda fn: st.mean(fn(s) for s in sc)                 # noqa: E731
        L.append(f"| {arm} | {len(sc)} | {m(lambda s: s.get('tool_calls', 0)):.0f} | {m(lambda s: s.get('api_calls', 0)):.0f} | "
                 f"{m(lambda s: s['use'].get('python_runs', 0)):.1f} | {m(lambda s: s.get('tracebacks', 0)):.1f} | "
                 f"{m(lambda s: s.get('tool_errors', 0)):.1f} | "
                 f"{m(lambda s: s.get('agent_input_tokens', 0) + s.get('agent_output_tokens', 0)) / 1e3:.0f}K | "
                 f"{m(lambda s: s.get('agent_output_tokens', 0)) / 1e3:.1f}K | {st.mean((r.get('total_cost_usd') or 0) for r in rs):.2f} | "
                 f"{st.mean((r.get('wall_s') or 0) for r in rs) / 60:.1f} |")
    L += ["", "## What each session pulled into its context (characters returned by tools, mean per session)", "",
          "| Arm | Skill text read | Skill text searched | Skill files read whole (sessions) | Package source read | Guard errors met | allow= written |",
          "| --- | --- | --- | --- | --- | --- | --- |"]
    for arm in arms:
        us = [scores[r["session_id"]]["use"] for r in runs if r["arm"] == arm and r["session_id"] in scores]
        us = [u for u in us if u]
        if not us:
            continue
        whole, guards = {}, {}
        for u in us:
            for f in u["skill_whole_files"]:
                whole[f] = whole.get(f, 0) + 1
            for g, n in u["guard_errors"].items():
                guards[g] = guards.get(g, 0) + n
        L.append(f"| {arm} | {st.mean(u['skill_read_chars'] for u in us):,.0f} | {st.mean(u['skill_search_chars'] for u in us):,.0f} | "
                 + (", ".join(f"{f} {n}" for f, n in sorted(whole.items(), key=lambda x: -x[1])) or "none")
                 + f" | {st.mean(u['source_chars'] for u in us):,.0f} | "
                 + (", ".join(f"{g} {n}" for g, n in sorted(guards.items())) or "none")
                 + f" | {sum(u['allow_overrides'] for u in us)} |")
    marks = [("Kumo Forecast on a history padded to 512 rows", lambda c, t: bool(re.search(r"KumoForecast\(|kumo_forecast\(", c) and re.search(r"pad|512", c))
              or bool(re.search(r"KumoForecast|Kumo Forecast", t) and re.search(r"\bpad", t, re.I))),
             ("wrote the post-fit report", lambda c, t: bool(re.search(r"\b(RP|R|report)\.(write|collect)\(", c))),
             ("ran a sign check or a driver placebo", lambda c, t: bool(re.search(r"sign_check\(|\.drivers\(", c))),
             ("overrode a guard (allow=)", lambda c, t: bool(re.search(r"allow\s*=\s*[\[{]", c))),
             ("used tools/series.py", lambda c, t: bool(re.search(r"\bS\.backtest\(|series\.backtest\(", c))),
             ("rebased the history onto one segment basis", lambda c, t: bool(re.search(r"basis", c))),
             ("shuffled or random split", lambda c, t: bool(re.search(r"shuffle\s*=\s*True|train_test_split|KFold\(", c)))]
    L += ["", "## What the sessions' code did (sessions out of those run; from the scripts kept in each workspace, every command "
          "the session ran and summary.txt)", "",
          "| Arm | Sessions | " + " | ".join(m[0] for m in marks) + " |", "| --- | --- | " + " | ".join("---" for _ in marks) + " |"]
    for arm in arms:
        rs = [r for r in runs if r["arm"] == arm]
        if not rs:
            continue
        counts = []
        for _, fn in marks:
            k = 0
            for r in rs:
                code = "\n".join([v for name, v in (r.get("code") or {}).items() if name.endswith((".py", ".sh", ".ipynb"))]
                                 + cmds.get(r["session_id"], []))
                prose = {l.strip() for n in ("out/summary.txt", "out/diagnosis.md")
                         for l in r["files"].get(n, "").splitlines() if len(l.strip()) > 12}
                code = "\n".join(l for l in code.splitlines() if l.strip() not in prose)   # a deliverable written through the shell is not code
                k += fn(code, r["files"].get("out/summary.txt", ""))
            counts.append(k)
        L.append(f"| {arm} | {len(rs)} | " + " | ".join(str(k) for k in counts) + " |")
    if grades:
        graders = sorted({g for v in grades.values() for g in v})
        L += ["", f"## Process and diagnosis rubric (0 to 2 per item; mean of graders {', '.join(graders)}; mean over sessions)", "",
              "Each grader is given a session's deliverables, the scripts kept in its workspace and every command it ran, under an "
              "anonymous id and with the workspace path removed. Grades made from the kept scripts alone (the first packet: a "
              "session that ran its code inline was marked \"cannot be verified\") stay in `results/grades.jsonl` and are not read.", "",
              "A session's grade is from the first pass that graded it. Sessions of different packets were graded beside "
              "different company, so compare arms within a packet first: the six arms with two repetitions (one packet per "
              "task and repetition), the later builds before Sonnet's change, the Sonnet sessions after it, and any set below.", ""]
        head = ["| Arm | Sessions | " + " | ".join(RUBRIC_P) + " | Process (of 18) | " + " | ".join(RUBRIC_D) + " | Diagnosis (of 12) |",
                "| --- | --- | " + " | ".join("---" for _ in RUBRIC_P) + " | --- | " + " | ".join("---" for _ in RUBRIC_D) + " | --- |"]
        scored = lambda g, k: isinstance(g.get(k), dict) and "score" in g[k]      # noqa: E731

        def total_of(gr, sids, keys):
            """The mean over sessions of the sum over items, an item the mean of its graders."""
            return mean([sum(st.mean(g[k]["score"] for g in gr[sid].values() if scored(g, k)) for k in keys
                             if any(scored(g, k) for g in gr[sid].values())) for sid in sids])

        def rubric_rows(gr):
            """The table's rows for the arms graded in `gr`, and how often its two graders gave an item the same score."""
            rows, agree, total = [], 0, 0
            for arm in arms:
                sids = [r["session_id"] for r in runs if r["arm"] == arm and r["session_id"] in gr]
                if not sids:
                    continue
                item = lambda k: mean([st.mean(g[k]["score"] for g in gr[sid].values() if scored(g, k))   # noqa: E731
                                       for sid in sids if any(scored(g, k) for g in gr[sid].values())])
                p = [item(k) for k in RUBRIC_P]
                dd = [item(k) for k in RUBRIC_D]
                rows.append(f"| {arm} | {len(sids)} | " + " | ".join(f2(x, 1) for x in p) + f" | {f2(sum(x or 0 for x in p), 1)} | "
                            + " | ".join(f2(x, 1) for x in dd) + f" | {f2(sum(x or 0 for x in dd), 1)} |")
                for sid in sids:
                    gs = list(gr[sid].values())
                    if len(gs) == 2:
                        for k in RUBRIC_P + RUBRIC_D:
                            if scored(gs[0], k) and scored(gs[1], k):
                                total += 1
                                agree += gs[0][k]["score"] == gs[1][k]["score"]
            return rows, agree, total

        rows, agree, total = rubric_rows(grades)
        L += head + rows
        if total:
            L += ["", f"Grader agreement: {agree} of {total} item scores the same ({agree / total:.0%})."]
        for name, gr in sets.items():
            rows, agree, total = rubric_rows(gr)
            L += ["", f"### Graded side by side: {name}", "",
                  "These sessions were graded in one packet per task, so the rows compare like with like."
                  + (f" The two graders gave the same score on {agree} of {total} items ({agree / total:.0%})." if total else ""), ""]
            L += head + rows
            again = [sid for sid in gr if all(grades[sid].get(g) is not v for g, v in gr[sid].items())]
            same = both = 0
            for sid in again:
                for g, v in gr[sid].items():
                    for k in RUBRIC_P + RUBRIC_D:
                        if g in grades[sid] and scored(v, k) and scored(grades[sid][g], k):
                            both += 1
                            same += v[k]["score"] == grades[sid][g][k]["score"]
            if both:
                L += ["", f"{len(again)} of these sessions had been graded before, in another packet. There their process averaged "
                      f"{f2(total_of(grades, again, RUBRIC_P), 1)} and their diagnosis {f2(total_of(grades, again, RUBRIC_D), 1)}; here "
                      f"{f2(total_of(gr, again, RUBRIC_P), 1)} and {f2(total_of(gr, again, RUBRIC_D), 1)}. The same grader gave the same "
                      f"session the same score on {same} of {both} items ({same / both:.0%})."]
        L += ["", "## What each session claimed and what happened", "",
              "| Arm | Task | Submitted forecast | Claimed backtest MASE | Hidden MASE | Claimed MAPE | Hidden MAPE | Best simple (hidden MASE) |",
              "| --- | --- | --- | --- | --- | --- | --- | --- |"]
        for r in runs:
            sid = r["session_id"]
            g = next(iter(grades.get(sid, {}).values()), {})
            c = g.get("claimed") or {}
            f = scores.get(sid, {}).get("forecast", {})
            fin = f.get("final") or {}
            bb = f.get("best_baseline")
            L.append(f"| {r['arm']} | {r['task']} | {str(g.get('final_model', ''))[:90]} | {c.get('final_mase')} | {f2(fin.get('mase'))} | "
                     f"{c.get('final_mape')} | {f2(fin.get('mape'), 0)}% | "
                     + (f"{bb} {ref[r['task']]['baselines'][bb]['mase']:.2f}" if bb else "-") + " |")
    L += ["", "## Sessions", "", "| Arm | Rep | Task | Output | MASE | MAPE | Kumo MASE | Turns | Cost $ | Wall min | Skill sha |",
          "| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |"]
    for r in runs:
        f = scores.get(r["session_id"], {}).get("forecast", {})
        L.append(f"| {r['arm']} | {r['rep']} | {r['task']} | {'yes' if f.get('output') else 'no ' + f.get('error', '')[:60]} | "
                 f"{f2((f.get('final') or {}).get('mase'))} | {f2((f.get('final') or {}).get('mape'), 0)}% | "
                 f"{f2((f.get('kumo') or {}).get('mase'))} | {r.get('num_turns')} | {(r.get('total_cost_usd') or 0):.2f} | "
                 f"{(r.get('wall_s') or 0) / 60:.0f} | {r.get('skill_sha')} |")
    (HERE / "RESULTS-gs.md").write_text("\n".join(L) + "\n")
    print("\n".join(L))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("setup")
    r = sub.add_parser("run")
    r.add_argument("--arm", required=True)
    r.add_argument("--model", required=True)
    r.add_argument("--skill", default=None)
    r.add_argument("--reps", type=int, default=1)
    r.add_argument("--first-rep", type=int, default=1)
    r.add_argument("--tasks", default="all")
    r.add_argument("--concurrency", type=int, default=2)
    r.add_argument("--budget", type=float, default=8.0)
    r.add_argument("--timeout", type=int, default=3600)
    s = sub.add_parser("score")
    s.add_argument("--rescore", action="store_true")
    g = sub.add_parser("grade")
    g.add_argument("--graders", default="claude-opus-5-5,claude-sonnet-5-5")
    g.add_argument("--arms", default=None)
    g.add_argument("--reps", default=None)
    g.add_argument("--tag", default="", help="suffix of the packet folder, so that two grade commands can run at once")
    g.add_argument("--set", default=None, help="name these passes as a side-by-side set: sessions already graded keep their "
                                                "first grade, and the report shows the set in a table of its own")
    g.add_argument("--tasks", default=None)
    g.add_argument("--concurrency", type=int, default=4)
    sub.add_parser("report")
    sub.add_parser("trim")
    a = ap.parse_args()
    if not os.environ.get("KUMO_BENCH_ROOT"):
        sys.exit("set KUMO_BENCH_ROOT to a scratch folder outside git")
    {"setup": setup, "run": run, "score": score, "grade": grade, "report": report, "trim": trim}[a.cmd](a)
