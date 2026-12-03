# Grill round 8: the skill on a real series, against seven criteria (2026-12-02 and 03, reviewed build 1601c10)

The question: does an Opus or Sonnet agent do better with the skill than without it on a real forecasting job?
Seven criteria: (1) the model it fits, (2) the steps it takes, (3) whether the process is protected, (4) the
context it spends, (5) how useful its diagnosis is, (6) how little of the skill it has to load, and whether it
searches or reads, (7) whether it checks its work against a standard that holds a minimum.

The job: Goldman Sachs' quarterly net revenues in FICC and Equities (their total), forecast 12 quarters ahead with
the actual market drivers of those quarters given, scored by MASE and MAPE over quarters 1-4, 5-8 and 9-12. MASE
here is the mean absolute error divided by the history's mean absolute four-quarter change, so 1.0 is the error of
repeating last year's quarter in the history.

Builds: **v7** is the reviewed build. **v8** is the first fixed build. **v9** to **v16** each add one small batch of
fixes found by running the build before it; v16 is what is committed.

Three things changed under the benchmark while it ran. Sonnet began to work differently part-way through the first
day, on the same build and prompt, so its sessions are reported in two groups, before and after, and never pooled.
The first grading showed the graders only the scripts a session kept, a fraction of what it ran, so every session
was graded again from every command it ran. And on the second day Opus was a looser analyst on every build and,
most of all, without the skill; two control reruns that day (no skill, and v14 again) separate the day from the
builds. All three are described under "What changed under the benchmark". Every number below is from after they
were handled, and a difference is given with its standard error over the four forecast origins (SE; four origins,
so a wide one).

## The answer by criterion

| # | Criterion | Reviewed build (v7) | After the fixes | Verdict |
| --- | --- | --- | --- | --- |
| 1 | A better model | Sonnet 1.08 with the skill, 1.09 without; Opus 1.00 and 0.96; simple forecasts 1.05 to 1.10 | Opus on v8 to v16 (40 sessions): 0.97 against 0.96 without (+0.01, SE 0.02). Sonnet before its change, v8 to v11 (20): 1.13 against 1.09 (+0.04, SE 0.14). Sonnet after it, v11 to v16 (32): 1.01 against 0.96 (+0.05, SE 0.09). The same arm run twice on the same task differs by 0.09 to 0.26. On the second day Opus without the skill scored 1.17 (+0.21 against its first day, SE 0.06) and the three Opus arms with the skill run that day 1.00 (-0.17 against it, SE 0.11) | **No.** The skill does not make the forecast better on this series, before or after the fixes, for either model. On the one day Opus was worse without it the skill's sessions were not, and that difference is still inside the noise. The model does: without any skill Sonnet was +0.13 behind Opus (SE 0.06), and Sonnet's own change moved its no-skill arm by -0.13 (SE 0.08) |
| 2 | Fewer steps | Tool calls 12 against 17 (Sonnet), 13 against 15 (Opus); Python runs 8.0 against 14.4 and 6.4 against 13.4 | v16: Opus 7 tool calls and 4.0 Python runs. Sonnet before its change (v11): 7 and 3.5. Sonnet after it (v16): 13 and 6.8 against 18 and 15.2 without, with 2.5 tracebacks a session against 3.2 | **Yes**, in every comparison, and more after the fixes |
| 3 | Process protected | No session ran Kumo Forecast on a history padded to its 512-row minimum (0 of 16; without the skill 16 of 20 did). But 9 of 16 overrode the range guard, 4 wrote the post-fit report and 1 ran a sign check. Graders' process total (of 18): Opus 16.6 against 16.6; Sonnet 14.6 against 15.7 (-1.1, SE 0.4) | v8 and later, 92 sessions: none on a padded history, every one a rolling-origin backtest through the tool with the simple forecasts on the same origins, a driver placebo in 88. Process total: Opus 16.9 against 16.6 (+0.4, SE 0.3); Sonnet before 15.5 against 15.7 (-0.2, SE 0.3); after 16.3 against 16.0 (+0.3, SE 0.4). On the second day, graded in one packet: Opus without the skill 14.8 (it chose its blend on the origins whose scores it reported, P6 0.6); on v16 17.9 (+3.1, SE 0.7), on v14 again 17.1 (+2.4, SE 0.6) | **In the named hazards, yes. In the graders' process total, no difference while the model was careful on its own, and +2.4 to +3.1 on the day it was not** (one day, four sessions without the skill). Both models usually run an out-of-time backtest with baselines without the skill (items P1 to P5 are 2.0 in nearly every arm), so the total has little room. What a tool computes gets done, on a bad day too; what is prose gets skipped |
| 4 | Lower context cost | Tokens 556K against 716K (Sonnet), 695K against 883K (Opus); $0.33 against $0.37, $1.07 against $1.14 | Against no skill. Opus on v16: 312K tokens (65% lower) and $0.49 (57% lower); against the no-skill run of its own day 75% and 55%. Sonnet before its change, on v11: 255K (64% lower) and $0.20 (46%). Sonnet after it, on v16: 835K (35%) and $0.59 (19%) | **Yes**, and more after the fixes: v7 cut tokens by 22% and 21% |
| 5 | A more useful diagnosis | Diagnosis total (of 12): Opus 10.1 against 9.6 (+0.5, SE 0.7); Sonnet 7.1 against 5.9 (+1.1, SE 0.7) | Opus: v8 11.0 (+1.4, SE 0.5); v12 to v14 11.5 (+1.9, SE 0.3), from drivers shown by a test (D2 1.4 to 1.9) and a band whose coverage was checked (D4 1.1 to 1.9). On the second day, when Opus's write-ups were looser on every build, graded in one packet: v16 9.9 and v14 again 9.8 against 7.6 without the skill (+2.2, SE 0.3, and +2.1, SE 0.9). Sonnet before its change: v8 6.6 (+0.6, SE 0.5), v11 7.6 (+1.7, SE 1.3). Sonnet after it: 10.8 without the skill, 10.0 on v11, 11.1 on v12 and later (+0.4, SE 0.2) | **Yes for Opus, on both days. For Sonnet a small gain, and only once the band is checked (v12).** Sonnet's own change added far more (+4.8, SE 0.8) than the skill does |
| 6 | Less skill text; searched, not read | Pages total 83,302 characters. Opus pulled 71K characters of skill text per session (33K read, 38K returned by searches) and read 11 different files whole across its 8 sessions; Sonnet 38K (27K and 11K) | Pages 100,234 characters (+20%). From v8 every session reads the same three files whole (SKILL.md, the series page, its example: 26.5K characters) and searches little. v16: Opus 50K per session (48K read, 2K searched), Sonnet 47K (35K and 12K); Sonnet before its change, on v11, 32K with nothing searched | **No.** The skill grew, and agents read rather than search. What fell is what a session opens: three files, where Opus opened up to eleven |
| 7 | Checks against a standard, with a minimum held | No rule said when a Kumo forecast may replace a simple one. "A stated standard, followed" (P7, of 2): Sonnet 0.6, Opus 0.8; without the skill 0.6 and 0.6 | v8, graded beside the no-skill sessions: Sonnet 1.5 (+0.9, SE 0.2), Opus 1.9 (+1.3, SE 0.1). After its change Sonnet followed the rule without stating it: 0.6 on v11 to v13 against 0.5 without. From v15 every verdict line states its bar with the number: 19 of the 20 write-ups on v15 and v16 name it (11 of 12 and 8 of 8), against 6 of 12 on v14. Graded beside v14, v15 scored 1.5 against 0.7 for Sonnet (+0.8, SE 0.4) and 1.8 against 1.5 for Opus (+0.2, SE 0.5). The standard itself needed a repair: its standard error read too small when the backtest origins were closer than a season (K1-52; fixed in v16). The minimum is not held by the default rule: of the 58 sessions that shipped the rule's average, 22 scored worse on the hidden quarters than the average's simple partner alone, 11 of them by more than 0.1 MASE. A shipped forecast no worse than all four simple forecasts of the key: Opus 22 of 40 on the fixed builds against 6 of 8 without the skill (on the second day 6 of the 12 sessions with the skill against 0 of 4 without); Sonnet 3 of 20 against 1 of 8 before its change and 15 of 32 against 3 of 4 after it | **A standard, yes. An ensured minimum, only with `forecast("gate")`**, which ships the simple forecast unless a model wins by 2 standard errors and gives up the average's gain |

