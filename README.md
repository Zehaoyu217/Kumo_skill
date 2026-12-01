# Kumo_skill

An agent skill for **NVIDIA's open structured-data models**. It covers Kumo Tabular, Kumo Forecast, Kumo Relational and Chronos-2 from
`structured-data-models` 0.3.0, plus `kumo-relational-client` 1.0.2 for PQL. The skill is built so that every instruction rests on an experiment.
It tells an agent (or you) which model fits a panel, a classification, a regression or a single time series. It also covers how to explore the
data step by step, how to tune the few settings that matter, and what the models cannot do. It also ships wrappers whose guards refuse the
known traps: leaks, positional probability reads, scores without a baseline, queries past the context's range, and Apple-GPU dtype
failures. After every fit, `tools/report.py` writes an offline report an expert uses to understand, refine and monitor the model.

Every line of the skill ends with the claim it rests on. A claim is verified, refuted or narrowed by experiments on seeded synthetic data,
and the build drops any line whose claim lost its status. Today that is **72 verified, 9 refuted, 13 mixed and 14 untested** claims. Nine of
the untested ones need a NIM server; the other five passed or failed their own rule but did not survive multiplicity control
(Benjamini-Hochberg at q = 0.05 over all 81 statistical checks), so the skill quotes their numbers as not settled.

**Open the manual:** [`skills/kumo/manual.html`](skills/kumo/manual.html). Download it and open it in a browser. It holds the whole skill
laid out for people: the route, the steps by data type, the tuning protocol, five runnable examples with their recorded output, the
tools, the guards and the evidence table.

## What is in here

| Path | What it is |
| --- | --- |
| [`skills/kumo/`](skills/kumo) | **The skill.** `SKILL.md` (the entry point an agent loads), `reference/*.md` (one file per topic), `tools/` (guarded wrappers), `examples/` (one runnable script per data type, plus tuning), `manual.html` (the same, for people) |
| [`.specs/kumo/`](.specs/kumo) | **The evidence.** Claims, experiment specs, append-only result records, the harness that runs them, the sources the skill is compiled from, [`RESULTS.md`](.specs/kumo/RESULTS.md) and [`RUNBOOK.md`](.specs/kumo/RUNBOOK.md) |
| `.claude/skills/kumo-data-science/` | NVIDIA's official skill for *fine-tuning* with the `kumo-engine` package (vendored, unmodified) |
| `.claude/skills/kumo-experiments/`, `bin/`, `lib/`, `experiments/` | A Claude Code workspace for Kumo Engine experiments (see the end of this page) |
| `KUMO-HANDOFF.md` | The brief this skill was built against |

## Use the skill

**With Claude Code.** Copy the folder into your skills and ask for a Kumo forecast, classification, ranking or scenario:

```bash
cp -R skills/kumo ~/.claude/skills/kumo          # every project; or <project>/.claude/skills/kumo
```

**The Python environment** (tested on macOS arm64 with Python 3.13; the exact pins are in `.specs/kumo/harness/requirements-tested.txt`):

```bash
uv venv --python 3.13 ~/.venvs/kumo-sdm
uv pip install --python ~/.venvs/kumo-sdm/bin/python structured-data-models scikit-learn "kumo-relational-client[relational]" statsmodels
```

The weights download from Hugging Face on first use. Kumo Relational in process also needs `pyg-lib`, which `sdm` does not declare and
which has no wheel for torch 2.15. `skills/kumo/reference/ops.md` has the source build.

**From Python**, put `tools/` on the path. The wrappers run the guards before each model call:

```python
import sys; sys.path.insert(0, "skills/kumo/tools")
import tabular as T, report as RP
fit = T.fit(ctx, feats, "y", task="regression", overrides={"line": "categorical"}, device="mps")
q = fit.predict(qry)                                      # 999 quantiles, q001..q999
RP.write(fit, "report.html", query=qry)                   # the post-fit report + report.profile.json
xc, yc, xq = T.tables(ctx, qry, feats, "y", overrides={"line": "categorical"}, device="mps")
q = T.regress(xc, yc, xq, seed=0, device="mps")          # the same model from encoded tables
p = T.classify(xc, yc, xq, seed=0, device="mps")["1"]    # P(class "1"), read by label
T.report({"rmse": k}, baseline={"ridge": b}, rows_sha=h, baseline_rows_sha=h)   # refuses a score without a baseline
```

