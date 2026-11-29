# Kumo_skill

An agent skill for **NVIDIA's open structured-data models**. It covers Kumo Tabular, Kumo Forecast, Kumo Relational and Chronos-2 from
`structured-data-models` 0.3.0, plus `kumo-relational-client` 1.0.2 for PQL. The skill is built so that every instruction rests on an experiment.
It tells an agent (or you) which model fits a panel, a classification, a regression or a single time series. It also covers how to explore the
data step by step, how to tune the few settings that matter, and what the models cannot do. It also ships wrappers whose guards refuse the
known traps: leaks, positional probability reads, scores without a baseline, and Apple-GPU dtype failures.

Every line of the skill ends with the claim it rests on. A claim is verified, refuted or narrowed by experiments on seeded synthetic data,
and the build drops any line whose claim lost its status. Today that is **42 verified, 7 refuted, 3 mixed and 10 untested** claims. Nine of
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
| `timeseries.py` | one 700-week series with a leading covariate | the history guards, rolling-origin MASE against seasonal naive and ETS, tuning `alpha`, a Chronos-2 scenario |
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
- **One long series.** Kumo Forecast lost to both a seasonal-naive forecast and ETS on MASE (1.68 against 1.17 and 0.95).
  - It returns points only and ignores future covariates.
  - Chronos-2 followed a future covariate path by about its true size.
- **Apple silicon.** Kumo Tabular on `device="mps"` matches CPU and runs several times faster. Kumo Forecast is CPU-only, because `sdm`
  casts to float64 inside it. Float64 columns must be cast to float32. The relational model needs `PYTORCH_ENABLE_MPS_FALLBACK=1`.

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