## What changed under the benchmark

**Sonnet changed during the day.** On the same build (v11), with the same prompt, client version (2.1.334) and
effort setting, a Sonnet session wrote 5.0K output tokens in
7 tool calls for $0.20 in the first part of the day and
20.7K in 13 for
$0.58 later. The last session of the first kind ended at 13:01 UTC and the first of
the second kind started at 17:59 UTC. Transcripts of the second kind carry a launch marker that no earlier Sonnet
transcript has; Opus transcripts carry one all day, and Opus sessions did not change that day. Why Sonnet changed is not
known. Without the skill the change is larger than anything the skill does: diagnosis 5.9 to
10.8 of 12, MASE 1.09 to 0.96, tokens
716K to 1279K, wall time
2.7 to 19.3 minutes a session.
Handling: `bench/gs/regime.py` reports every Sonnet session that ended after 17:00 UTC as an arm of its own
(`<arm>-after`); the no-skill arm and v11 were run again after the change, so each group has its own baseline and v11
is the same-build control; the two groups are never pooled. Each later round ran the build before it again as its
control: v14 beside v15, and v15 beside v16 half a day later (a usage limit stopped the first attempt at v16; those
12 empty records are in `results/runs.jsonl` and are not read). The second v15 run carries the same launch marker as the first and wrote the same volume of output (21.5K output
tokens a session against 19.1K); it scored 1.05 on the hidden quarters against 0.96 the evening before, inside
the 0.09 to 0.26 by which one arm run twice differs. The v16 sessions are read beside all eight.

**Opus was a looser analyst on the second day.** Every Opus session run on 3 December scored lower on "the write-up
agrees with its own numbers" (D6) than any Opus arm of the day before: 0.5 on v15 and
0.8 on v16, against 1.4 to 1.9 for the nine arms of 2 December. v15 was the first build run that
day, so the build and the day were confounded. Two controls were run that day and graded in one packet per task
with the sessions of the day before (table under "The later builds"). v14 again: D6 0.6 against
1.5 for its first run (-0.9, SE 0.2), diagnosis 9.8 against 11.2,
process unchanged (17.1 and 16.9). So the drop came with the day, not with a build.
No skill again: diagnosis 7.6 against 9.8 (-2.1, SE 0.9), process 14.8 against
16.5 (-1.8, SE 0.8), hidden MASE 1.17 against 0.96 (+0.21, SE 0.06),
with more work, not less (23 tool calls against 15). With the skill
nothing countable moved: v14's two runs made 8 and 8 tool calls and wrote
7.4K and 6.8K output tokens a session, and the transcripts carry the same marker. Why Opus differed that day is not known, and nothing says which day is the usual one.
Handling: `bench/gs/regime.py` reports the two controls as `opus-none-day2` and `opus-v14-day2`, and no pooled row
includes them; the Opus builds first run that day (v15, v16) are compared on the rubric with that day's controls.

**The graders could not see most of the work.** The first grading gave each grader a session's deliverables and
the scripts it kept in its workspace. Most sessions run their Python inline and keep little: of the 64 sessions
graded that way 10 kept no script at all and were marked "cannot be verified" (Opus sessions that kept none scored
12.1 on process, those that kept one 16.8), and in every arm the kept scripts were a fraction of what ran (Sonnet on
v8: 1.0K characters kept, 8.3K run). In 8 of the 64 a kept script also named its arm through the workspace path.
The fix: the packet now holds every command the session ran and every file it wrote, in order, from its transcript
(`results/commands.jsonl`), with the workspace path replaced; no packet names an arm. Every session was graded
again. The first grades stay in `results/grades.jsonl` and are not read.
What it changed: the graders agree on 88% of item scores (1,796 of 2,040), against 80% before. The process gain
the first grading gave Opus with the skill (14.4 without, 16.4 on v7) was the artefact: it is
16.6 and 16.6. The diagnosis totals moved less (Sonnet 6.6, 7.8 and 7.8 for no skill, v7 and
v8 became 5.9, 7.1 and 6.6; Opus 9.6, 10.8 and 11.4 became
9.6, 10.1 and 11.0).

## What was run

| Evidence | Where | Size |
| --- | --- | --- |
| The series: 111 fiscal quarters (1999Q1 to 2026Q3) from 81 Forms 10-Q and 27 Forms 10-K, each transcribed twice by Haiku readers that never saw each other's output (734 values, no disagreement), the quarters checked against the printed six and nine months, and 22 market drivers from FRED and Yahoo Finance over each fiscal quarter's own window | `harness/bench/gs/` (README.md there); nothing of it is committed | 108 filings, 12 daily series |
| Benchmark: headless Claude Code sessions in empty workspaces, the next 12 quarters hidden, four origins (2012Q4, 2015Q4, 2019Q4, 2023Q3) | `bench/gs/gsbench.py`, `RESULTS-gs.md` | 136 sessions: 48 on six arms (Opus 5.5 and Sonnet 5.5; no skill, v7, v8; two repetitions); four each for Opus on v9 to v16 and Sonnet on v9 to v11; after Sonnet's change four each without the skill and on v11 to v16, with v14 and v15 twice; and on the second day two Opus controls, four sessions each (no skill, v14 again) |
| Two graders (Opus 5.5, Sonnet 5.5) on a 15-item process and diagnosis rubric, from each session's deliverables, kept scripts and every command it ran, under anonymous ids | `gsbench.py grade` | every session, 3 to 9 to a packet; 88% of item scores the same |
| Arms against the run-to-run noise, for accuracy and for the rubric; what each session shipped against its simple partner | `bench/gs/compare.py`, `floor.py`, `origins.py` | pairs and pooled groups over the four origins |
| The skill's own recipes on the series over 16 rolling origins | `bench/gs/reference.py`, registered as K1-45 | 8 arms |
| Eight experiments with pass rules | `kb/experiments/K1-45.yaml` to `K1-52.yaml` | table below |
| The skill's post-fit report on the series | `bench/gs/report_probe.py` | 3 reports |
| Three cold reviewers (Sonnet): the tools' code, process protection, and then the new code | triage below | 14 probes, 9 defects in the new code |
| The skill's size and how its own search instruction serves it | `harness/footprint.py` | 13 pages |

