# Kumo_skill

An agent skill for **NVIDIA's open structured-data models**. It covers Kumo Tabular, Kumo Forecast, Kumo Relational and Chronos-2 from
`structured-data-models` 0.3.0, plus `kumo-relational-client` 1.0.2 for PQL. The skill is built so that every instruction rests on an experiment.
It tells an agent (or you) which model fits a panel, a classification, a regression or a single time series. It also covers how to explore the
data step by step, how to tune the few settings that matter, and what the models cannot do. It also ships wrappers whose guards refuse the
known traps: leaks, positional probability reads, scores without a baseline, and Apple-GPU dtype failures.

Every line of the skill ends with the claim it rests on. A claim is verified, refuted or narrowed by experiments on seeded synthetic data,
and the build drops any line whose claim lost its status. Today that is **48 verified, 7 refuted, 3 mixed and 10 untested** claims. Nine of
the untested ones need a NIM server, and one (large against small model size) was inconclusive.

**Open the manual:** [`skills/kumo/manual.html`](skills/kumo/manual.html). Download it and open it in a browser. It holds the whole skill
laid out for people: the route, the steps by data type, the tuning protocol, five runnable examples with their recorded output, the
tools, the guards and the evidence table.

## What is in here

| Path | What it is |
| --- | --- |
| [`skills/kumo/`](skills/kumo) | **The skill.** `SKILL.md` (the entry point an agent loads), `reference/*.md` (one file per topic), `tools/` (guarded wrappers), `examples/` (one runnable script per data type, plus tuning), `manual.html` (the same, for people) |
| [`.specs/kumo/`](.specs/kumo) | **The evidence.** Claims, experiment specs, append-only result records, the harness that runs them, the sources the skill is compiled from, [`RESULTS.md`](.specs/kumo/RESULTS.md) and [`RUNBOOK.md`](.specs/kumo/RUNBOOK.md) |
| `.claude/skills/kumo-data-science/` | NVIDIA's official skill for *fine-tuning* with the `kumo-engine` package (vendored, unmodified) |
| `.claude/skills/kumo-experiments/`, `bin/`, `lib/`, `experiments/`, `docs/kumo-engine/` | A Claude Code workspace for Kumo Engine experiments (see the end of this page) |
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
import tabular as T
xc, yc, xq = T.tables(ctx, qry, feats, "y", overrides={"line": "categorical"}, device="mps")
q = T.regress(xc, yc, xq, seed=0, device="mps")          # 999 quantiles, q001..q999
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

## What the experiments found

These are the lessons that change what you do. The numbers come from 10 seeds per experiment, and each one is in
`skills/kumo/reference/explore.md` and `tune.md` with its claim.

- **Panels.** Pooled Kumo Tabular beat a linear ridge in 19 of 20 seeds. It did not beat a ridge given the true nonlinearity, and on fresh
  seeds it missed badly in 3 of 10. Always fit the strong baseline too.
- **The data matters more than the settings.** Context length moved the RMSE from 0.0368 (last 10 quarters) to 0.0281 (all 84 quarters).
  Model size and the number of estimators each moved it by about 2 percent or less.
- **Tuning.** Picking size and estimators on a validation block did not beat the defaults: better in 4 of 10 panels, worse in 4. On one seed
  the pick scored 0.0463 against 0.0302 for the default. Picking on the test rows would have flattered the score by 4.5 percent on average.
  Keep the defaults (large, 1 estimator, all history) unless a setting wins clearly.
- **Classification.** Kumo Tabular on as-of features scored AUROC 0.764 against 0.754 for gradient boosting.
  - Duplicating positive rows to rebalance cut AUROC to 0.661, and the mean probability fell from 0.084 to 0.004.
  - A planted undated column inflated AUROC to 0.854; the guard catches it.
- **Linked tables.** Flat Kumo Tabular on as-of features beat in-process Kumo Relational: AUROC 0.760 against 0.704.
- **One long series.** Chronos-2 without covariates had the lowest MASE on every seed: mean 0.80 against 0.95
  for ETS, 1.17 for a seasonal-naive forecast and 1.68 for Kumo Forecast. So the skill routes a single series
  to Chronos-2, next to both baselines.
  - Kumo Forecast lost to both baselines; it returns points only and ignores future covariates.
  - Chronos-2 followed a future covariate path by about its true size.
  - A past covariate with no future path still helped when it led the series: shifted by the lead found on the
    history (`forecast.chronos2_lead()`), backlog cut Chronos-2's mean MASE from 0.80 to 0.68 (9 of 10 seeds);
    an unrelated covariate was gated out on 9 of 10 seeds.
- **Apple silicon.** Kumo Tabular on `device="mps"` matches CPU and runs several times faster. Kumo Forecast is CPU-only, because `sdm`
  casts to float64 inside it. Float64 columns must be cast to float32. The relational model needs `PYTORCH_ENABLE_MPS_FALLBACK=1`.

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
| **Opus + skill v4 (current)** | **34.0** | 0 | **4** | **1.32M** | **$1.99** | **39** | **0** | **5** |
| Haiku, grep only | 16.0 | 4 | 3 | 8.06M | $0.23 | 170 | 7.5 | 14 |
| Haiku + skill v1 | 32.6 | 0.5 | 3 | 3.56M | $0.12 | 96 | 3 | 7 |
| **Haiku + skill v4 (current)** | **33.2** | 0 | **4** | **3.05M** | **$0.11** | **80** | **1** | **7** |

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
- **The blind-agent test.** Fresh agents given only the skill scored 7/7 on both test prompts (a revenue scenario and a vendor-risk
  ranking). That ran on an earlier build, before the examples, exploration and tuning guides; `RESULTS.md` says to rerun it before quoting the
  score for this build.
- **`check_skills.py`** was not available. `lint.py` checks its known rules (body length, root markdown, front matter).

## The Kumo Engine experiments workspace

The repository also holds a Claude Code workspace for **Kumo Engine**, NVIDIA's open engine for training graph models on relational data
(github.com/NVIDIA/kumo-engine). It is separate from the skill above. Open a session in the repository root; `CLAUDE.md` briefs it, and two
project skills load on demand: NVIDIA's `kumo-data-science` and this workspace's `kumo-experiments` (PLAN → runs → compare → RESULT).

| Command | Does |
| --- | --- |
| `bin/kumo-env-check` | Is the engine importable, on which device, with which scratch and skill build |
| `bin/kumo-exp new <slug>` / `list` / `show E001` / `compare E001 E002` / `index` | Experiments and runs |
| `bin/kumo-docs <regex>` / `--map` / `--src <regex>` / `--refresh` | Grep the docs snapshot, skill and engine source |
| `bin/kumo-setup` | Install kumo-engine from PyPI with the matching skill (Linux x86_64 today; macOS from the next release) |
| `bin/kumo-build-from-source [ref]` | Build and install kumo-engine on a Mac from the repository |
| `python3 tests/test_kumo_exp.py` | End-to-end test of the recorder and CLI (no Kumo needed) |

Paths shared by every session are in `kumo.env`. Inputs, outputs, scratch and virtual environments stay out of git.

## Licences

`.claude/skills/kumo-data-science/` and `docs/kumo-engine/` are copied from NVIDIA's kumo-engine repository and documentation (Apache-2.0).
Nvidia publishes the model weights under OpenMDW-1.1 (Kumo Tabular, Kumo Relational) and Apache-2.0 (Kumo Forecast); `ops.md` has the
details. The rest of this repository has no licence file yet.
