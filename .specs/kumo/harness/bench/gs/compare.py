"""Is one arm better than another beyond the run-to-run noise?

    python compare.py <arm a> <arm b> [<arm a> <arm b> ...]      # pairs: the submitted forecast's hidden MASE
    python compare.py --kumo <arm a> <arm b> [...]               # pairs: the best Kumo forecast each session reported
    python compare.py --rubric <arm a> <arm b> [...]             # pairs: the graders' process and diagnosis totals
    python compare.py --rubric --item P7,D4 <arm a> <arm b>      # pairs: single rubric items
    python compare.py --rubric --set v14-v15 <arm a> <arm b>     # pairs, from the grades of one side-by-side set
    python compare.py --noise <arm> [<arm> ...]                  # the same task run twice by the same arm

An arm may be several pooled, joined by "+" (opus-v12+opus-v13+opus-v14). For a pair: the difference (a minus b) on
each task, each side's sessions on the task averaged first, then the mean over the four tasks and its standard error
(four tasks, so a wide one). Noise: the mean absolute difference between two repetitions of the same arm on the same
task.
"""
from __future__ import annotations

import json
import statistics as st
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from regime import RUNS, arm_by_session, arm_of  # noqa: E402,F401

P = [f"P{i}" for i in range(1, 10)]
D = [f"D{i}" for i in range(1, 7)]


def load(metric="final"):
    last, arms = {}, arm_by_session()          # a score record has no model or time: its arm comes from its run record
    for l in (HERE / "results" / "scores.jsonl").read_text().splitlines():
        r = json.loads(l)
        last[(arms.get(r["session_id"], r["arm"]), r["rep"], r["task"])] = r
    out = {}
    for (arm, rep, task), r in last.items():
        m = ((r.get("forecast") or {}).get(metric) or {}).get("mase")
        if m is not None:
            out.setdefault(arm, {}).setdefault(task, {})[rep] = m
    return out


def load_rubric(name=None):
    """key -> arm -> task -> rep -> score, for every item and for "P" and "D", the process and diagnosis totals.

    An item is the mean of its graders; a session's grade is from the first pass that graded it (the report's rule),
    or with `name` from the side-by-side set of that name (`gsbench.py grade --set`)."""
    who = {}
    for l in RUNS.read_text().splitlines():
        r = json.loads(l)
        if r.get("session_id") and r["arm"] != "pilot":
            who[r["session_id"]] = (arm_of(r), r["task"], r["rep"])
    marks = {}
    for l in (HERE / "results" / "grades.jsonl").read_text().splitlines():
        g = json.loads(l)
        if g.get("packet", 1) != 2 or (name and g.get("set") != name):   # gsbench.PACKET: packet 1 showed only the kept scripts
            continue
        for v in g["grades"].values():
            marks.setdefault(v["session_id"], {}).setdefault(g["grader"], v)
    out = {}
    for sid, by in marks.items():
        item = {k: [v[k]["score"] for v in by.values() if isinstance(v.get(k), dict) and "score" in v[k]] for k in P + D}
        if sid in who and all(item.values()):
            arm, task, rep = who[sid]
            score = {k: st.mean(v) for k, v in item.items()}
            score.update(P=sum(score[k] for k in P), D=sum(score[k] for k in D))
            for k, v in score.items():
                out.setdefault(k, {}).setdefault(arm, {}).setdefault(task, {})[rep] = v
    return out


def by_task(data, spec):
    """task -> the mean over the sessions of every arm in "a+b+c", and how many sessions that is."""
    v = {}
    for arm in spec.split("+"):
        for task, reps in data.get(arm, {}).items():
            v.setdefault(task, []).extend(reps.values())
    return {t: st.mean(x) for t, x in v.items()}, sum(len(x) for x in v.values())


def pair(data, a, b, fmt):
    """The cells of one comparison: a's mean, b's mean, the differences by task, their mean and standard error."""
    (ma, na), (mb, nb) = by_task(data, a), by_task(data, b)
    tasks = sorted(set(ma) & set(mb))
    if not tasks:
        return None
    d = [ma[t] - mb[t] for t in tasks]
    se = st.stdev(d) / len(d) ** 0.5 if len(d) > 1 else float("nan")
    f = fmt.replace("+", "")
    return [f"{st.mean(ma[t] for t in tasks):{f}}", f"{st.mean(mb[t] for t in tasks):{f}}", ", ".join(f"{x:{fmt}}" for x in d),
            f"{st.mean(d):{fmt}}", f"{se:{f}}", "yes" if abs(st.mean(d)) > 2 * se else "no", na, nb]


def main():
    args = sys.argv[1:]
    if args and args[0] == "--noise":
        data = load()
        print("| Arm | Tasks run twice | Mean absolute difference between the two runs | Largest |")
        print("| --- | --- | --- | --- |")
        for arm in args[1:]:
            d = [abs(v[1] - v[2]) for v in data.get(arm, {}).values() if 1 in v and 2 in v]
            if d:
                print(f"| {arm} | {len(d)} | {st.mean(d):.2f} | {max(d):.2f} |")
        return
    if args and args[0] == "--rubric":
        rest, opt = args[1:], {}
        while rest and rest[0] in ("--set", "--item"):
            opt[rest[0]], rest = rest[1], rest[2:]
        marks = load_rubric(opt.get("--set"))
        keys = opt["--item"].split(",") if "--item" in opt else ["P", "D"]
        label = {"P": "Process", "D": "Diagnosis"}
        print("| a | b | Sessions | " + " | ".join(f"{label.get(k, k)} a | {label.get(k, k)} b | a minus b, by task (G1 to G4) | Mean | "
                                                   "Standard error | Beyond 2" for k in keys) + " |")
        print("| --- | --- | --- | " + " | ".join("--- | --- | --- | --- | --- | ---" for _ in keys) + " |")
        for a, b in zip(rest[::2], rest[1::2]):
            cells = [pair(marks.get(k, {}), a, b, "+.1f") for k in keys]
            if all(cells):
                print(f"| {a} | {b} | {cells[0][6]} and {cells[0][7]} | " + " | ".join(" | ".join(c[:6]) for c in cells) + " |")
        return
    kumo = "--kumo" in args                      # the best Kumo forecast each session reported, not the one it shipped
    args = [a for a in args if a != "--kumo"]
    data = load("kumo" if kumo else "final")
    print("| a | b | Sessions | MASE a | MASE b | a minus b, by task (G1 to G4) | Mean | Standard error | Beyond 2 standard errors |")
    print("| --- | --- | --- | --- | --- | --- | --- | --- | --- |")
    for a, b in zip(args[::2], args[1::2]):
        p = pair(data, a, b, "+.2f")
        if p:
            print(f"| {a} | {b} | {p[6]} and {p[7]} | " + " | ".join(p[:6]) + " |")


if __name__ == "__main__":
    main()