## The benchmark: six arms, two repetitions

Means over four origins and two repetitions, all run before Sonnet's change. Process is of 18 points, diagnosis of
12, each the mean of the two graders. "Padded" counts sessions that ran Kumo Forecast on 56 to 99 quarters padded
to its 512-row minimum.

| Arm | Submitted MASE | Best Kumo forecast | Tool calls | Python runs | Agent tokens | Cost $ | Skill text pulled | Padded | Guard overrides | Process | Diagnosis |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Sonnet, no skill | 1.09 | 1.09 | 17 | 14.4 | 716K | 0.37 | 0 (33K of package source) | 5 of 8 | | 15.7 | 5.9 |
| Sonnet + v7 | 1.08 | 1.15 | 12 | 8.0 | 556K | 0.33 | 38K | 0 | 6 of 8 | 14.6 | 7.1 |
| Sonnet + v8 | 1.14 | 1.30 | 9 | 5.1 | 352K | 0.22 | 32K | 0 | 0 | 15.2 | 6.6 |
| Opus, no skill | 0.96 | 0.93 | 15 | 13.4 | 883K | 1.14 | 0 (68K of package source) | 7 of 8 | | 16.6 | 9.6 |
| Opus + v7 | 1.00 | 1.00 | 13 | 6.4 | 695K | 1.07 | 71K | 0 | 3 of 8 | 16.6 | 10.1 |
| Opus + v8 | 0.92 | 0.85 | 11 | 6.1 | 564K | 0.85 | 54K | 0 | 0 | 16.7 | 11.0 |
| Simple forecasts | 1.05 to 1.10 | | | | | | | | | | |

By origin the submitted forecasts scored 0.43 to 0.68 (2012Q4), 0.32 to 0.67 (2015Q4), 1.55 to 1.87 (2019Q4, the
2020 to 2022 jump) and 1.21 to 1.75 (2023Q3); every arm was worst at quarters 9 to 12 (1.40 to 1.73).

Rubric items that moved (0 to 2). The last two columns are v8 minus no skill with its standard error, graded in the
same packets (`compare.py --rubric --item`):

| Item | Sonnet none | Sonnet v7 | Sonnet v8 | Opus none | Opus v7 | Opus v8 | Sonnet, v8 minus none | Opus, v8 minus none |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| P6 the pick is separated from the reported score | 1.6 | 0.5 | 0.5 | 2.0 | 2.0 | 1.5 | -1.1 (0.2) | -0.5 (0.3) |
| P7 a stated standard, followed | 0.6 | 0.6 | 1.5 | 0.6 | 0.8 | 1.9 | +0.9 (0.2) | +1.3 (0.1) |
| P8 data traps handled (segment bases, the negative quarter) | 1.6 | 1.6 | 1.4 | 2.0 | 1.9 | 1.6 | -0.2 (0.4) | -0.4 (0.2) |
| D1 expected error by horizon | 2.0 | 1.9 | 1.1 | 2.0 | 2.0 | 2.0 | -0.9 (0.1) | +0.0 (0.0) |
| D2 drivers shown by a test on the model | 0.8 | 1.1 | 1.4 | 1.4 | 1.8 | 2.0 | +0.7 (0.2) | +0.6 (0.1) |
| D4 a band whose coverage was checked | 0.6 | 1.1 | 1.1 | 1.1 | 1.2 | 1.6 | +0.5 (0.3) | +0.6 (0.2) |
| D6 the write-up agrees with its own numbers | 0.2 | 0.2 | 0.4 | 1.4 | 1.4 | 1.6 | +0.2 (0.2) | +0.2 (0.2) |

## The later builds

One repetition each, four sessions per row. Opus on v9 to v14 and Sonnet on v9 to v11 were graded together, one
packet per task; v15 was graded beside v14, v16 beside v15, and the second day's Opus controls beside the first day's sessions (the last three tables of this section). The first row of each table repeats v8
from the table above, graded in other company, for the steps and the accuracy only.

Opus:

| Build | What it added | MASE | Tool calls | Tokens | Cost $ | Tool source read whole | P6 | P7 | P8 | D4 | Process | Diagnosis |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| v8 (8 sessions) | the series tool, page and example; the range guard in SDs (findings 3, 4, 16) | 0.92 | 11 | 564K | 0.85 | 7 of 8 | 1.5 | 1.9 | 1.6 | 1.6 | 16.7 | 11.0 |
| v9 | three frictions the v8 sessions hit (20) | 1.03 | 10 | 433K | 0.80 | 4 of 4 | 1.6 | 1.0 | 1.8 | 1.2 | 15.9 | 10.4 |
| v10 | K1-50's sentence; "this page and the example are the whole interface" (21, 25) | 0.94 | 10 | 573K | 0.81 | 1 of 4 | 1.9 | 1.5 | 1.8 | 1.0 | 17.1 | 10.5 |
| v11 | the average's own score; the score without the pick (22, 23) | 0.92 | 8 | 401K | 0.72 | 0 | 2.0 | 1.6 | 1.8 | 1.0 | 17.4 | 10.6 |
| v12 | the band's coverage check; a line for under 6 origins; K1-51's paragraph (24, 26) | 1.10 | 9 | 481K | 0.74 | 0 | 2.0 | 1.4 | 1.9 | 1.8 | 17.2 | 11.4 |
| v13 | v12 without K1-51's paragraph (26) | 0.81 | 9 | 503K | 0.74 | 0 | 1.9 | 1.2 | 1.8 | 2.0 | 16.9 | 11.5 |
| v14 | a model of your own inside the backtest: `allow=S.BACKTEST_RANGE` (29) | 1.04 | 8 | 335K | 0.60 | 0 | 2.0 | 1.4 | 1.9 | 2.0 | 17.2 | 11.5 |
| v15 | every verdict states its bar; a blend of your own is a candidate, not a step after (31) | 1.09 | 8 | 351K | 0.52 | 0 | 1.8 | 1.8 | 1.2 | 1.6 | 16.8 | 9.8 |
| v16 | the bar's standard error counts origins closer than a season for the share they add; the unquantified warning is gone (35) | 0.94 | 7 | 312K | 0.49 | 0 | 1.9 | 1.9 | 1.6 | 1.8 | 17.4 | 9.5 |

Sonnet before its change:

| Build | MASE | Tool calls | Tokens | Cost $ | P6 | P7 | P8 | D1 | D4 | Process | Diagnosis |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| v8 (8 sessions) | 1.14 | 9 | 352K | 0.22 | 0.5 | 1.5 | 1.4 | 1.1 | 1.1 | 15.2 | 6.6 |
| v9 | 1.14 | 8 | 289K | 0.20 | 0.5 | 1.9 | 1.4 | 1.0 | 1.1 | 15.2 | 7.0 |
| v10 | 1.06 | 7 | 269K | 0.20 | 0.9 | 1.6 | 1.5 | 1.0 | 0.9 | 15.5 | 6.6 |
| v11 | 1.17 | 7 | 255K | 0.20 | 1.6 | 1.6 | 1.1 | 2.0 | 1.0 | 16.4 | 7.6 |

