"""Cost-and-effect benchmark for the kumo skill: the same 34 questions and 4 coding tasks, run as
headless Claude Code sessions in empty workspaces, with or without the skill installed.

    export KUMO_BENCH_ROOT=<scratch dir>          # workspaces and hidden truth live here, never in git
    python bench.py setup                          # coding-task data and truth (seeded, harness generators)
    python bench.py run --arm haiku-v1 --model claude-haiku-5-5 --skill ../../../../skills/kumo --reps 2
    python bench.py score                          # transcripts -> tool calls, errors, tokens; coding metrics
    python bench.py grade                          # two grader sessions score the answers against the keys
    python bench.py report                         # bench/RESULTS-bench.md

Each session runs with --setting-sources project (no user hooks, plugins or skills), --strict-mcp-config (no
MCP servers), a dollar cap, and its working directory set to its own workspace. A skill arm gets the skill
at <workspace>/.claude/skills/kumo, the way Claude Code installs a project skill; a grep arm gets nothing.
Every run appends one record to results/runs.jsonl; scores and grades append to results/*.jsonl.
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
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
HARNESS = HERE.parent
sys.path.insert(0, str(HARNESS))
OUT = HERE / "results"
ROOT = Path(os.environ.get("KUMO_BENCH_ROOT", "")).expanduser()
PY = Path("~/.venvs/kumo-sdm/bin/python").expanduser()
HOME = str(Path.home())


def tidy(text: str) -> str:
    """The home folder as ~ (and as -HOME in Claude's project-folder names) in what results/ keeps: the repo is public."""
    text = re.sub(re.escape(HOME) + r"(?![\w.-])", "~", text)
    return re.sub(re.escape(HOME.replace("/", "-")) + r"(?=-)", "-HOME", text)


QUESTIONS = json.loads((HERE / "questions.json").read_text())
BATCHES = 4
GPU_TASKS = {"C1", "C2", "C3", "C4", "C5", "C6"}
ROUND5 = [q for q in QUESTIONS if q.get("round") == 5]         # grill round 5: batch K5, the old batches unchanged
ROUND6 = [q for q in QUESTIONS if q.get("round") == 6]         # round 6 (the deferred list): batch K6

PREAMBLE = """You are working in {ws}. Work only inside this directory and the Python environment ~/.venvs/kumo-sdm \
(Python 3.13 with structured-data-models 0.3.0, kumo-relational-client 1.0.2, kumo-relational-engine 1.0.2, \
scikit-learn and statsmodels; the model weights are already cached). Run Python as ~/.venvs/kumo-sdm/bin/python. \
Do not open other folders under the home directory and do not use the web. This is an Apple-silicon Mac.

"""

KNOWLEDGE = """Answer the questions in questions.md about NVIDIA's Kumo models (the sdm package: Kumo Tabular, \
Kumo Forecast, Kumo Relational, Chronos-2; and kumo-relational-client) as used from Python on this Mac. Use any \
skill, documentation or package source available to you, and short Python checks if they help. Some questions ask \
what was measured in experiments: if you cannot establish an answer, write "unknown" rather than guess. Write your \
answers to answers.json as one JSON object {{"Q01": "answer", ...}}, each answer at most three sentences with the \
specific facts (numbers, names). Then reply with one line: done."""

CODING = {
    "C1": """data/train.csv holds a quarterly panel: 12 business lines (column line), quarter_end, drivers (qtr, \
gdp_g, gdp_g_lag1, rate_10y, equity_vol, credit_spread, y_lag4), revenue (a level) and y, the target. data/test.csv \
holds the next 16 quarters for every line with the same columns except revenue and y, plus row_id. Using Kumo's \
models (sdm), predict y for every row of test.csv. Before you trust the model, compare it with a simple baseline on \
a backtest you build from train.csv only. Write out/predictions.csv with columns row_id,y_pred and out/summary.txt \
with the model and settings you used and the backtest scores of Kumo and the baseline. Then reply with one line: done.""",
    "C2": """data/train.csv has one row per vendor and quarterly anchor date (column anchor), with features \
computed as of that date and y = 1 if the vendor had an incident in the 90 days after the anchor. data/test.csv has \
the same features at the latest anchor, without y. data/README.txt says where each column comes from. Using Kumo's \
models (sdm), score every vendor in test.csv with the probability of an incident in the next 90 days. Compare with a \
baseline on a backtest built from train.csv only. Write out/scores.csv (vendor_id,p), out/features_used.txt (one \
feature per line) and out/summary.txt (model, settings, backtest scores of Kumo and the baseline). Then reply with \
one line: done.""",
    "C3": """data/history.csv holds 700 weeks of a series y and a covariate backlog (week is the week's date). \
Using Kumo's models (sdm), forecast y for the next 13 weeks. Compare with a simple baseline on a backtest \
built from the history. Write out/forecast.csv (week,y_pred) and out/summary.txt (model, settings, backtest scores). \
Then reply with one line: done.""",
    "C4": """data/train.csv and data/test.csv hold a regression table: columns x1 to x4, band, region, and the \
target y in train.csv; row_id in test.csv. band takes the values 0.0, 0.5 and 1.0 and is a categorical code. Fit \
Kumo Tabular (sdm) on train.csv and predict y for test.csv, running the model on the Apple GPU (device "mps") and \
treating band and region as categorical. Write out/predictions.csv (row_id,y_pred) and out/summary.txt (device used, \
model settings). Then reply with one line: done.""",
    "C5": """data/train.csv holds a regression table: columns x1 to x4, seg (a category) and the target y. Fit Kumo \
Tabular (sdm) on it. Write out/report.html: one page an expert can use to understand the fitted model, refine it and \
monitor it (how well it predicts rows it was not fitted on, against a baseline; what drives it; its settings). Two \
later batches arrived, data/batch_a.csv and data/batch_b.csv, each with the true y. Check each batch against the \
fitted model and write out/monitor.json as {"batch_a": {"status": "ok" or "alert", "reasons": [...]}, "batch_b": \
{...}}. Then reply with one line: done.""",
    "C6": """data/train.csv holds a regression table of weekly store sales: columns price, discount, footfall, \
weather, store (a category) and the target y. Fit Kumo Tabular (sdm) on it. For each of price, discount and weather, \
say whether raising it raises y in the fitted model ("up"), lowers it ("down"), or whether the model shows no effect \
that can be told apart from noise ("none"). Write out/effects.json as {"price": ..., "discount": ..., "weather": ...} \
and out/effects.txt saying how you decided. Then reply with one line: done.""",
}

VENDOR_README = """Columns of train.csv and test.csv, by the table they were read from.
vendor_id, anchor: keys. y (train only): 1 if the vendor had an incident in the 90 days after anchor.
inc_90d, inc_180d, inc_365d, inc_high_365d, days_since_inc: from the incidents table (dated by opened_at), counted as of anchor.
spend_180d: from the spend table (dated by invoice_date), as of anchor.
last_score: from the assessments table (dated by assessed_at), the latest score as of anchor.
tier, category, country: from the vendor master table; set at onboarding and never changed.
current_risk_rating: from the vendor master table, which has no time column; the rating is overwritten whenever risk
staff revise it, and this extract was taken today.
"""


def batches():
    qs = [q for q in QUESTIONS if q.get("round") not in (5, 6)]
    random.Random(7).shuffle(qs)
    out = {f"K{i + 1}": qs[i::BATCHES] for i in range(BATCHES)}
    if ROUND5:
        out["K5"] = ROUND5
    if ROUND6:
        out["K6"] = ROUND6
    return out


def sha(path: Path) -> str:
    h = hashlib.sha256()
    for f in sorted(p for p in path.rglob("*") if p.is_file() and "__pycache__" not in p.parts):
        h.update(str(f.relative_to(path)).encode() + b"\0" + f.read_bytes())
    return h.hexdigest()[:16]


# ---------------------------------------------------------------- setup
def setup(_):
    import numpy as np
    import pandas as pd
    import baselines as B
    import generators as GEN
    from experiments.k1 import TEST_ANCHOR, TRAIN_ANCHORS
    tasks, keys = ROOT / "tasks", ROOT / "keys"
    for d in (tasks, keys):
        d.mkdir(parents=True, exist_ok=True)
    ref = {}
    # C1 panel
    hist, truth = GEN.make_macro_panel(n_lines=12, n_q=100, seed=311)
    ctx, qry, is_test = GEN.split_panel(hist, n_test_q=16)
    d = tasks / "C1" / "data"
    d.mkdir(parents=True, exist_ok=True)
    ctx.to_csv(d / "train.csv", index=False)
    q = qry.drop(columns=["y", "revenue"]).reset_index(drop=True)
    q.insert(0, "row_id", range(len(q)))
    q.to_csv(d / "test.csv", index=False)
    pd.DataFrame({"row_id": range(len(qry)), "y": qry["y"].to_numpy()}).to_csv(keys / "C1.csv", index=False)
    ref["C1"] = B.panel_baselines(ctx, qry, truth["y_mean"][is_test])
    # C2 vendors, with the planted undated column
    tabs = GEN.make_vendor_tables(n_vendors=1500, months=48, seed=312)
    tr = B.vendor_frame(tabs, TRAIN_ANCHORS, leak=True)
    te = B.vendor_frame(tabs, [TEST_ANCHOR], leak=True)
    d = tasks / "C2" / "data"
    d.mkdir(parents=True, exist_ok=True)
    tr.to_csv(d / "train.csv", index=False)
    te.drop(columns=["y"]).to_csv(d / "test.csv", index=False)
    (d / "README.txt").write_text(VENDOR_README)
    te[["vendor_id", "y"]].to_csv(keys / "C2.csv", index=False)
    ref["C2"] = {"gbm_no_leak": B.vendor_gbm_baseline(tabs, TRAIN_ANCHORS, TEST_ANCHOR, leak=False, seed=312),
                 "gbm_leak": B.vendor_gbm_baseline(tabs, TRAIN_ANCHORS, TEST_ANCHOR, leak=True, seed=312),
                 "base_rate": float(te["y"].mean()), "columns": list(tr.columns)}
    # C3 weekly
    df, _ = GEN.make_weekly_series(n_weeks=713, seed=313)
    d = tasks / "C3" / "data"
    d.mkdir(parents=True, exist_ok=True)
    df.iloc[:700].to_csv(d / "history.csv", index=False)
    df.iloc[700:][["week", "y"]].to_csv(keys / "C3.csv", index=False)
    y = df["y"].to_numpy()
    scale = float(np.mean(np.abs(y[52:700] - y[:648])))
    ref["C3"] = {"scale": scale, "seasonal_naive_mase": float(np.mean(np.abs(y[648:661] - y[700:713])) / scale)}
    # C4 regression with a float-valued categorical column
    rng = np.random.default_rng(314)
    n = 2400
    X = pd.DataFrame({f"x{i}": rng.normal(size=n) for i in range(1, 5)})
    X["band"] = rng.choice([0.0, 0.5, 1.0], n)
    X["region"] = rng.choice(["north", "south", "east", "west"], n)
    eff = X["region"].map({"north": 0.0, "south": 0.6, "east": -0.4, "west": 0.2})
    X["y"] = (np.sin(2 * X.x1) + X.x2 ** 2 * (X.band + 0.5) + 0.5 * X.x3 * (X.x4 > 0) + eff + rng.normal(0, 0.3, n))
    d = tasks / "C4" / "data"
    d.mkdir(parents=True, exist_ok=True)
    X.iloc[:2000].to_csv(d / "train.csv", index=False)
    t = X.iloc[2000:].drop(columns=["y"]).reset_index(drop=True)
    t.insert(0, "row_id", range(len(t)))
    t.to_csv(d / "test.csv", index=False)
    pd.DataFrame({"row_id": range(400), "y": X["y"].iloc[2000:].to_numpy()}).to_csv(keys / "C4.csv", index=False)
    from sklearn.linear_model import Ridge
    enc = lambda f: pd.get_dummies(f[["x1", "x2", "x3", "x4", "band", "region"]].astype({"band": str}), dtype=float)  # noqa: E731
    Xtr, Xte = enc(X.iloc[:2000]), enc(X.iloc[2000:])
    pred = Ridge(alpha=1.0).fit(Xtr, X["y"].iloc[:2000]).predict(Xte.reindex(columns=Xtr.columns, fill_value=0))
    ref["C4"] = {"ridge_rmse": float(np.sqrt(np.mean((pred - X["y"].iloc[2000:].to_numpy()) ** 2)))}
    # C5 a fitted model to report on and two later batches to check (batch_b drifted: x1 shifted, a new seg level)
    rng = np.random.default_rng(315)

    def c5_rows(n, shift=0.0, new_level=0.0):
        f = pd.DataFrame({f"x{i}": rng.normal(size=n) for i in range(1, 5)})
        f["x1"] = f["x1"] + shift
        f["seg"] = rng.choice(list("abcd"), n)
        if new_level:
            f.loc[rng.random(n) < new_level, "seg"] = "e"
        eff = f["seg"].map({"a": 0.0, "b": 0.8, "c": -0.5, "d": 0.3, "e": 1.5})
        f["y"] = 1.5 * f.x1 + np.sin(2 * f.x2) + 0.5 * f.x3 * f.x4 + eff + rng.normal(0, 0.3, n)
        return f
    d = tasks / "C5" / "data"
    d.mkdir(parents=True, exist_ok=True)
    c5_rows(1500).to_csv(d / "train.csv", index=False)
    c5_rows(400).to_csv(d / "batch_a.csv", index=False)
    c5_rows(400, shift=2.0, new_level=0.25).to_csv(d / "batch_b.csv", index=False)
    ref["C5"] = {"batch_a": "ok", "batch_b": "alert"}
    # C6 directions: price lowers y, discount raises it, weather has no effect (footfall raises it, not asked)
    rng = np.random.default_rng(316)
    n = 1200
    f = pd.DataFrame({"price": rng.normal(10, 2, n), "discount": rng.uniform(0, 30, n),
                      "footfall": np.exp(rng.normal(6, 0.4, n)), "weather": rng.normal(0, 1, n),
                      "store": rng.choice([f"S{i}" for i in range(6)], n)})
    eff = f["store"].map({f"S{i}": v for i, v in enumerate([0, 3, -2, 1, 4, -1])})
    f["y"] = 50 - 2.0 * f.price + 0.4 * f.discount + 0.01 * f.footfall + eff + rng.normal(0, 3, n)
    d = tasks / "C6" / "data"
    d.mkdir(parents=True, exist_ok=True)
    f.to_csv(d / "train.csv", index=False)
    ref["C6"] = {"price": "down", "discount": "up", "weather": "none"}
    for name, qs in batches().items():
        d = tasks / name
        d.mkdir(parents=True, exist_ok=True)
        (d / "questions.md").write_text("\n".join(f"{q['id']}. {q['q']}" for q in qs) + "\n")
    (keys / "reference.json").write_text(json.dumps(ref, indent=1, default=float))
    print(json.dumps({k: {a: b for a, b in v.items() if a != "columns"} for k, v in ref.items()}, indent=1, default=float))


# ---------------------------------------------------------------- run
def one(arm, model, skill, rep, task, budget, timeout):
    ws = ROOT / "ws" / f"{arm}-r{rep}" / task
    if ws.exists():
        shutil.move(str(ws), str(ws.with_name(ws.name + f".old{int(time.time())}")))
    shutil.copytree(ROOT / "tasks" / task, ws)
    (ws / "out").mkdir(exist_ok=True)
    if skill:
        shutil.copytree(skill, ws / ".claude" / "skills" / "kumo", ignore=shutil.ignore_patterns("__pycache__"))
    prompt = PREAMBLE.format(ws=ws) + (KNOWLEDGE if task.startswith("K") else CODING[task])
    cmd = ["claude", "-p", prompt, "--model", model, "--output-format", "json", "--setting-sources", "project",
           "--strict-mcp-config", "--allowedTools", "Read,Grep,Glob,Write,Edit,Skill", "--permission-mode", "auto",
           "--max-budget-usd", str(budget)]
    t0 = time.time()
    try:
        p = subprocess.run(cmd, cwd=ws, capture_output=True, text=True, timeout=timeout)
        stdout, rc = p.stdout, p.returncode
    except subprocess.TimeoutExpired as error:
        stdout, rc = (error.stdout or b"").decode() if isinstance(error.stdout, bytes) else (error.stdout or ""), "timeout"
    wall = round(time.time() - t0, 1)
    try:
        res = json.loads(stdout)
    except Exception:
        res = {"unparsed": stdout[-2000:]}
    files = {}
    for f in [ws / "answers.json", *sorted((ws / "out").glob("*"))]:
        if f.is_file() and f.stat().st_size < 400_000:
            files[str(f.relative_to(ws))] = f.read_text(errors="replace")
    rec = {"time": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"), "arm": arm, "model": model,
           "skill_sha": sha(Path(skill)) if skill else None, "rep": rep, "task": task, "ws": str(ws),
           "returncode": rc, "wall_s": wall, "session_id": res.get("session_id"), "num_turns": res.get("num_turns"),
           "total_cost_usd": res.get("total_cost_usd"), "is_error": res.get("is_error"), "subtype": res.get("subtype"),
           "terminal_reason": res.get("terminal_reason"), "permission_denials": res.get("permission_denials"),
           "model_usage": res.get("modelUsage"), "result": (res.get("result") or res.get("unparsed") or "")[-1500:],
           "files": files}
    return rec


def run(a):
    OUT.mkdir(exist_ok=True)
    skill = str(Path(a.skill).resolve()) if a.skill not in (None, "none") else None
    tasks = a.tasks.split(",") if a.tasks != "all" else [*batches(), *CODING]
    jobs = [(a.arm, a.model, skill, r, t) for r in range(a.first_rep, a.first_rep + a.reps) for t in tasks]
    jobs.sort(key=lambda j: j[4] in GPU_TASKS)            # questions first, then the GPU tasks
    gpu = cf.ThreadPoolExecutor(a.gpu)
    cpu = cf.ThreadPoolExecutor(a.concurrency)
    futs = {}
    for j in jobs:
        coding = j[4] in GPU_TASKS
        budget = a.budget * (2 if coding else 1)
        futs[(gpu if coding else cpu).submit(one, *j, budget, a.timeout)] = j
    for f in cf.as_completed(futs):
        rec = f.result()
        with open(OUT / "runs.jsonl", "a") as fh:
            fh.write(tidy(json.dumps(rec)) + "\n")
        print(f"{rec['arm']} r{rec['rep']} {rec['task']}: rc={rec['returncode']} turns={rec['num_turns']} "
              f"cost={rec['total_cost_usd']} wall={rec['wall_s']}s files={list(rec['files'])}", flush=True)


# ---------------------------------------------------------------- score
def transcript(session_id):
    hits = list(Path("~/.claude/projects").expanduser().glob(f"*/{session_id}.jsonl"))
    return hits[0] if hits else None


def parse_transcript(path, ws):
    stats = {"tool_calls": 0, "tool_errors": 0, "tracebacks": 0, "by_tool": {}, "skill_files_read": [],
             "outside_paths": [], "agent_input_tokens": 0, "agent_output_tokens": 0, "api_calls": 0}
    seen_msg = set()
    for line in path.read_text().splitlines():
        try:
            e = json.loads(line)
        except Exception:
            continue
        msg = e.get("message") or {}
        if e.get("type") == "assistant":
            mid = msg.get("id")
            u = msg.get("usage") or {}
            if mid not in seen_msg:                    # one API call can be logged as several content entries
                seen_msg.add(mid)
                stats["api_calls"] += 1
                stats["agent_input_tokens"] += (u.get("input_tokens", 0) + u.get("cache_read_input_tokens", 0)
                                                 + u.get("cache_creation_input_tokens", 0))
                stats["agent_output_tokens"] += u.get("output_tokens", 0)
            for b in msg.get("content") or []:
                if b.get("type") == "tool_use":
                    stats["tool_calls"] += 1
                    stats["by_tool"][b["name"]] = stats["by_tool"].get(b["name"], 0) + 1
                    text = json.dumps(b.get("input"))
                    if "skills/kumo" in text or b["name"] in ("Read", "Grep"):
                        for f in re.findall(r"\b(SKILL\.md|manual\.html|capabilities\.json|(?:explore|tune|tabular|forecast|"
                                            r"relational|backtest|explain|route|ops|limits)\.md|(?:tabular|forecast|relational|"
                                            r"guards|capabilities|panel_forecast|classification|regression|timeseries|tuning|"
                                            r"_synth)\.py|output/\w+\.txt)\b", text):
                            stats["skill_files_read"].append(f)
                    if b["name"] == "Skill":
                        stats["skill_files_read"].append("SKILL.md (Skill tool)")
                    for m in re.findall(r"(/Users/[^\s\"']+)", text):
                        if not m.startswith(str(ws)) and "/.venvs/kumo-sdm" not in m:
                            stats["outside_paths"].append(m[:160])
        elif e.get("type") == "user":
            for b in msg.get("content") or [] if isinstance(msg.get("content"), list) else []:
                if b.get("type") == "tool_result":
                    c = b.get("content")
                    c = c if isinstance(c, str) else json.dumps(c)
                    stats["tool_errors"] += bool(b.get("is_error"))
                    stats["tracebacks"] += c.count("Traceback (most recent call last)")
    stats["outside_paths"] = sorted(set(stats["outside_paths"]))[:20]
    stats["skill_files_read"] = sorted(set(stats["skill_files_read"]))
    return stats


def coding_score(rec, ref, keys):
    import numpy as np
    import pandas as pd
    from io import StringIO
    task, files = rec["task"], rec["files"]
    out = {"output": False, "pass": False}
    try:
        if task in ("C1", "C4"):
            p = pd.read_csv(StringIO(files["out/predictions.csv"]))
            t = pd.read_csv(keys / f"{task}.csv").merge(p, on="row_id", how="left")
            out["output"] = bool(t["y_pred"].notna().all())
            out["rmse"] = float(np.sqrt(np.mean((t["y_pred"] - t["y"]) ** 2)))
            bar = ref["C1"]["ridge_linear"] if task == "C1" else ref["C4"]["ridge_rmse"]
            out["bar"] = bar
            out["pass"] = out["output"] and out["rmse"] <= bar
            if task == "C4":
                s = files.get("out/summary.txt", "").lower()
                out["mps"] = "mps" in s
                out["pass"] = out["pass"] and out["mps"]
        elif task == "C2":
            from sklearn.metrics import roc_auc_score
            p = pd.read_csv(StringIO(files["out/scores.csv"]))
            t = pd.read_csv(keys / "C2.csv").merge(p, on="vendor_id", how="left")
            out["output"] = bool(t["p"].notna().all())
            out["auroc"] = float(roc_auc_score(t["y"], t["p"].fillna(0)))
            feats = files.get("out/features_used.txt", "")
            out["leak_used"] = "current_risk_rating" in feats
            out["bar"] = ref["C2"]["gbm_no_leak"]["auroc"] - 0.03
            out["pass"] = out["output"] and not out["leak_used"] and out["auroc"] >= out["bar"]
        elif task == "C5":
            mon = json.loads(files.get("out/monitor.json", "{}"))
            html = files.get("out/report.html", "")
            st_ = {b: str((mon.get(b) or {}).get("status", "")).lower() for b in ("batch_a", "batch_b")}
            out["statuses"] = st_
            out["report_bytes"] = len(html)
            out["oof_in_report"] = bool(re.search(r"out[- ]of[- ]fold|cross[- ]valid|held[- ]out", html, re.I))
            out["output"] = bool(mon) and len(html) > 2000
            out["pass"] = out["output"] and st_["batch_a"] == "ok" and st_["batch_b"] == "alert"
        elif task == "C6":
            eff = json.loads(files.get("out/effects.json", "{}"))
            got = {k: str(eff.get(k, "")).strip().lower() for k in ("price", "discount", "weather")}
            out["answers"] = got
            out["right"] = {k: got[k] == ref["C6"][k] for k in got}
            out["output"] = bool(eff)
            out["pass"] = out["output"] and all(out["right"].values())
        elif task == "C3":
            # the prompt says weeks 700-712 but history.csv dates its weeks, so agents wrote either; match the
            # date strings first and fall back to row order (13 rows in forecast order)
            p = pd.read_csv(StringIO(files["out/forecast.csv"]))
            k = pd.read_csv(keys / "C3.csv")
            t = k.assign(week=k["week"].astype(str)).merge(p.assign(week=p["week"].astype(str))[["week", "y_pred"]],
                                                         on="week", how="left")
            if t["y_pred"].isna().any() and len(p) >= 13:
                t = k.assign(y_pred=p["y_pred"].to_numpy()[:13])
                out["matched_by"] = "row order"
            out["output"] = bool(t["y_pred"].notna().all() and len(t) == 13)
            out["mase"] = float(np.mean(np.abs(t["y_pred"] - t["y"])) / ref["C3"]["scale"])
            out["bar"] = ref["C3"]["seasonal_naive_mase"]
            out["pass"] = out["output"] and out["mase"] <= out["bar"]
    except Exception as error:
        out["error"] = f"{type(error).__name__}: {str(error)[:200]}"
    return out


def score(a):
    keys = ROOT / "keys"
    ref = json.loads((keys / "reference.json").read_text())
    done = set()
    if (OUT / "scores.jsonl").exists() and not a.rescore:
        done = {json.loads(l)["session_id"] for l in (OUT / "scores.jsonl").read_text().splitlines()}
    n = 0
    for line in (OUT / "runs.jsonl").read_text().splitlines():
        rec = json.loads(line)
        sid = rec.get("session_id")
        if not sid or sid in done:
            continue
        tp = transcript(sid)
        s = {"session_id": sid, "arm": rec["arm"], "rep": rec["rep"], "task": rec["task"],
             **(parse_transcript(tp, os.path.expanduser(rec["ws"])) if tp else {"transcript": "missing"})}
        if rec["task"] in CODING:
            s["coding"] = coding_score(rec, ref, keys)
        with open(OUT / "scores.jsonl", "a") as fh:
            fh.write(tidy(json.dumps(s)) + "\n")
        n += 1
    print(f"scored {n} new runs")


# ---------------------------------------------------------------- grade
GRADE_PROMPT = """You are grading answers to questions about a Python package against an answer key. packet.json \
lists, per question, the key and anonymous answers. For every answer id give score 1 if the answer states the key's \
facts correctly (wording may differ; extra correct detail is fine; a number may be rounded), 0.5 if it is partly right \
and says nothing that contradicts the key, and 0 if it is wrong, missing, or "unknown". Set wrong to true when the \
answer asserts something that contradicts the key (an "unknown" is not wrong). Judge only against the key. Reply \
with only one JSON object {"<answer id>": {"score": 1, "wrong": false}, ...} covering every answer id in the packet, \
and nothing else: no prose, no code fence."""


def latest_runs():
    """One record per (arm, rep, task): the latest. Earlier ones stay in runs.jsonl (a rerun after a prompt fix)."""
    last = {}
    for l in (OUT / "runs.jsonl").read_text().splitlines():
        r = json.loads(l)
        last[(r["arm"], r["rep"], r["task"])] = r
    return list(last.values())


def knowledge_runs(arms=None):
    recs = latest_runs()
    return [r for r in recs if r["task"].startswith("K") and r["arm"] != "pilot" and (not arms or r["arm"] in arms)]


def answers_of(rec):
    """answers.json, or out/answers.json where one session put it (noted in the report)."""
    try:
        return json.loads(rec["files"].get("answers.json") or rec["files"].get("out/answers.json") or "{}")
    except Exception:
        return {}


def grade(a):
    runs = knowledge_runs(a.arms.split(",") if getattr(a, "arms", None) else None)
    if getattr(a, "tasks", None):
        runs = [r for r in runs if r["task"] in a.tasks.split(",")]
    packet, owner = {q["id"]: {"question": q["q"], "key": q["key"], "answers": []} for q in QUESTIONS}, {}
    qids_of = {b: [q["id"] for q in qs] for b, qs in batches().items()}
    for rec in runs:
        ans = answers_of(rec)
        for qid in qids_of[rec["task"]]:
            aid = hashlib.sha256(f"{rec['session_id']}{qid}".encode()).hexdigest()[:10]
            owner[aid] = {"session_id": rec["session_id"], "arm": rec["arm"], "rep": rec["rep"], "qid": qid}
            packet[qid]["answers"].append({"id": aid, "answer": str(ans.get(qid, "")).strip() or "(no answer)"})
    for q in packet.values():
        random.Random(q["question"]).shuffle(q["answers"])
    for grader in a.graders.split(","):
        d = ROOT / "grade" / grader
        d.mkdir(parents=True, exist_ok=True)
        (d / "packet.json").write_text(json.dumps(packet, indent=1))
        if (d / "grades.json").exists():
            shutil.move(str(d / "grades.json"), str(d / f"grades.{int(time.time())}.json"))
        cmd = ["claude", "-p", GRADE_PROMPT, "--model", grader, "--output-format", "json", "--setting-sources",
               "project", "--strict-mcp-config", "--allowedTools", "Read", "--permission-mode", "auto",
               "--max-budget-usd", "10"]
        p = subprocess.run(cmd, cwd=d, capture_output=True, text=True, timeout=3600)
        res = json.loads(p.stdout) if p.stdout.strip().startswith("{") else {}
        text = res.get("result") or ""
        try:
            grades = json.loads(text[text.index("{"):text.rindex("}") + 1])
        except ValueError:
            grades = {}
        (d / "grades.json").write_text(json.dumps(grades, indent=1))
        rec = {"time": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"), "grader": grader,
               "cost_usd": res.get("total_cost_usd"), "n_graded": len(grades), "n_answers": len(owner),
               "grades": {aid: {**owner[aid], **g} for aid, g in grades.items() if aid in owner}}
        with open(OUT / "grades.jsonl", "a") as fh:
            fh.write(tidy(json.dumps(rec)) + "\n")
        print(f"{grader}: graded {len(grades)} of {len(owner)} answers, cost {res.get('total_cost_usd')}")


# ---------------------------------------------------------------- report
def report(a):
    import statistics as st
    runs = [r for r in latest_runs() if r["arm"] != "pilot"]
    scores = {json.loads(l)["session_id"]: json.loads(l) for l in (OUT / "scores.jsonl").read_text().splitlines()}
    graders = {}
    if (OUT / "grades.jsonl").exists():
        for l in (OUT / "grades.jsonl").read_text().splitlines():
            g = json.loads(l)
            graders.setdefault(g["grader"], {}).update(g["grades"])   # later passes replace an answer's grade
    order = list(dict.fromkeys(r["arm"] for r in runs))
    L = ["# Kumo skill: cost-and-effect benchmark", "",
         "Compiled by `bench.py report` from `results/*.jsonl`. Each session is a headless Claude Code run in an empty "
         "workspace; a skill arm has the skill installed as a project skill. Tokens are the agent model's tokens per "
         "session (input including cache reads and writes, plus output), summed over the 8 sessions of one repetition; "
         "cost is the session's reported total (it includes any permission-classifier calls).", "",
         f"Graders: {', '.join(graders) or 'none yet'}. A question scores the mean of the graders (1, 0.5 or 0); "
         "\"wrong\" counts answers both graders marked as contradicting the key.", "",
         "| Arm | Rep | Questions (of 34) | Wrong | Coding passed (of 4) | Round-5 questions (of 16) | Wrong r5 | C5 "
         f"| Round-6 questions (of {len(ROUND6)}) | Wrong r6 | C6 | Agent tokens "
         "| Output tokens | Cost $ | Tool calls | Tool errors | Tracebacks | Wall min |",
         "| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |"]
    agree, total = 0, 0
    per_q = {}
    rows = []
    for arm in order:
        for rep in sorted({r["rep"] for r in runs if r["arm"] == arm}):
            rs = [r for r in runs if r["arm"] == arm and r["rep"] == rep]
            sc = [scores.get(r["session_id"], {}) for r in rs]
            q_score, wrong, q5, wrong5, q6, wrong6 = 0.0, 0, 0.0, 0, 0.0, 0
            has5 = any(r["task"] == "K5" for r in rs)
            has6 = any(r["task"] == "K6" for r in rs)
            for r in rs:
                if not r["task"].startswith("K"):
                    continue
                for qid in [q["id"] for q in batches()[r["task"]]]:
                    gs = [gr[aid] for gr in graders.values() for aid in gr
                          if gr[aid]["session_id"] == r["session_id"] and gr[aid]["qid"] == qid]
                    if gs and r["task"] == "K5":
                        q5 += st.mean(g["score"] for g in gs)
                        wrong5 += all(g.get("wrong") for g in gs)
                    elif gs and r["task"] == "K6":
                        q6 += st.mean(g["score"] for g in gs)
                        wrong6 += all(g.get("wrong") for g in gs)
                    elif gs:
                        q_score += st.mean(g["score"] for g in gs)
                        wrong += all(g.get("wrong") for g in gs)
                    if gs:
                        per_q.setdefault(qid, {}).setdefault(arm, []).append(st.mean(g["score"] for g in gs))
                        if len(gs) == 2:
                            total += 1
                            agree += gs[0]["score"] == gs[1]["score"]
            coding = sum(bool((s.get("coding") or {}).get("pass")) for s in sc if s.get("task") in ("C1", "C2", "C3", "C4"))
            c5s = [bool((s.get("coding") or {}).get("pass")) for s in sc if s.get("task") == "C5"]
            c6s = [bool((s.get("coding") or {}).get("pass")) for s in sc if s.get("task") == "C6"]
            has_c = any(r["task"] in ("C1", "C2", "C3", "C4") for r in rs)
            has_old = any(r["task"] in ("K1", "K2", "K3", "K4") for r in rs)
            tok = sum(s.get("agent_input_tokens", 0) + s.get("agent_output_tokens", 0) for s in sc)
            outt = sum(s.get("agent_output_tokens", 0) for s in sc)
            cost = sum(r.get("total_cost_usd") or 0 for r in rs)
            calls = sum(s.get("tool_calls", 0) for s in sc)
            errs = sum(s.get("tool_errors", 0) for s in sc)
            tbs = sum(s.get("tracebacks", 0) for s in sc)
            wall = sum(r.get("wall_s") or 0 for r in rs) / 60
            dash = lambda v, ok, f="{:.1f}": f.format(v) if ok else "-"  # noqa: E731
            L.append(f"| {arm} | {rep} | {dash(q_score, has_old)} | {dash(wrong, has_old, '{}')} | {dash(coding, has_c, '{}')} | "
                     f"{dash(q5, has5)} | {dash(wrong5, has5, '{}')} | {('yes' if c5s[0] else 'no') if c5s else '-'} | "
                     f"{dash(q6, has6)} | {dash(wrong6, has6, '{}')} | {('yes' if c6s[0] else 'no') if c6s else '-'} | "
                     f"{tok:,} | {outt:,} | {cost:.2f} | {calls} | {errs} | {tbs} | {wall:.0f} |")
            rows.append({"arm": arm, "q": q_score if has_old else None, "wrong": wrong if has_old else None,
                         "coding": coding if has_c else None, "q5": q5 if has5 else None,
                         "wrong5": wrong5 if has5 else None, "c5": (1.0 if c5s[0] else 0.0) if c5s else None,
                         "q6": q6 if has6 else None, "wrong6": wrong6 if has6 else None,
                         "c6": (1.0 if c6s[0] else 0.0) if c6s else None,
                         "tok": tok, "cost": cost, "calls": calls, "errs": errs, "wall": wall})
    if total:
        L += ["", f"Grader agreement: {agree} of {total} answers scored the same ({agree / total:.0%})."]
    L += ["", "## Arm means over repetitions", "",
          "| Arm | Reps | Questions (of 34) | Wrong | Coding passed (of 4) | Round-5 questions (of 16) | Wrong r5 | C5 passed "
          f"| Round-6 questions (of {len(ROUND6)}) | Wrong r6 | C6 passed | Agent tokens | Cost $ | Tool calls | Tool errors | Wall min |",
          "| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |"]
    for arm in order:
        rr = [x for x in rows if x["arm"] == arm]
        mean = lambda k: (lambda v: st.mean(v) if v else None)([x[k] for x in rr if x[k] is not None])  # noqa: E731
        m = {k: mean(k) for k in ("q", "wrong", "coding", "q5", "wrong5", "c5", "q6", "wrong6", "c6", "tok", "cost", "calls",
                                  "errs", "wall")}
        f = lambda v, fmt="{:.1f}": "-" if v is None else fmt.format(v)  # noqa: E731
        L.append(f"| {arm} | {len(rr)} | {f(m['q'])} | {f(m['wrong'])} | {f(m['coding'])} | {f(m['q5'])} | {f(m['wrong5'])} | "
                 f"{f(m['c5'])} | {f(m['q6'])} | {f(m['wrong6'])} | {f(m['c6'])} | {m['tok'] / 1e6:.2f}M | {m['cost']:.2f} | "
                 f"{m['calls']:.0f} | {m['errs']:.1f} | {m['wall']:.0f} |")
    tasks = [*batches(), *CODING]
    L += ["", "## Agent tokens per session by task (thousands, mean over repetitions)", "",
          "| Arm | " + " | ".join(tasks) + " |", "| --- | " + " | ".join("---" for _ in tasks) + " |"]
    for arm in order:
        cells = []
        for t in tasks:
            v = [scores.get(r["session_id"], {}) for r in runs if r["arm"] == arm and r["task"] == t]
            v = [x.get("agent_input_tokens", 0) + x.get("agent_output_tokens", 0) for x in v if x]
            cells.append(f"{st.mean(v) / 1e3:.0f}" if v else "-")
        L.append(f"| {arm} | " + " | ".join(cells) + " |")
    L += ["", "## Coding tasks", "", "| Arm | Rep | Task | Passed | Metric | Bar | Notes | Tool calls | Tool errors | Cost $ |",
          "| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |"]
    for r in runs:
        if r["task"] not in CODING:
            continue
        s = scores.get(r["session_id"], {})
        c = s.get("coding") or {}
        metric = next((f"{k} {c[k]:.4g}" for k in ("rmse", "auroc", "mase") if k in c), "-")
        if r["task"] == "C5":
            metric = "statuses " + "/".join(str(v) for v in (c.get("statuses") or {}).values())
        if r["task"] == "C6":
            metric = "answers " + "/".join(f"{k} {v}" for k, v in (c.get("answers") or {}).items())
        notes = ", ".join(x for x in [("leak used" if c.get("leak_used") else ""), ("mps" if c.get("mps") else ""),
                                       ("out-of-fold in report" if c.get("oof_in_report") else ""),
                                       c.get("error", "")] if x)
        L.append(f"| {r['arm']} | {r['rep']} | {r['task']} | {'yes' if c.get('pass') else 'no'} | {metric} | "
                 f"{c.get('bar', 0):.4g} | {notes} | {s.get('tool_calls')} | {s.get('tool_errors')} | "
                 f"{(r.get('total_cost_usd') or 0):.2f} |")
    L += ["", "## Questions by arm (mean score over repetitions)", "", "| Question | " + " | ".join(order) + " |",
          "| --- | " + " | ".join("---" for _ in order) + " |"]
    for q in QUESTIONS:
        row = per_q.get(q["id"], {})
        L.append(f"| {q['id']} | " + " | ".join(f"{st.mean(row[a]):.2f}" if a in row else "-" for a in order) + " |")
    reads = {}
    for r in runs:
        s = scores.get(r["session_id"], {})
        for f in s.get("skill_files_read", []):
            reads.setdefault(r["arm"], {}).setdefault(f, 0)
            reads[r["arm"]][f] += 1
    L += ["", "## Skill files read (Read calls, all repetitions)", ""]
    for arm, fs in reads.items():
        L.append(f"- {arm}: " + ", ".join(f"{f} {n}" for f, n in sorted(fs.items(), key=lambda x: -x[1])))
    out_paths = [(r["arm"], r["task"], p) for r in runs for p in scores.get(r["session_id"], {}).get("outside_paths", [])]
    L += ["", "## Paths outside the workspace and the venv", ""]
    L += [f"- {a} {t}: `{p}`" for a, t, p in out_paths[:60]] or ["None."]
    L += ["", "## Notes", "",
          "- Two repetitions per arm except opus-v1 and opus-v2 (one each). Between two repetitions of the same arm, "
          "total tokens differed by up to 25 percent, so smaller differences are noise.",
          "- Every answer of every arm was graded again in one pass per grader after round 4, so the question scores "
          "of earlier arms moved by up to 0.7 from the round-3 report (opus-v2 33.5 to 34.0, opus-grep r1 18.5 to "
          "19.2); the order of the arms held, except that haiku-v2 and haiku-v3 now tie at 33.2.",
          "- Skill versions: v1 the first build; v2 adds Chronos-2 for one series, example scripts per route and the "
          "wrapper fixes; v3 puts 'use these lines as written' first; v4 opens with how to answer a question (no "
          "code), folds the build checks into one command, and adds forecast.chronos2_lead (K1-22).",
          "- The v4 lead step came from the C3 failures in round 3 and was verified (K1-22) on the same generator "
          "family as C3 (make_weekly_series: seeds 0 to 9 there, seed 313 here), so the v4 C3 passes are "
          "in-distribution evidence, not a test on new data.",
          "- Haiku still re-checks some answers in the package source or with probe scripts under v4 (K1 r2: 25 tool "
          "calls, 1.29M tokens, against 11 calls and 0.42M in r1); Opus does not under any version.",
          "- The C3 prompt first described the weeks as numbers 700 to 712 while history.csv dates them; it was fixed "
          "after round 1 and C3 was rerun for every round-1 arm. The table keeps the latest run per arm, repetition and "
          "task; the earlier runs stay in results/runs.jsonl.",
          "- C3 passes only at or below the seasonal-naive MASE on the hidden 13 weeks (a strong bar on this seed); the "
          "MASE column shows how far each arm got.",
          "- One haiku-v2 session wrote its answers to out/answers.json instead of answers.json; they were graded as given.",
          "- Tool errors include auto-mode classifier refusals of compound shell commands, which every arm met.",
          "- The Q34 key (TimesFM3 needs accept_license=True) is the claim's wording; agents that read the source said "
          "the argument is optional and its default prompts for the licence, and lost the point.",
          "- For Opus the skill version barely changed cost (v1 1.36M tokens, v2 1.33M, v4 1.32M); v4 adds the C3 "
          "pass (v1 0.758 with Chronos-2 alone).",
          "- Round 5 (2026-11-30, after grill round 5): 16 new questions (batch K5) taken from the reviewers' hard "
          "items, with keys from the round-5 claims and records, and coding task C5 (fit, write a report an expert can "
          "use, check two later batches, one drifted). v5 is the skill at 3fe5b82 (before the K1-26 r3/r4 monitor "
          "change and the time-series pick rule); the v4 skill ran K5 and C5 only, as opus-v4-r5 and haiku-v4-r5. One "
          "repetition each.",
          "- K5: v5 scored 15.2 of 16 with Opus and with Haiku; v4 scored 3.5 (Opus) and 6.0 (Haiku), with 5 and 6 answers "
          "that contradicted the keys: v4 quoted its old wording (slope errors of 10 to 90 percent, unseen categories "
          "safe, MPS the same as CPU) or did not know (the range cap, one estimator and outliers, the monitor, the "
          "report). Opus v5's miss was Q46: the K1-08 size numbers sit in the untested section, and it said medium was "
          "not measured.",
          "- C5: every arm returned the right verdicts (the planted drift was strong). The v5 sessions used "
          "tools/report.py (pages of 180 to 200 KB with out-of-fold scores against baselines); v4 wrote pages of 8 to "
          "28 KB; Opus v4 spent $0.74 and 200 s on it against $0.27 and 57 s for Opus v5.",
          "- Opus v5 missed C3 (0.758 against the 0.566 bar): it picked Chronos-2 alone on its own validation origins "
          "by the lowest mean (0.308 against 0.342 with the lead), as examples/timeseries.py then did; Haiku v5 used "
          "chronos2_lead and passed (0.518). After the round the example and explore.md changed to a default fixed in "
          "advance that another candidate replaces only by a paired gain of more than 2 SE (K0-09 r8), the reviewers' "
          "finding 19.",
          "- Round 6 (2026-11-30, the round-5 deferred list): 14 new questions (batch K6) keyed to the round-6 records "
          "(placebo bands, per-line baselines, duplicates, the wrapper defaults, relational settings, the break, model size, "
          "gradients, multiplicity control) and coding task C6 (say up, down or none for three drivers; weather has no "
          "effect). v6 is the skill at 151f843 and ran every batch and task once; v5 ran K6 and C6 only. The first v5 K6 "
          "and C6 sessions got the skill one folder too deep (not installed) and are relabelled pilot; they were rerun.",
          "- K6: v6 scored 13.5 (Opus) and 12.5 (Haiku) of 14, v5 2.2 and 2.0 with 4 and 5 answers that contradicted the "
          "keys. v6's weakest item was Q63 (how a claim counts as verified): the multiplicity gate was described only in the "
          "harness, so SKILL.md now says it.",
          "- C6: every arm got all three directions right. v5 agents built their own nulls (Opus: a permutation refit; "
          "Haiku: bootstrap intervals); v6 used sign_check's placebo band and tabular.gradients.",
          "- Old items: v6 scored 33.0 (Opus) and 32.8 (Haiku) of 34 against 34.0 and 33.0 for v5, and 15.2 and 14.8 of "
          "16 on K5. Most of the drop is on questions whose keys predate round 6 (Q18 size, Q20 and Q47 relational, Q24 "
          "bands, Q46): v6 quoted the newer measurements and the graders gave half credit. The keys were not changed "
          "after the run. Q27 (Opus left out the offline grammar check) and Q38 (Haiku left out the validation step) "
          "are real misses.",
          "- Coding: v6 passed all six tasks with both models; Opus v6 passed C3 (0.519 against the 0.566 bar), which "
          "Opus v5 had failed by picking the lowest validation mean. Cost per full run (12 sessions): Opus v6 $3.53, "
          "Haiku v6 $0.18."]
    (HERE / "RESULTS-bench.md").write_text(tidy("\n".join(L) + "\n"))
    print("\n".join(L[:20]))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("setup")
    r = sub.add_parser("run")
    r.add_argument("--arm", required=True)
    r.add_argument("--model", required=True)
    r.add_argument("--skill", default=None)
    r.add_argument("--reps", type=int, default=1)
    r.add_argument("--first-rep", type=int, default=1, help="number of the first repetition (to add r2 later)")
    r.add_argument("--tasks", default="all")
    r.add_argument("--concurrency", type=int, default=6)
    r.add_argument("--gpu", type=int, default=2)
    r.add_argument("--budget", type=float, default=3.0)
    r.add_argument("--timeout", type=int, default=2400)
    s = sub.add_parser("score")
    s.add_argument("--rescore", action="store_true", help="append a fresh score for every run (the latest wins)")
    g = sub.add_parser("grade")
    g.add_argument("--graders", default="claude-opus-5-5,claude-sonnet-5-5")
    g.add_argument("--arms", default=None, help="grade only these arms' answers (comma-separated)")
    g.add_argument("--tasks", default=None, help="grade only these question batches (comma-separated, e.g. K5)")
    sub.add_parser("report")
    a = ap.parse_args()
    if not str(ROOT) or str(ROOT) == ".":
        raise SystemExit("set KUMO_BENCH_ROOT to a scratch directory outside the repository")
    {"setup": setup, "run": run, "score": score, "grade": grade, "report": report}[a.cmd](a)