**Run the examples.** Each uses seeded synthetic data and prints its data hash, so your output can be matched to the recorded one in
`skills/kumo/examples/output/`:

```bash
cd skills/kumo/examples
~/.venvs/kumo-sdm/bin/python panel_forecast.py     # also: classification.py, regression.py, timeseries.py, tuning.py
```

| Example | Data | What it walks through |
| --- | --- | --- |
| `panel_forecast.py` | 12 business lines × 99 quarters | growth not level, a time-cut test block, three baselines, pooled Kumo Tabular, bands, sign check, a scenario |
| `classification.py` | three linked tables (vendors, incidents, spend) | as-of features, the leak guard on a planted column, base rate, a GBM baseline, probabilities by label |
| `regression.py` | 3,000-row cross-section, skewed target | baselines, 999 quantiles, band coverage, exceedance probabilities |
| `timeseries.py` | one 700-week series with a leading covariate | the history guards; Chronos-2, ETS, seasonal naive and Kumo Forecast settings picked on validation origins and scored once on test (MASE); a Chronos-2 scenario |
| `tuning.py` | the panel again | validation block, data choices first, model settings second, a 2-standard-error rule, test read once |

## The post-fit report

`report.write(fit, "report.html", query=qry)` reads the fitted model (every wrapper call also leaves it in `fitted.LAST`) and writes one
offline page with three tabs. Each tab is a row of small cards; a card opens its full panel below the row, one at a time.