Sonnet after its change (no skill and v11 to v14 graded together, one packet per task; the second run of v14, both
runs of v15 and v16 in the side-by-side packets):

| Arm | Sessions | MASE | Tool calls | Tracebacks | Tokens | Output tokens | Cost $ | Range-guard errors met | Hand-written `allow=` (sessions) | P7 | P8 | D4 | Process | Diagnosis |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| no skill | 4 | 0.96 | 18 | 3.2 | 1279K | 26.1K | 0.73 | | | 0.5 | 1.5 | 1.0 | 16.0 | 10.8 |
| v11 | 4 | 1.16 | 13 | 1.2 | 840K | 20.7K | 0.58 | feature_range 2, forecast_history 1 | 4 | 0.8 | 1.5 | 1.0 | 16.2 | 10.0 |
| v12 | 4 | 0.93 | 14 | 1.5 | 893K | 19.8K | 0.58 | feature_range 2, forecast_history 1 | 4 | 0.5 | 1.4 | 1.5 | 15.6 | 10.4 |
| v13 | 4 | 0.99 | 13 | 1.5 | 822K | 20.9K | 0.58 | feature_range 3 | 4 | 0.6 | 1.5 | 2.0 | 15.9 | 11.6 |
| v14 | 8 | 1.05 | 13 | 1.0 | 845K | 21.2K | 0.60 | forecast_history 2 | 2 | 0.8 | 1.4 | 1.8 | 15.9 | 11.3 |
| v15 | 8 | 1.01 | 13 | 1.4 | 830K | 20.3K | 0.58 | none | 2 | 1.3 | 1.6 | 1.6 | 16.9 | 11.2 |
| v16 | 4 | 0.86 | 13 | 2.5 | 835K | 20.9K | 0.59 | none | 0 | 1.1 | 1.9 | 1.4 | 17.0 | 10.8 |

v14 and v15 graded side by side (the same two graders, one packet per task holding both builds for both models;
the v14 sessions graded a second time). Differences are v15 minus v14 with their standard errors:

| Arm | Sessions | P6 | P7 | P8 | Process | D2 | D4 | D6 | Diagnosis |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Opus + v14 | 4 | 2.0 | 1.5 | 1.4 | 16.9 | 1.9 | 2.0 | 1.4 | 10.9 |
| Opus + v15 | 4 | 1.8 | 1.8 | 1.2 | 16.8 | 1.8 | 1.6 | 0.6 | 9.8 |
| Opus, v15 minus v14 | | | +0.2 (0.5) | | -0.1 (0.7) | | | -0.8 (0.2) | -1.1 (1.0) |
| Sonnet + v14 | 8 | 1.9 | 0.7 | 1.6 | 15.9 | 1.9 | 1.8 | 1.7 | 11.3 |
| Sonnet + v15 | 4 | 2.0 | 1.5 | 1.6 | 17.1 | 2.0 | 1.5 | 1.6 | 11.0 |
| Sonnet, v15 minus v14 | | | +0.8 (0.4) | | +1.2 (0.8) | | | -0.1 (0.2) | -0.3 (0.3) |

Reading it. v15 did what it was built for: the bar is written down in all 8 sessions of its first run (6 of 12 on
v14), and P7 rose for Sonnet beyond its standard error. A second thing its first run seemed to show did not hold: a
mix of the session's own shipped in 1 of those 8 sessions (5 of 12 on v14), but in 3 of the 4 Sonnet sessions of the
second run, so 4 of 12 on v15. Sonnet passes its own blends to the tool in `extra=` on every build from v14 and
still ships a mix of its own about half the time (v16: 2 of 4). It did
not move accuracy (Opus +0.05 against v14, SE 0.09; Sonnet
-0.05, SE 0.05). Two things went the other way
for Opus. Two of its four sessions shipped a simple forecast alone, one by the rule's drop branch on origins half a
season apart (finding 35) and one by choosing the gate from the score without the pick, and both lost to the
session's own Kumo forecast on the hidden quarters (1.85 against 0.98, and 0.57 against 0.45). And its write-ups
agreed less with their own numbers (D6 0.6 against 1.4, lower on all
four tasks): finding 37, which the controls below put down to the day and not to the build.

The 8 v14 sessions graded a second time scored 16.4 on process and 11.2 on diagnosis here, against 16.6 and 11.5 in
their first packets, and a grader repeated its own item score on 217 of 240 items (90%). A packet's company moves a
total by a few tenths.

v15 and v16 graded side by side (both runs of v15 for Sonnet; the first v15 sessions graded a second time).
Differences are v16 minus v15:

| Arm | Sessions | P6 | P7 | P8 | Process | D2 | D4 | D6 | Diagnosis |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Opus + v15 | 4 | 1.9 | 1.9 | 1.2 | 17.0 | 1.8 | 1.9 | 0.5 | 9.9 |
| Opus + v16 | 4 | 1.9 | 1.9 | 1.6 | 17.4 | 1.4 | 1.8 | 0.8 | 9.5 |
| Opus, v16 minus v15 | | | +0.0 (0.2) | | +0.4 (0.4) | | | +0.2 (0.2) | -0.4 (0.5) |
| Sonnet + v15 | 8 | 2.0 | 1.3 | 1.7 | 16.9 | 2.0 | 1.6 | 1.7 | 11.2 |
| Sonnet + v16 | 4 | 2.0 | 1.1 | 1.9 | 17.0 | 1.8 | 1.4 | 1.8 | 10.8 |
| Sonnet, v16 minus v15 | | | -0.2 (0.5) | | +0.1 (0.5) | | | +0.1 (0.1) | -0.4 (0.5) |

