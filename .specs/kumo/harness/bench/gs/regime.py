"""The one place that knows which sessions ran after Sonnet's behaviour changed on 2026-12-02, and which Opus sessions
are the control reruns of the day after.

Sonnet sessions that ended after SONNET_SHIFT behaved differently from every earlier one on the same build: on v11,
unchanged, they wrote four times the output (5.0K to 20.7K output tokens a session, 7 to 13 tool calls, $0.20 to
$0.58). The last earlier Sonnet session ended at 13:01 UTC and the first later one started at 17:59 UTC. The later
transcripts carry a launch marker (an "atis-latch" record with a value) that no earlier Sonnet transcript has; Opus
transcripts have one throughout, and Opus sessions did not change. The prompt, the client version and the effort on
the wire are the same before and after; why Sonnet changed is not known. Such sessions are reported as arms of their
own, "<arm>-after", and never pooled with the earlier ones.

Opus on 2026-12-03: graded beside sessions of the day before, every Opus session of that day scored lower on "the
write-up agrees with its own numbers" (D6), on v15, on v16 and on v14 run again (0.6 against 1.4 for its first run, in
one packet). Tool calls and output volume did not change, and no marker tells the days apart. The arms first run that
day (v15, v16) keep their names. The two arms run again that day as controls (no skill, v14) are reported as
"<arm>-day2", so the earlier rows stay as they were.
"""
from __future__ import annotations

import json
from pathlib import Path

SONNET_SHIFT = "2026-12-02T17:00:00+00:00"
OPUS_DAY2 = "2026-12-03T12:00:00+00:00"
OPUS_CONTROLS = ("opus-none", "opus-v14")
RUNS = Path(__file__).resolve().parent / "results" / "runs.jsonl"


def arm_of(run: dict) -> str:
    """A run record's arm: "<arm>-after" for a Sonnet session that ended after the change, "<arm>-day2" for an Opus
    control rerun of 2026-12-03."""
    arm = run["arm"]
    if "sonnet" in str(run.get("model")) and str(run.get("time", "")) >= SONNET_SHIFT and not arm.endswith("-after"):
        return arm + "-after"
    if arm in OPUS_CONTROLS and str(run.get("time", "")) >= OPUS_DAY2:
        return arm + "-day2"
    return arm


def arm_by_session() -> dict:
    """session id -> arm, for records (scores, grades) that carry no model or time of their own."""
    out = {}
    for line in RUNS.read_text().splitlines():
        r = json.loads(line)
        if r.get("session_id"):
            out[r["session_id"]] = arm_of(r)
    return out