- **Understand:**
  - out-of-fold accuracy against a training-distribution, linear and gradient-boosting baseline on the same folds, with a paired interval
    (and, with `time=` and `groups=`, a ridge fitted per group: the baseline a panel with per-entity slopes needs);
  - drivers (the rise in error when a column is shuffled);
  - effects (partial dependence and one line per row, past the context's range and for unseen categories), each top feature with a placebo
    sweep after its link to the target was cut (shuffled, or shifted in time with `time=`), so a curve within noise is flagged; at
    `budget="full"`, local slopes from `tabular.gradients`;
  - band coverage or calibration;
  - weak segments, residuals, and the query rows against the context.
  - For forecasts: a rolling-origin backtest against seasonal naive and ETS, and band coverage by step.
- **Refine:**
  - what the model sees, read from the fitted recipe: dropped columns, category codes, the transform and sign flips per estimator;
  - a context-size curve (with `time=`, on the latest time-ordered folds, where a recent break shows), and seed and estimator noise floors;
  - every setting with this skill's evidence;
  - next steps computed from the numbers on the page.
- **Monitor:**
  - a baseline profile saved beside the page;
  - checks of later batches: PSI thresholds simulated for the batch size, range and unseen-level tests, golden-row replay, and scores with intervals;
  - the guards that ran, the exact weights (repo, revision, resolved commit, sha256) and provenance.

Its out-of-fold MAE was within 4 percent of the error on fresh rows; scoring the context rows read 12 percent too good. On clean batches
the monitor alerted on 1.25 percent of 100-row batches, where the usual PSI > 0.1 rule alerted on 87 percent. The examples write their
reports to `skills/kumo/examples/output/`:

![The regression example's report](skills/kumo/examples/output/regression_report.png)

## What the experiments found

These are the lessons that change what you do. The numbers come from 10 seeds per experiment, and each one is in
`skills/kumo/reference/explore.md` and `tune.md` with its claim.

- **Panels.** Pooled Kumo Tabular beat a pooled ridge (one slope for every line) in 19 of 20 seeds, and again on the first 4 test
  quarters, where no realised lag of y leaks in (0.0271 against 0.0326 RMSE). A ridge fitted per line was no better than the pooled one
  (0.0394 against Kumo's 0.0278), and pooled gradient boosting scored 0.0335. Given the true kink, a ridge per line was level with Kumo
  (0.0268, ahead in 5 of 10 fresh seeds). Always fit the strong baseline too, per entity when entities have their own slopes.
- **Past the context's range the response fades.** A linear driver kept 97 percent of its true effect 1 SD past the context maximum, 66
  percent at 2 SD and 31 percent at 4 SD. So stress scenarios beyond history are understated, and the wrappers refuse them unless you say why.
- **One estimator runs only the identity transform.** With 3 of 400 values of a driver at 1e6, RMSE was 2.08 with 1 estimator against
  0.72 with 4.
- **Sensitivity checks.** Sign checks got the direction right on every seed, but slopes were off by 11 to 306 percent. A driver with no
  effect also got a sign in every run, so `sign_check` now passes only beyond a placebo band. A band from shuffling the driver still let
  25 percent of no-effect tests through for slow macro series; shifting the series in time instead (`time=`) let 5 percent through, the
  nominal rate, and the true driver passed 30 of 30.
- **Gradients.** sdm's explainer differentiates the preprocessed inputs, so its signs were wrong for the columns the recipe flipped (right
  for 52 percent of drivers with a positive slope). `tabular.gradients` maps them back through the recipe: 97 percent right, and equal to
  the local derivative of the median within 0.6 percent. Over a 0.05 SD step the median still moved against its local slope on some
  column in 6 of 20 fits, so directions come from `sign_check`; a count column gets no gradient.
- **The data matters more than the settings.** Context length moved the RMSE from 0.0368 (last 10 quarters) to 0.0281 (all 84 quarters).
  Model size and the number of estimators each moved it by about 2 percent or less: large beat small in 22 of 30 more seeds, by
  about 1 percent in a typical seed. With a planted break, the last 25 quarters won 6 of 10 seeds but all history still had the lower
  mean, so compare windows rather than assume either.
- **Tuning.** Picking size and estimators on a validation block did not beat the defaults: better in 4 of 10 panels, worse in 4. On one seed
  the pick scored 0.0463 against 0.0302 for the default. Picking on the test rows would have flattered the score by 4.5 percent on average,
  but one panel carried most of that and the size is not settled.
  Keep the defaults (large, 1 estimator, all history) unless a setting wins clearly.
- **Classification.** Kumo Tabular on as-of features scored AUROC 0.764 against 0.754 for gradient boosting.
  - Duplicating positive rows to rebalance cut AUROC to 0.661, and the mean probability fell from 0.084 to 0.004.
  - Duplicates of any kind hurt: a random 20 percent of rows appended again cut AUROC from 0.762 to 0.755 in 9 of 10 seeds, and the
    same half of the rows twice scored 0.740 against 0.762 once.
  - All of this held at the wrapper defaults (1 estimator, integer codes declared categorical) on 10 fresh seeds.
  - A planted undated column inflated AUROC to 0.854; the guard catches it.
- **Linked tables.** Flat Kumo Tabular on as-of features beat in-process Kumo Relational at matched estimators on every seed: AUROC
  0.773 against 0.730 with 1 estimator, against 0.746 with 4. Fan-out above 64 changed nothing, because no vendor had more than 39
  related rows; gradient boosting on the same rows scored 0.724, level with Kumo Relational.
- **One long series.** Chronos-2 without covariates had the lowest MASE on the 8-origin mean of every seed: mean 0.80 against 0.95
  for ETS, 1.17 for a seasonal-naive forecast and 1.68 for Kumo Forecast. So the skill routes a single series
  to Chronos-2, next to both baselines.
  - Kumo Forecast lost to both baselines; it returns points only and ignores future covariates.
  - Chronos-2 followed a future covariate path by about its true size.
  - A past covariate with no future path still helped when it led the series: shifted by the lead found on the
    history (`forecast.chronos2_lead()`), backlog cut Chronos-2's mean MASE from 0.80 to 0.68 (9 of 10 seeds);
    an unrelated covariate was gated out on 9 of 10 seeds.
  - A covariate that only shares the calendar (a quarter-end spike) passed the correlation gate at every origin and cost 0.039 MASE.
    The tool now also validates the covariate on the last 3 origins of the history: it was then used at 29 percent of origins and
    cost 0.013 MASE on average, a cost not settled within 0.02.
  - Plugging in the covariate's median forecast as known left 58 percent of actuals inside a 90 percent band after the lead.
    Mixing over the covariate's quantile paths held 80 percent; Chronos-2 alone held 86, not shown to reach even 85.
  - Kumo Forecast turns a missing value into 0: one gap moved its forecast by 4 to 7 percent of the level (Chronos-2: 0.2 percent).
- **Apple silicon.** Kumo Tabular on `device="mps"` matches CPU's RMSE within 1 percent (single-row medians differ by up to 0.004) and runs
  about 10 times faster. Kumo Forecast is CPU-only, because `sdm`
  casts to float64 inside it. Float64 columns must be cast to float32. The relational model needs `PYTORCH_ENABLE_MPS_FALLBACK=1`.

### Round 6: the deferred list

Round 5 left seven findings for later. Round 6 ran them as ten new experiments (K1-30 to K1-39), each claim with
its pass rule written before it ran, and added multiplicity control to the promotion of every verdict.

| Finding | What was done | Result |
| --- | --- | --- |
| 16 Promotion passed small margins, no multiplicity control | `promote.py` gives each Phase-1 check a p-value (paired t, two one-sided tests, one-sample t, exact binomial or a sign test) and runs Benjamini-Hochberg at q = 0.05 over the family | 81 checks; 8 outcomes became inconclusive, among them Chronos-2's band coverage (0.86 against a bar of 0.85), the query-row tuning optimism (4.5 percent, one panel carried it) and the kinked ridge tie |
| 10 `sign_check` passed zero-effect drivers | a placebo band: the same shock in 19 contexts with the driver's link cut, pass at p = 0.05 | without a band a no-effect driver passed for one of the two signs in every run; a shuffle band still let 25 percent of tests through for slow macro drivers; a time-shift band (`time=`) let 5 percent through, the nominal rate; the true driver passed 30 of 30 |
| 13 Panel baselines could not represent per-line slopes; teacher forcing | a ridge per line, with and without the kink, pooled gradient boosting, scores on the first 4 test quarters | Kumo 0.0278 RMSE; ridge per line 0.0394 (no better than pooled); ridge per line with the kink 0.0268, ahead in 5 of 10 seeds (mixed); gradient boosting 0.0335; Kumo still beat the pooled ridge on the first 4 quarters (0.0271 against 0.0326) |
| 14 Relational verdict confounded (estimators, fan-out) | 16, 64 and 256 neighbours, 1 and 4 estimators, flat Kumo Tabular at 1 and 4, gradient boosting on the same rows | at matched estimators flat Kumo Tabular won on every seed: 0.773 against 0.730 (1 estimator) and 0.746 (4); fan-out above 64 changed nothing (no vendor had more than 39 related rows); gradient boosting 0.724, level with Kumo Relational |
| 15 Duplicates of any kind | a random 20 percent of rows duplicated; the same half of the rows once or twice | AUROC 0.762 to 0.755 (9 of 10 seeds); the half twice 0.740 against 0.762 once |
| 7 Claims measured at 8 estimators | the vendor and coverage claims at the wrapper defaults on fresh seeds | they held: 0.766 against 0.754 for gradient boosting; bands 92.9 and 54.5 percent |
| 6 "Use all the history" | a planted break 36 quarters before the context ended; the report's curve moved to the latest folds | all history still had the lowest mean RMSE (0.0293 against 0.0327 for the last 25), the last 25 won 6 of 10 seeds (mixed); the curve preferred a recent window in 4 of 10 runs with the break, none without |
| 11 Gradient signs flip with FlipSign | `tabular.gradients` maps the explainer's gradients back through the recipe | true drivers' signs right in 97 percent of cases against 52 for the explainer's own; size within 10 percent of a finite difference; equal to the local derivative within 0.6 percent (K1-40); over a 0.05 SD step the median moved against the slope on some column in 6 of 20 fits; no gradient for few-valued columns |
| `tab-size` inconclusive | K1-08's protocol on 30 more seeds | large beat small (22 of 30) and medium (20 of 30), by about 1 percent in a typical seed |

A cold reviewer then read the round-6 code and found eight bugs, all fixed with tests before the last runs: among them a
per-group baseline that scored NaN on early folds, gradients overstated far past the range (the recipe's log compression),
and a time-shift placebo that gave every entity the first one's series. The details are in
[`.specs/kumo/GRILL-r5.md`](.specs/kumo/GRILL-r5.md), section Round 6.

## Does the skill save tokens? The cost-and-effect benchmark

Each agent session ran headless (`claude -p`) in an empty workspace. A skill arm had the skill installed as a
project skill; a grep arm had only the installed packages to read. Every arm got the same 34 questions (in 4
batches) and 4 coding tasks: a panel forecast, a classification with a planted leak, a 13-week forecast, and a
Mac GPU regression. Answers were graded against keys taken from the claims, by an Opus and a Sonnet grader in one
pass over all 544 answers; they gave the same score to 95% of them. Coding outputs were scored against hidden
truth. Tokens, tool calls and errors are counted from each session's transcript. Rows are means over two
repetitions, except Opus + v1 (one).

| Arm | Questions (of 34) | Wrong answers | Coding passed (of 4) | Agent tokens | Cost | Tool calls | Tool errors | Minutes |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Opus, grep only | 19.1 | 0.5 | 3 | 5.05M | $4.16 | 132 | 5 | 22 |
| Opus + skill v1 | 34.0 | 0 | 3 | 1.36M | $2.00 | 41 | 0 | 6 |
| **Opus + skill v4** | **34.0** | 0 | **4** | **1.32M** | **$1.99** | **39** | **0** | **5** |
| Haiku, grep only | 16.0 | 4 | 3 | 8.06M | $0.23 | 170 | 7.5 | 14 |
| Haiku + skill v1 | 32.6 | 0.5 | 3 | 3.56M | $0.12 | 96 | 3 | 7 |
| **Haiku + skill v4** | **33.2** | 0 | **4** | **3.05M** | **$0.11** | **80** | **1** | **7** |

- **With the skill, Opus** scored 34.0 instead of 19.1, with 74% fewer tokens, 70% fewer tool calls, half the
  cost, no tool errors, and a quarter of the time.
- **With the skill, Haiku** used 62% fewer tokens and 53% fewer tool calls than Haiku grepping the source, made 1
  tool error instead of 7.5, and scored 33.2 instead of 16.0. It beat Opus grepping the source (19.1) at 1/38 of
  the cost.
- **What four rounds of optimizing changed (v1 to v4):**
  - Coding: 4 of 4 for both models in every v4 repetition (v1: 3). The 13-week task failed under v1 to v3 with
    Kumo Forecast (MASE 2.0) or Chronos-2 alone (0.76); v4 routes a covariate with no future path through
    `forecast.chronos2_lead()`, which uses the lead it finds on the history, and every v4 session scored 0.52
    against the 0.57 bar. K1-22 verified that step on the same generator family, so this pass is in-distribution.
  - Haiku: tokens 3.56M to 3.05M (-14%, inside the 25% run-to-run noise), tool calls 96 to 80, tool errors 3 to 1.
    The skill now opens with how to answer a question (no code), and the build checks are one command.
  - Opus: cost did not move across versions (1.32M to 1.36M tokens); the skill itself is the saving.
  - Haiku still re-checks some answers in the package source or with probe scripts (one v4 question session:
    25 tool calls against 11 in the other repetition); Opus does not.
### Round 5: the refined grilling

Four cold expert reviewers (refine, understand, monitor, evidence) grilled the v4 build. Their findings and what became of each are in
[`.specs/kumo/GRILL-r5.md`](.specs/kumo/GRILL-r5.md). Their hard items became 16 new questions (batch K5), each keyed to planted truth or a
recorded measurement. One new coding task, C5, asks for a fit, a report an expert can use, and verdicts on two later batches, one of them
drifted. The new build, v5, ran everything; v4 ran only the new items. One repetition each.

| Arm | New questions (of 16) | Contradicted the key | C5 verdicts | Tokens, new questions | Tokens, C5 | Old questions (of 34) | Old coding (of 4) |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Opus + v4 | 3.5 | 5 | right | 444K | 515K | 34.0 (round 4) | 4 (round 4) |
| **Opus + v5** | **15.2** | 1 | right | **215K** | **246K** | 34.0 | 3 |
| Haiku + v4 | 6.0 | 6 | right | 1,270K | 305K | 33.2 (round 4) | 4 (round 4) |
| **Haiku + v5** | **15.2** | 0 | right | **427K** | 324K | 33.0 | 4 |

- **The new questions.** v4 quoted its old wording (slope errors of 10 to 90 percent, unseen categories safe, MPS the same as CPU) or did
  not know: the range cap, one estimator against outliers, the monitor, the report. v5 answered 15.2 of 16 with either model, with half
  (Opus) to a third (Haiku) of the tokens.
- **C5.** Every arm got both verdicts right, because the planted drift was strong. The v5 sessions used `tools/report.py`, which wrote pages
  of 180 to 200 KB with out-of-fold scores against baselines. v4 wrote its own pages of 8 to 28 KB, and Opus v4 spent $0.74 and 200 s
  against $0.27 and 57 s.
- **No regression on the old items.** v5 scored 34.0 and 33.0 of 34, and Haiku used 31 percent fewer tokens on them.
- **One miss.** Opus v5 failed C3 (MASE 0.758 against the 0.566 bar). It picked Chronos-2 alone because it had the lowest mean on four
  validation origins (0.308 against 0.342 with the lead), as `examples/timeseries.py` then did. Haiku v5 used `chronos2_lead` and passed (0.518).
  The example and `reference/explore.md` now fix the default in advance, and another candidate replaces it only by a paired gain of more
  than 2 standard errors; this was finding 19 of the grill.
- The v5 that ran is commit 3fe5b82. The monitor's range alarm and the time-series pick rule changed after the round (K1-26 r4, K0-09 r8).
### Round 6: the deferred list

Fourteen new questions (batch K6) came from the round-6 records, and one coding task, C6, asks whether raising each of three
drivers raises the prediction, lowers it, or shows no effect (one driver has none). The new build, v6, ran every batch and task;
v5 ran the new items only. One repetition each.

| Arm | New questions (of 14) | Contradicted the key | C6 | Old questions (of 34) | Round-5 questions (of 16) | Coding C1-C4 | Tokens, 12 sessions | Cost $ |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Opus + v5 | 2.2 | 4 | right | 34.0 | 15.2 | 3 | 2.62M | 3.70 |
| **Opus + v6** | **13.5** | 0 | right | 33.0 | 15.2 | **4** | **2.32M** | 3.53 |
| Haiku + v5 | 2.0 | 5 | right | 33.0 | 15.2 | 4 | 4.87M | 0.19 |
| **Haiku + v6** | **12.5** | 1 | right | 32.8 | 14.8 | 4 | **4.40M** | 0.18 |

- **The new questions.** v5 did not know the round-6 results (the placebo band, per-line baselines, duplicates of any kind, the
  time shift, gradients mapped back through the recipe) and contradicted the keys 4 and 5 times. v6's weakest item was how a claim
  counts as verified: the multiplicity gate was described only in the harness, so SKILL.md now says it.
- **C6** did not separate the versions: every arm got all three directions right. v5 agents built their own nulls (a permutation
  refit, bootstrap intervals); v6 agents used `sign_check`'s placebo band and `tabular.gradients`.
- **Old items.** v6 lost 1.0 (Opus) and 0.2 (Haiku) of 34, mostly on questions whose keys predate round 6 (model size, the
  relational numbers, band coverage): v6 quoted the newer measurements and got half credit. The keys were not changed after the run.
- **Coding.** v6 passed every task with both models; Opus v6 now passes C3 (0.519 against the 0.566 bar), which Opus v5 failed by
  picking the lowest validation mean.

- Full tables, per-question scores and caveats: [`.specs/kumo/harness/bench/RESULTS-bench.md`](.specs/kumo/harness/bench/RESULTS-bench.md).
  To rerun: `KUMO_BENCH_ROOT=<scratch> python .specs/kumo/harness/bench/bench.py setup`, then `run`, `score`,
  `grade` and `report`.

## How it is built

```mermaid
flowchart LR
  C[claims<br/>kb/claims] --> S[experiment specs<br/>kb/experiments]
  S --> R[run.py<br/>append-only records]
  R --> P[promote.py<br/>the only writer of claim status]
  P --> B[build.py<br/>src/ to skills/kumo]
  B --> M[manual.py<br/>manual.html, example output]
  B --> L[lint.py<br/>uncited, stale, R9, stale manual]
```

1. Each claim states one testable sentence.
2. Each experiment spec says which arms to run, on which seeds, and which rule decides each claim. A spec's hash is recorded with every
   result, so a changed spec never reuses old records.
3. `build.py` keeps a source line only when its cited claims have the status the line expects. For example, `[claim: rel-inprocess=refuted]`
   keeps a line that states the refutation.
4. `manual.py` quotes example output only from a record made with the current scripts.

To rebuild everything from scratch:

```bash
cd .specs/kumo/harness && PY=~/.venvs/kumo-sdm/bin/python
$PY env_record.py && $PY run.py --all --pass first && $PY run.py --phase 1 --pass full \
  && $PY promote.py && $PY build.py && $PY lint.py && $PY -m unittest discover -s tests
```

## Status and limits

- **Tested on:** macOS arm64 (Apple MPS and CPU), Python 3.13, torch 2.15, `structured-data-models` 0.3.0, `kumo-relational-client` and
  `kumo-relational-engine` 1.0.2. The skill tells the agent to check these versions first.
- **Phase 2 (PQL through a NIM server) did not run.** There was no NIM, so its 9 claims are untested, and the skill marks those lines
  as upstream documentation.
- **Synthetic data only.** No real or firm data went into any experiment.
- **The blind-agent test.** Fresh agents given only the skill scored 7/7 on both test prompts again on the round-6 build (seed 43,
  commit 151f843). The revenue agent ran `sign_check` with time-shift placebo bands before its scenarios; its base-year growth was off
  by 0.042 against the hidden truth, adverse fell below base on all 12 lines, at 1.04 times the expected gap. The vendor ranking scored
  AUROC 0.781 on the hidden labels, tied with logistic regression on its own backtest. They found two report bugs, fixed after the test:
  a column empty in a fold broke that fold's baselines, and the segments panel broke on missing values. Two open items remain:
  - the first time-ordered fold trains on very few rows and can carry the report's verdict;
  - `monitor()` counts macro values repeated across entities as independent rows.
- **`check_skills.py`** was not available. `lint.py` checks its known rules (body length, root markdown, front matter).

## The Kumo Engine experiments workspace

The repository also holds a Claude Code workspace for **Kumo Engine**, NVIDIA's open engine for training graph models on relational data
(github.com/NVIDIA/kumo-engine). It is separate from the skill above. Open a session in the repository root; `CLAUDE.md` briefs it, and two
project skills load on demand: NVIDIA's `kumo-data-science` and this workspace's `kumo-experiments` (PLAN → runs → compare → RESULT).

| Command | Does |
| --- | --- |
| `bin/kumo-env-check` | Is the engine importable, on which device, with which scratch and skill build |
| `bin/kumo-exp new <slug>` / `list` / `show E001` / `compare E001 E002` / `index` | Experiments and runs |
| `bin/kumo-docs <regex>` / `--map` / `--src <regex>` / `--refresh` | Grep the docs snapshot (`--refresh` downloads it into `$KUMO_DOCS`), skill and engine source |
| `bin/kumo-setup` | Install kumo-engine from PyPI with the matching skill (Linux x86_64 today; macOS from the next release) |
| `bin/kumo-build-from-source [ref]` | Build and install kumo-engine on a Mac from the repository |
| `python3 tests/test_kumo_exp.py` | End-to-end test of the recorder and CLI (no Kumo needed) |

Paths shared by every session are in `kumo.env`. Inputs, outputs, scratch, the docs snapshot and virtual environments stay out of git.

## Licences

This repository is licensed under the Apache License 2.0 ([`LICENSE`](LICENSE)); [`NOTICE`](NOTICE) lists the third-party material in it.
`.claude/skills/kumo-data-science/` is NVIDIA's skill from github.com/NVIDIA/kumo-engine, vendored unmodified (Apache-2.0). NVIDIA's Kumo
Engine documentation is not redistributed here: `bin/kumo-docs --refresh` downloads a local copy from docs.nvidia.com. Nvidia publishes the
model weights under OpenMDW-1.1 (Kumo Tabular, Kumo Relational) and Apache-2.0 (Kumo Forecast); `ops.md` has the details.