Reading it. v16 is level with v15 on everything graded: process +0.4 (SE 0.4) for Opus and
+0.1 (SE 0.5) for Sonnet, diagnosis -0.4 (SE 0.5) and
-0.4 (SE 0.5), accuracy -0.15 (SE 0.21) and
-0.14 (SE 0.10). A repair to a branch that rarely
fires should show nothing else. What it changed is in the write-ups: 7 of the 8 v16 sessions put origins closer
than a season at some point, and each of the seven gives the count the bar used ("counted as 8.5 independent
origins"); no verdict shipped or dropped a model alone. Sonnet's P7 stays where v15 left it: it states the bar and,
in 3 of its 4 v16 sessions, the graders found the shipped blend chosen by preference and not by the rule. The 8 v15 sessions graded here a second time scored 17.1 and
10.4 against 16.9 and 10.4 in their first packets (the same grader the same score on 228 of 240 items, 95%).

Opus's D6 is low on both builds in that table. Two controls run the same day place it ("What changed under the
benchmark"; finding 37). The second day's Opus sessions beside the first day's, one packet per task; differences
with their standard errors in brackets:

| Arm | Day | Sessions | Hidden MASE | P6 | P7 | P8 | Process | D2 | D4 | D6 | Diagnosis |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Opus, no skill | 2 Dec | 8 | 0.96 | 2.0 | 0.5 | 2.0 | 16.5 | 1.4 | 1.1 | 1.6 | 9.8 |
| Opus, no skill | 3 Dec | 4 | 1.17 | 0.6 | 0.6 | 1.5 | 14.8 | 1.2 | 0.6 | 0.5 | 7.6 |
| Opus + v14 | 2 Dec | 4 | 1.04 | 2.0 | 1.2 | 1.6 | 16.9 | 1.9 | 2.0 | 1.5 | 11.2 |
| Opus + v14 | 3 Dec | 4 | 0.98 | 1.9 | 2.0 | 1.2 | 17.1 | 2.0 | 1.8 | 0.6 | 9.8 |
| Opus + v16 | 3 Dec | 4 | 0.94 | 2.0 | 2.0 | 1.9 | 17.9 | 1.6 | 1.8 | 0.8 | 9.9 |
| No skill, 3 Dec minus 2 Dec | | | +0.21 (0.06) | -1.4 (0.5) | +0.1 (0.1) | -0.5 (0.3) | -1.8 (0.8) | -0.1 (0.5) | -0.5 (0.2) | -1.1 (0.2) | -2.1 (0.9) |
| v14, 3 Dec minus 2 Dec | | | -0.06 (0.14) | -0.1 (0.1) | +0.8 (0.3) | -0.4 (0.2) | +0.2 (0.3) | +0.1 (0.1) | -0.2 (0.2) | -0.9 (0.2) | -1.5 (0.5) |
| 3 Dec: v16 minus no skill | | | -0.24 (0.16) | +1.4 (0.5) | +1.4 (0.1) | +0.4 (0.2) | +3.1 (0.7) | +0.4 (0.4) | +1.1 (0.2) | +0.2 (0.1) | +2.2 (0.3) |
| 3 Dec: v14 minus no skill | | | -0.19 (0.17) | +1.2 (0.4) | +1.4 (0.1) | -0.2 (0.2) | +2.4 (0.6) | +0.8 (0.5) | +1.1 (0.2) | +0.1 (0.1) | +2.1 (0.9) |

Without the skill Opus was a different analyst on the second day. It chose its blend on the origins whose scores
it reported and gave no caveat (P6), quoted the model's own band without checking it (D4), and its forecast
scored +0.21 MASE against its first day (SE 0.06). With the skill only the write-up's care fell (D6).
What the tool computes did not move: the score without the pick (P6), the stated bar (P7), the band's checked
coverage (D4). So that day the skill's sessions were ahead on process and diagnosis by more than 2 standard errors
on both builds; on accuracy the pooled difference was -0.17 MASE (SE 0.11), inside the noise.
It is one day and four sessions without the skill: one observation of what the tool holds when the model does
not, not a rate.

## Findings on the reviewed build

| # | Criterion | Finding | Evidence | Disposition |
| --- | --- | --- | --- | --- |
| 1 | 1 | The skill did not make the forecast better | The benchmark table; no skill arm differs from its no-skill arm beyond 2 standard errors (`bench/gs/compare.py`) | Not fixable by text: on this series no Kumo model beats a trailing mean beyond noise (finding 2). The skill now says so and ships by a rule |
| 2 | 1 | The route named one recipe (Kumo Tabular on the change since the origin) from a synthetic trending series; on the real series it is the worst Kumo arm | K1-45, 16 origins: change 1.19, level 0.98, Chronos-2 with the driver paths 0.92, last season 1.01, mean of 8 quarters 0.99; all five route claims came out mixed | The claim is scoped to its series; `tools/series.py` scores every candidate instead of naming one |
| 3 | 2 | No tool or example for the series route: every session hand-wrote the rolling-origin backtest, the baselines and the scores by horizon | 8.0 and 6.4 Python runs per skill session | `tools/series.py`, `reference/series.md`, `examples/series_scenario.py` |
| 4 | 2, 3 | The range guard stopped most real one-row forecasts for harmless excesses, so agents overrode it | 44% (5 drivers) to 99% (20 drivers) of 180 forecasts stopped, 65 to 77% of them under 1 SD past the range, where the skill's own K1-23 keeps 97% of an effect; 11 GuardErrors, `allow=` in 9 of 16 sessions | Fixed: distance in SDs (any row more than 1 SD past in a small query, over 1% of a large one). v8: 0 errors, 0 overrides |
| 5 | 3 | `report.write(fit, ...)` on rows in time order used shuffled folds and said nothing | Same fit at one origin: MAE 641, "won 5 of 5 folds", top driver the federal funds rate; with `time=`: 1,494, no clear win, top driver VIX | The report now says when rows look time-ordered and what was measured there (finding 18). It does not refuse. Seen working in a session (finding 32) |
| 6 | 3 | With `time=` the report's effects, importance and stability came from the first fold, a model fitted on the oldest fifth of the rows | Cold review probe; `report.py` kept fold 0 | Fixed: the latest fold |
| 7 | 3 | "Checks for every run" were prose | Of 16 skill sessions 12 wrote no report and 15 ran no sign check | Partly: the series tool computes the scores, the verdict and the driver placebos itself (a placebo in 16 of 16 v8 sessions). The report is still prose: 0 of 16 v8 sessions wrote it |
| 8 | 3 | The Chronos-2 wrapper ignored a future path without its history, ignored `horizon` beside `x_future`, and never matched column names | Cold review probes | Fixed: each raises; frames are matched by name |
| 9 | 3 | The layout's "last year's change" column is the future for a horizon beyond one season | `explore.md:81` translated to quarters with a horizon over 4 | Fixed in the text; the tool builds its own lags |
| 10 | 3 | The guard override log followed the working directory | PermissionError in a read-only folder; a stray log in the repository root | Fixed |
| 11 | 3 | For the skill: it kept agents off a model that cannot run here | Kumo Forecast on a padded history in 16 of 20 sessions without the skill (Sonnet 5 of 8, Opus 7 of 8, Sonnet after its change 4 of 4), 0 of 108 with any build | Kept |
| 12 | 4, 6 | Agents read pages, they do not search | Opus read 11 different files whole across its 8 sessions (71K characters pulled per session from an 83K skill); the route table's column is headed "Read"; the series steps were 9 lines of a 14.7K page | One page and one example for this route. The wider route table is unchanged (left for later, item 5) |
| 13 | 6 | The skill's own search instruction cut lines at 300 characters | 80 lines cut, 47 of them before the claim tag, where `=refuted` or `=mixed` reverses the line | Fixed: no cut; `lint.py` holds every line under 640 characters |
| 14 | 4 | For the skill: it saved steps and tokens | The benchmark table | Kept |
| 15 | 5 | Neither report served a series forecast: no MAPE anywhere in the skill, no error by horizon in the tabular report, no naive or trailing-mean baseline, and "nothing flagged" when Chronos-2 with drivers scored 0.72 against 0.60 without them | `bench/gs/report_probe.py` | The series summary: MASE, MAPE and wMAPE by horizon block, the weakest origin, computed next steps, driver placebos; the forecast report names every simple forecast it is not shown to beat |
| 16 | 7 | No rule said when a Kumo forecast may replace a simple one | None in the skill; each session invented one | K1-46 (22 origins): the strict 2-standard-error gate never shipped a model (0.82, exactly the simple forecast); averaging the two when neither wins scored 0.73 (worst origin +0.19); the old recipe with no check 0.84 (worst +1.06). K1-47: where the model truly wins, the gate ships it on 10 of 10 seeds. The tool ships by the averaging rule, as written down before K1-46 ran |
| 17 | all | Every series claim rested on synthetic generators | K1-45 reversed the ranking on the first real series | One real series so far |

## What the fixes got wrong

Each of these was found by running the fix, not by reading it.

| # | What | Evidence | Disposition |
| --- | --- | --- | --- |
| 18 | My reading that shuffled folds are optimistic on rows in time order was wrong on average | K1-48 (synthetic, 10 seeds) and K1-49 (the real table, 16 origins): shuffled folds read 1.06 and 0.99 times the error of the next 12 periods (0.27 to 2.15 by origin), time-ordered folds 1.29 and 1.98 times. But with shuffled folds the report claimed a win over its best baseline at 16 of 16 origins (time-ordered: 2) and named a slow column as the top driver at 10 of 16 (time-ordered: 0) | By the rule written in K1-49: the report notes time order, does not refuse; "recent" folds were not adopted (mixed) |
| 19 | Nine defects in the new code | A cold reviewer: a forecast with a missing step scored as complete; driver names that collided with the layouts' own columns; a driver "test" when the path could not move; an unchecked `time_folds`; fixed texts; unvalidated origins, labels, rule and constant series; a non-JSON `to_dict` | All fixed, each with a test |
| 20 | Three frictions in the first sessions on v8 | One negative quarter hid every MAPE; an integer driver column crashed the driver shock; `period=` for the history alone was refused | Fixed in v9: tracebacks per session 1.4 to 0.0 (Opus) and 1.4 to 0.2 (Sonnet) |
| 21 | The averaging rule's worst case did not hold in agents' hands | K1-50: of 24 sessions on v8 and v9, 19 shipped the average; it was 0.05 better than its simple partner on average, more than 0.1 worse in 3, 0.44 worse at the worst (K1-46 had 0.19). With every later session: Opus on v8 to v16 shipped the average in 27 of 40, 0.09 better than its partner on average, worse in 6, by more than 0.1 in 2 (largest 0.24); Sonnet before its change in 16 of 20, no better on average, worse in 9, by more than 0.1 in 6 (largest 0.44); Sonnet after it in 15 of 32, 0.03 better, worse in 7, by more than 0.1 in 3 (largest 0.21). Eight sessions shipped a simple forecast alone: better on the hidden quarters than the session's own Kumo forecast in 4, worse in 4 | The page and SKILL.md state it and name `forecast("gate")`; the default is unchanged because the mean still favours the average for Opus. Which default to ship is the open decision (left for later, item 1) |
| 22 | The average that shipped had no score of its own, and the expected error quoted was the simple forecast's | Graders: "the submitted blend was never scored" in 8 of 8 Sonnet v8 sessions; D1 1.1 against 2.0 without the skill | v11: a score row for the average, its own weakest origin, its own expected error. Same packets: D1 1.0 (v10) to 2.0 (v11) for Sonnet |
| 23 | The pick was made on the origins whose scores were reported, with no caveat | P6 0.5 and 0.5 for Sonnet with the skill against 1.6 without (-1.1, SE 0.2): the one place the skill made the process worse | v11: the rule scored with each origin left out of its own pick, printed beside the table's numbers. Same packets: P6 0.9 (v10) to 1.6 (v11) for Sonnet, 1.9 to 2.0 for Opus; 2.0 for Sonnet after its change |
| 24 | The forecast band was made from the errors it would be checked against, so its coverage was never tested | Graders on v10 and v11: "coverage of the quoted range was not checked" in 8 of 8 Opus sessions (D4 1.0 and 1.0) | v12: `band_coverage()`, each origin against a band made from the other origins' errors, printed in the summary. Same packets: D4 1.8, 2.0 and 2.0 on v12 to v14 for Opus; for Sonnet after its change 1.0 on v11 and 1.5, 2.0, 1.8 on v12 to v14 |
| 25 | Opus read the new tool's source whole (36,000 characters then, 43,000 now) | 11 of 12 Opus sessions on v8 and v9; no Sonnet session before its change | v10: one sentence on the page and in SKILL.md ("this page and the example are the whole interface") and the arguments listed. Since then: 1 of 4 Opus sessions on v10 and none of 24 on v11 to v16; Sonnet after its change 2 of 4 on v11, 2 of 4 on v12 and none of 24 on v13 to v16 |
| 26 | My reading that the average loses when the backtest has few origins was not shown | `bench/gs/origins.py`: under 6 origins the average was 0.13 worse than its partner (5 of 7 sessions worse by more than 0.1), over 8 origins 0.12 better (0 of 14). Every session under 6 was a Sonnet session that had also cut and rescaled the history. K1-51, written before it ran, varied the history and the origins alone at 22 origins: from the last 52 quarters (5 backtest origins) the average was still 0.04 better than its simple forecast on average (SE 0.06) but more than 0.1 worse at 5 of 22 origins (worst 0.49); from the full history (6 to 8 origins) 0.09 better (SE 0.03), 2 of 22, worst 0.19; with origins 2 quarters apart (11 to 16) 0.10 better, 2 of 22, worst 0.11. Cutting the history cost the simple forecast itself 0.08 (0.90 against 0.82) | By the decision written in the spec: no minimum number of origins (the short-history claim passed its rule but not the multiplicity gate; "full beats short" came out mixed). The summary's line for under 6 origins names the gate when the average ships; no session has met it yet. A paragraph with K1-51's numbers went on the page in v12 and came off in v13 (finding 30) |
| 27 | The skill grew | Pages 83,302 to 100,234 characters; SKILL.md 10,881 to 12,598; `reference/series.md` is 9.5K, of which the steps are 4.3K and the rest is evidence no session needs to act | Open (left for later, item 5) |

## What the later rounds found

| # | What | Evidence | Disposition |
| --- | --- | --- | --- |
| 28 | Sonnet itself changed while the benchmark ran | "What changed under the benchmark" above: the same build went from 5.0K to 20.7K output tokens a session | Sessions are split by `bench/gs/regime.py`, baselines rerun, groups never pooled. A benchmark of agents needs a same-build control in every round |
| 29 | After its change Sonnet added a Kumo Tabular model of its own beside the tool's, met the range guard inside the backtest and wrote `allow=` by hand | On v11 to v13 after the change: hand-written `allow=` in 12 of 12 sessions. The page had no line for a model of one's own, and an origin's later drivers do leave its history | v14: step 6 names the tool's own constant, `allow=S.BACKTEST_RANGE`, with the reason. Hand-written `allow=` in 2 of 8 sessions on v14 and 2 of 8 on v15. Opus never did this (0 of 20 on v12 and later) |
| 30 | A paragraph of evidence on the page may have cost accuracy, or nothing | Opus on v12, the only build with K1-51's paragraph: 1.10 against 0.96 without the skill (+0.14, SE 0.04, the only one of about ten such comparisons beyond 2 standard errors). Without the paragraph: 0.81 on v13 and 1.04 on v14, which differ from each other by one clause Opus never used | Read as noise: the v13 to v14 swing is as large as the v12 difference. The paragraph stays off the page because no session needs it to act (finding 27) |
| 31 | "A stated standard, followed" was not what the sessions wrote down | The tool's line for the common case ("no winner: the average of the two ships") never stated the bar, in any build. A write-up named the 2-standard-error bar in 7 of 8 Opus sessions on v8 but in 10 of 24 on v9 to v14, in 11 of 20 Sonnet sessions before its change and in 5 of 20 after it on v11 to v14 (no session without the skill names one). Graders: the session "never states the margin required", or ships "a four-model average chosen after seeing results". P7: Opus 1.4 on v9 to v14; Sonnet after its change 0.6 on v11 to v13, 0.5 without the skill | v15: every verdict states its bar with the numbers ("2 standard errors of their difference (0.07 MASE)"), and the summary says a blend of one's own is one more candidate for `extra=`. Result: 19 of the 20 write-ups on v15 and v16 name the bar. Graded beside v14, P7 rose for Sonnet (1.5 against 0.7) and did not move for Opus. It did not last for Sonnet: 1.3 over both v15 runs and 1.1 on v16, because Sonnet states the bar and then ships a blend it prefers (a grader: the tool's rule "would ship a simple average, yet the analyst submitted the Chronos-2 blend by preference"). Those blends were ahead of every simple forecast on the hidden quarters in 9 of 14 sessions after Sonnet's change, so the graders mark a breach of the stated standard, not a worse forecast |
| 32 | The report's note on time order (finding 5) printed a doubled bracket; and it works | `report.py` appended ")" to a message that ended with one. In a v14 session the report on shuffled folds read MAE 748 against 930 for a ridge, its note said the rows look time-ordered, the agent reran with `time=` and got 1,193 against 1,232 | The bracket is fixed with a test. The note is the only part of the report a series session used |
| 33 | With the tool the negative quarter gets less care | P8: Opus 1.7 on the fixed builds against 2.0 without (-0.3, SE 0.1); Sonnet 1.4 against 1.6 before its change and 1.5 against 1.5 after. Graders: 2008Q4 (negative revenue) is left in the fit, untested and unmentioned, where a hand-built session looks at it | Open (left for later, item 3): the summary should name such a quarter and what leaving it out does |
| 34 | The graders' first packet hid inline work and leaked the arm | "What changed under the benchmark" above | Fixed in `gsbench.py` (`commands_of`, `blind`, `PACKET = 2`); every session graded again |
| 35 | The bar's standard error read too small when a session put its backtest origins closer than a season, and the tool said so only in words | Since v8 the summary had said, at every spacing under the horizon, that "the standard error is on the small side: a win has to clear it by a margin": no number, and nothing about a loss. About 52 of the 88 write-ups on v8 to v15 say the standard error is small or optimistic because the origins overlap (a text match), none of the 20 without the skill. An Opus session on v15 ran 14 origins 2 quarters apart, read a loss of 0.19 MASE (standard error 0.08), dropped the model by the rule and shipped last value: 1.85 on the hidden quarters against 0.98 for the dropped model. K1-52 measured it with the tool's own backtest at every quarter of the series (76 origins, three models against five simple forecasts): the standard error is 0.88 of its long-run (Newey-West) value with origins a season apart, 0.67 at half a season, 0.52 at a quarter. In K1-46 and K1-51 the rule's ship-alone and drop branches never fired (0 of 88 verdicts), so their results stand | v16: an origin closer than a season to the one before it counts for the share of a season it adds (`counted_origins`): 0.93 and 1.02 of the long-run value at half and a quarter of a season, and nothing changes at the default spacing. The session above would have read a bar of 0.22 and shipped the average. The unquantified line is gone; the summary says how the origins were counted when they are close. Estimating the correction from a session's own 8 to 16 origins (Newey-West; Diebold-Mariano with the small-sample factor) was tried first and was worse than no correction. Result on v16: 7 of 8 sessions put origins closer than a season at some point and each write-up gives the count; no verdict shipped or dropped a model alone; process, diagnosis and accuracy level with v15 |
| 36 | For one model the bar is short at every spacing | K1-52: for Kumo Tabular on the level the standard error is 0.76 of its long-run value even a season apart (Chronos-2 0.92, Kumo Tabular on the change 0.95). Its difference from a simple forecast carries over from one year's origin to the next (lag-1 autocorrelation 0.59, against 0.20 for the other two), and an 8-origin window's mean lay within 2 standard errors of the long-run mean in 63% of windows (78% and 90%). The count of finding 35 brings its closer spacings back to that level (0.75, 0.77) and no further: `ship-se-counted-covers` came out mixed | Open (left for later, item 2). The page says it in one line; a repair needs more origins than a session has |
| 37 | The write-up can disagree with the session's own files, and nothing checks it | Graded beside v14, Opus on v15 scored 0.6 against 1.4 on D6 (-0.8, SE 0.2). The graders cite figures in `diagnosis.md` that the session's own `forecast.csv` contradicts, and the two citations checked hold: at 2019Q4 "It forecasts $4.1-6.2bn per quarter" beside a Kumo column running from 2,740 to 6,232; at 2023Q3 "$6.5-8.4bn" beside 5,293 to 8,441. Nothing in v15 touches the diagnosis. D6 was already the weakest diagnosis item for Sonnet before its change (0.2 without the skill, 0.6 with it) | Not caused by a build: v14 run again on the day of the v15 and v16 Opus sessions scored 0.6 against 1.5 for its first run in the same packets (-0.9, SE 0.2), and the no-skill run of that day 0.5. It is the model's lapse, and the skill does nothing about it: the tool checks the forecast and nothing checks the write-up against the files. Open (left for later, item 6) |

## The experiments of this round

| Experiment | Question | Result |
| --- | --- | --- |
| K1-45 | Do the route's claims for a short series with given drivers hold on a real one? (16 origins) | No: all five mixed. No Kumo model beat a trailing mean beyond 2 standard errors |
| K1-46 | Which rule for shipping holds a floor? (22 origins, written before it ran) | The strict gate is the simple forecast exactly (0.82); the average 0.73, worst +0.19; three claims verified, one refuted, one mixed |
| K1-47 | Does the gate let a real win through? (synthetic, 10 seeds) | Yes: 10 of 10, 0.34 against 1.10 |
| K1-48, K1-49 | Are the report's shuffled folds optimistic on rows in time order? | Not on average; they do claim wins and name slow columns (finding 18) |
| K1-50 | Does K1-46's worst case hold when an agent chooses the history and the drivers? (24 sessions; registers a result already seen) | No: refuted, 0.44 against 0.19 |
| K1-51 | Does the average lose when the backtest has few origins? (22 origins, three setups, written before it ran) | Not on average: 0.04 better than its simple forecast from 5 backtest origins, 0.09 from 6 to 8, 0.10 from 11 to 16. Its misses were more frequent from 5 (more than 0.1 worse at 5 of 22 origins, against 2 and 2; worst 0.49, 0.19, 0.11). Two claims verified, one mixed, one untested; the rule is unchanged |
| K1-52 | Is the bar's standard error right when the backtest origins are closer than a season? (the tool's backtest at every quarter, 76 origins, three models against five simple forecasts; Chronos-2's numbers had been seen, the two Kumo Tabular models were new) | No: 0.88 of its long-run value a season apart, 0.67 at half a season, 0.52 at a quarter; counted by `counted_origins` 0.93 and 1.02. Four claims verified, one mixed (finding 36) |

## Limits of this evidence

- One real series, one company, overlapping 12-quarter windows. Read every K1-45 to K1-52 result as a limit on the
  synthetic results, not as a general law.
- Four benchmark origins: the same arm run twice on the same task differs by 0.09 to 0.26 MASE, so only large
  accuracy effects could have shown. v9 to v16 have one repetition each (v14 and v15 two for Sonnet).
- Many comparisons, each on four origins: a single difference beyond 2 standard errors is weak evidence (finding 30
  is the example). The pooled rows are the ones to read.
- Sonnet changed during the day (above). Nothing says it will not change again, and the "after" results are from
  one evening.
- A session is graded beside the other sessions of its packet, and packets differ: the six arms, the later builds,
  the Sonnet sessions after the change, v14 beside v15, v15 beside v16, the two days of Opus. Compare within a packet
  first. Sessions graded a second time in another packet moved by a few tenths of a total: 16.6 and 11.5 to 16.4 and
  11.2 (8 sessions), 16.9 and 10.4 to 17.1 and 10.4 (8), and a grader repeated its own item score on 90% to 95% of items.
- K1-52 is one series at one horizon and one season length. Its count is conservative by design (it never narrows
  the bar) and untested elsewhere.
- The v16 round ran half a day after the others. Its controls (Sonnet on v15, Opus on v14 and without the skill, all
  run again beside it) are what tie the two.
- The second day's Opus results are one day: 12 sessions with the skill and 4 without. Why Opus differed is not
  known, no marker tells the days apart, and nothing says which day is the usual one. The no-skill baseline of the
  first day is the better-behaved one, so every pooled comparison against it is the harder test for the skill.
- The graders see which tools a session used, so they can tell a skill session from one without. They agree on
  88% of item scores.
- The ship rule was chosen on K1-46's 22 origins, which include three of the benchmark's four.
- The series task is now in-distribution for the skill: the tool was built for it after the first sessions.
- The Opus arm without the skill is from three launches: 6 of its first 8 sessions stopped at a usage limit and were
  rerun with the same prompt and data. Two v11 sessions were rerun for the same reason.
- Wall-clock times are contaminated by other work on the machine.

## Left for later, in order

1. **Which forecast ships by default.** The average is 0.09 better than its simple partner for Opus and no better
   for Sonnet, with a tail (finding 21). `forecast("gate")` holds the floor and gives that gain up. This is a choice
   between the mean and the floor, and it is the owner's. A robustness study would inform it: vary the history's
   start, the basis handling and the driver set at the 22 origins and find what separates an average that helps
   from one that hurts (candidates: a cut history, K1-51; a driver that trends out of its history, `spx_volume` was
   in 5 of the 6 losing Sonnet sessions; a model forecast further from the simple one than any the backtest saw).
2. **The bar for a model whose errors carry over between years.** For Kumo Tabular on the level the standard
   error is 0.76 of its long-run value at the default spacing (finding 36). A session has 8 origins, too few to
   estimate that from; a fixed factor per model family, measured on several series, is the candidate.
3. **Name the odd quarter.** The summary should say when the history holds a value of the other sign or far outside
   the rest (2008Q4 here), and what the scores are without it (finding 33).
4. **A second and a third real series** (another domain, a monthly one) before K1-45's ranking is taken as general.
5. **Shrink what a session loads.** 50 claims are cited on three or more pages; `reference/series.md` carries 4.8K
   characters of evidence that no session needs to act; the route table still says "Read". Measure characters
   pulled per session, as here, after each cut, and rerun the question benchmark.
6. **Check the write-up against its files.** A session's `diagnosis.md` can state a forecast range its own
   `forecast.csv` contradicts (finding 37). A small check the page asks for before finishing (the ranges and the
   scores quoted, against the files) would need its own before and after.
7. **The report on rows in time order.** Its time-ordered folds read 1.98 times the error of the next 12 quarters
   on the real table (K1-49), and a series session writes the report only when it adds a model of its own.
8. **`monitor()`** still counts macro values repeated across entities as independent rows (open since round 6).

## Reproduce

```bash
cd .specs/kumo/harness && PY=~/.venvs/kumo-sdm/bin/python
$PY bench/gs/fetch_filings.py && $PY bench/gs/extract_snippets.py     # then the reader passes, assemble, fetch_macro, build_dataset: bench/gs/README.md
$PY run.py --experiment K1-45 K1-46 K1-47 K1-48 K1-49 K1-50 K1-51 K1-52 --pass full && $PY promote.py && $PY build.py && $PY lint.py
cd bench/gs && export KUMO_BENCH_ROOT=~/.cache/kumo-skill/gsbench/bench
$PY gsbench.py setup
$PY gsbench.py run --arm sonnet-none --model claude-sonnet-5-5 --reps 2 --concurrency 2
$PY gsbench.py run --arm sonnet-v16 --model claude-sonnet-5-5 --skill <a copy of skills/kumo> --reps 1 --concurrency 2
$PY gsbench.py score                                                      # accuracy, steps, tokens; keeps every command a session ran
$PY gsbench.py grade --arms sonnet-none,sonnet-v16 --tag _a               # one packet per task; one grade command at a time
$PY gsbench.py grade --arms opus-v15,opus-v16 --tag _b --set v15-v16      # two builds again, side by side
$PY gsbench.py report                                                     # RESULTS-gs.md
$PY compare.py sonnet-v8 sonnet-none opus-v8+opus-v9 opus-none            # arms, or arms pooled, against the run-to-run noise
$PY compare.py --rubric --item P7,D4 opus-v8 opus-none                    # the same for the graders' totals or single items
$PY compare.py --rubric --set v15-v16 opus-v16 opus-v15                   # within one side-by-side grading
$PY compare.py --kumo opus-v16 opus-none                                  # on the best Kumo forecast each session reported
$PY floor.py sonnet-v8 opus-v8+opus-v9 && $PY origins.py sonnet-v8 opus-v8   # what shipped, against its simple partner
```

A Sonnet session that ends after the time in `bench/gs/regime.py` is reported as `<arm>-after`, and the two Opus
control reruns of 3 December as `<arm>-day2`. The sessions and
gradings recorded in `bench/gs/results/` cost about $159 in API usage: $86 for
157 session records (136 in the tables, the rest stopped at a usage limit and rerun, and one
pilot), $11 for the first grading and $61 for the second.
