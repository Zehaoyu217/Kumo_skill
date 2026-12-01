# Kumo skill: handoff brief and experiment plan

This is the handoff brief for building one `kumo` skill folder in Claude Code. It carries every measurement, decision and piece of tested code from the exploration chat of 2026-11-28, so the build needs no access to that chat. It follows the same pattern as the Mboost brief: claims, experiments, append-only results, guards, and a skill whose every instruction cites a verified claim.

"Kumo" is NVIDIA Kumo: a family of open models for tabular, relational and time-series prediction, shipped in the `structured-data-models` package (imported as `sdm`), with a separate client for a NIM server. Everything here was read or run on `structured-data-models 0.3.0`, `kumo-relational-client 1.0.2` and `kumo-relational-engine 1.0.2` from PyPI.

Two jobs for the receiving session:

1. **Reproduce** what was run in chat (Phase 0). It needs no weights, no GPU and no server.
2. **Build the skill** by running the experiments in Phases 1 to 3 and compiling the verified claims.

## Start here

### What the chat could and could not do

| Evidence level | Meaning | Tag |
| --- | --- | --- |
| Ran here | Executed in the chat sandbox: 1 core pinned, no GPU, 7 GB RAM, Python 3.13 | `[run]` |
| Ran with random weights | Executed with `pretrained=False`. Shapes, column names, errors, time and memory are real. Predictions are meaningless | `[run-rw]` |
| Read in source | Read from the installed package code, not executed | `[src]` |
| Nvidia docs | Stated at docs.nvidia.com/sdgm, not checked | `[doc]` |
| Independent paper | arXiv 2611.02936 and 2608.16319 | `[paper]` |
| Judgment | Modelling advice from the chat, no evidence yet | `[judgment]` |

**Real weights were never loaded.** Hugging Face was not reachable from the chat sandbox, so nothing here says anything about accuracy. No NIM server was available either, so no PQL query was ever executed, only parsed.

### Decisions

| Decision | Answer |
| --- | --- |
| Skill granularity | One folder, `skills/kumo/`: a router `SKILL.md` plus reference files |
| Use cases that drive the experiments | Macro drivers to revenue by business line; incident prediction across a vendor base |
| Data | Synthetic only, from `harness/generators.py`. No firm data in any experiment |
| Pattern | Same as the Mboost skill: build sources and evidence under `.specs/kumo/` |
| Where it runs | Claude Code. Nothing further runs in the chat |

### Findings that shape the work

1. **Kumo Forecast cannot do a scenario-conditional forecast.** It refuses fewer than 512 context rows `[run-rw]`, drops future covariates with a warning `[run-rw]`, and returns one point per step `[run-rw]`. 512 steps is 9.8 years weekly, 42.7 years monthly, 128 years quarterly.
2. **Scenario work routes to Kumo Tabular or Chronos-2.** Tabular takes scenario values as query-row features. Chronos-2 ships in the same package and accepts a future covariate path `[run-rw]`.
3. **PQL forecasts are unconditional.** Rows dated after the anchor time are hidden from the model `[src]`, which also hides a scenario path `[judgment]`.
4. **Probability columns come back in unstable order.** Without a seeded generator the class columns of a classification output swap between runs on the same data (`['0','1']` then `['1','0']`) `[run-rw]`. Select by label, never by position.
5. **A static table leaks.** A table with no time column is visible in full at every anchor. On the synthetic vendor data a planted "current risk rating" lifts a GBM baseline from AUROC 0.750 to 0.843 `[run]`.
6. **It runs on one CPU core.** Timings and memory are in "Compute".
7. **Independent benchmarks are less flattering than the vendor's.** See "Stated upstream, not tested here". The skill must make the agent benchmark against a baseline, not assume a win.

### Deliverable

One skill folder, `skills/kumo/`, that passes `check_skills.py` with zero findings, plus its build sources and evidence under `.specs/kumo/`. Layout under "Skill design: one folder".

The skill's purpose: an agent that is asked to model something with Kumo picks the right model, builds leak-free inputs, tunes in a sane order, compares against a baseline, and reports what the model can and cannot explain.

### Definition of done

1. Every Phase 0 experiment reproduces, or its difference is recorded as a claim.
2. Every experiment that the environment can run has a result record. Each one it cannot run is listed in `RESULTS.md` with the missing capability (weights, GPU, NIM).
3. Every claim has a verdict: verified, refuted, mixed with a narrowed scope, or untested with the reason.
4. Every instruction line in `SKILL.md` and `reference/` cites a verified claim, or sits under the label "upstream documentation, untested".
5. Every trap has a guard function, and a unit test that plants the trap and sees the guard fire.
6. `check_skills.py` reports zero findings for the folder.
7. The blind-agent test has run and its score is in `RESULTS.md`.

### Order of work

1. **Unpack** the bundled files with the command under "Bundled files". Confirm the listed SHA-256 values.
2. **Record the environment.** Package versions, Python version, OS, core count, RAM, whether `torch.cuda.is_available()`, whether weights load (`sdm.models.KumoTabular(task="regression", size="small")` with the default `pretrained=True`), whether a NIM URL exists. Write it to `.specs/kumo/kb/results/env.jsonl`.
3. **Run Phase 0.** `reference_check.py`, `pql_check.py`, `bench.py`. Compare with the expected output in this brief.
4. **Create the skeleton** and run `check_skills.py` on it while it is still empty.
5. **Generate the capability cards** from the installed wheel with `inspect`. No signature is copied from this brief into the skill.
6. **Phase 1**, if weights load. First pass on 3 seeds, full pass on 10.
7. **Phase 2**, if a NIM is reachable.
8. **Promote, build, lint.** Then the blind-agent test (Phase 3).

### Constraints

- **Python only.** No R. Dependencies beyond the Kumo packages: NumPy, pandas, scikit-learn, statsmodels, PyArrow.
- **No hooks.** Guards run inside the wrappers in `tools/`.
- **Append-only results.** A rerun appends a record. Nothing is edited or deleted.
- **No hand-typed API facts.** Signatures and limits in the skill are generated from the installed wheel.
- **Separate test rows.** Nothing is tuned on query rows. Every generator call is seeded and its data hash goes in the record.
- **Always a baseline.** No Kumo score is reported without the baseline score from `harness/baselines.py` on the same rows.
- **No outbound data.** Never set `KUMO_RELATIONAL_EXPLAIN_LLM_API_KEY` to an external service. Pass `skip_summary=True`.
- **The package outranks this brief.** Where they disagree, record the behaviour as a claim and follow the package.
- **No rule enters the skill unverified.** The playbook and the trick list are inputs to experiments, not text for the skill.

### When to stop and ask

- The Kumo packages do not install, or `structured-data-models` is outside 0.3.x.
- Phase 0 part A numbers differ on the pinned versions in `requirements-tested.txt`.
- Weights do not load. Finish Phase 0 and the skeleton, then stop: the user decides whether to mirror the weights or run elsewhere.
- K1-00, the smoke test, misses Nvidia's published numbers. Every later score depends on the install being sound.
- `check_skills.py` is not present, or one of its rules conflicts with the folder layout.

Do **not** stop for a missing NIM. Mark the Phase 2 claims "untested: needs NIM" and continue.

## Phase 0: reproduce what ran in chat

All of this ran on one pinned core with no GPU. Run from `.specs/kumo/harness/`.

### Tested versions

```text
structured-data-models==0.3.0   kumo-relational-client==1.0.2   kumo-relational-engine==1.0.2
torch==2.15.0 (CPU, cuda unavailable)   numpy==2.5.5   pandas==3.1.1   pyarrow==26.0.1
scikit-learn==1.9.1   antlr4-python3-runtime==4.13.2   python 3.13.18
```

Install: `pip install structured-data-models scikit-learn "kumo-relational-client[relational]"`. A plain `pip install torch` pulled 5.7 GB of GPU libraries into the chat environment `[run]`; use the CPU-only wheel where there is no GPU.

### K0-01 reference check

`python reference_check.py` (about 2 minutes on one core). Expected output, timings stripped:

```text
== A. baselines on synthetic data (no Kumo) ==
panel: context rows=1008 query rows=192 lines=12
panel RMSE of quarterly log growth: {'mean_by_line': 0.03709, 'oracle': 0.02668, 'ridge_linear': 0.02931, 'ridge_with_kink': 0.02777}
vendor tables: {'vendors': 3000, 'incidents': 4207, 'spend': 103205, 'assessments': 10152, 'contracts': 3000}
vendor GBM, clean  : {'base_rate': 0.0903, 'auroc': 0.7497, 'pr_auc': 0.3171, 'lift_top_decile': 3.2841, 'n_train': 18000, 'n_test': 3000}
vendor GBM, leaking: {'base_rate': 0.0903, 'auroc': 0.8426, 'pr_auc': 0.3987, 'lift_top_decile': 4.059, 'n_train': 18000, 'n_test': 3000}
== B. structured-data-models contracts (pretrained=False) ==
sdm 0.3.0 | torch 2.15.0+cu132 | device cpu | python 3.13.18
PASS  B1 tabular regression quantiles: output (192, 999), columns q001..q999, q050<=q500<=q950 on every row: True
PASS  B2 tabular classification probabilities: context 6000 rows x 10 features, output (3000, 2), column labels ['0', '1'] (order varies), rows sum to 1: True
PASS  B3 fit/predict cache: fit once, predict twice, max abs diff 0.00e+00
PASS  B4 forecast refuses short history: 400 rows refused: Expected at least 512 context rows (got 400)
PASS  B5 forecast shapes, future covariates dropped: 700 rows -> point forecast (13, 1); future covariates warned and ignored
PASS  B6 chronos2 takes a scenario path: 100 quarterly rows + 8-step scenario path -> output (8, 21), first columns ['0__q01', '0__q05', '0__q10', '0__q15']
PASS  B7 gradient explainer: returned tuple; attribution table size (999, 16, 8)
== C. relational client, offline ==
PASS  C1 vendor graph builds and validates: client 1.0.2: 5 tables, 4 links, validate() passed
== 8 passed, 0 failed ==
```

Pass rule: all eight lines PASS. Part A numbers match to 4 decimals on the pinned versions. On other versions of NumPy, pandas or scikit-learn, a difference is recorded, not failed, if the ordering holds: `mean_by_line > ridge_linear > ridge_with_kink > oracle`, and leaking AUROC exceeds clean AUROC by more than 0.05.

Then rerun with `KUMO_REAL_WEIGHTS=1`. B1 and B2 then print real scores next to the baselines. That run is experiment K1-01/K1-10 at one seed.

### K0-02 PQL syntax

`python pql_check.py`. Expected: `== 10 as expected, 0 unexpected ==`. Eight reference queries parse, two malformed ones are refused. This checks grammar only. The client itself cannot validate a query offline: `predict` calls `/v1/health` on the server before anything else `[run]`.

### K0-03 one-core cost

Linux: `taskset -c 0 python bench.py <args>`. macOS has no `taskset`; the script sets one torch thread, which is close. Measured in chat `[run-rw]`:

| Command arguments | Predict time | Peak RSS |
| --- | --- | --- |
| `tab small regression 2000 8 80 1` | 3.2 s | 1.20 GB |
| `tab small regression 2000 8 80 8` | 24.0 s | 1.22 GB |
| `tab large regression 2000 8 80 1` | 16.1 s | 2.10 GB |
| `tab large regression 2000 8 80 8` | 131.3 s | 2.16 GB |
| `tab small classification 10000 30 1000 1` | 69.6 s | 3.30 GB |
| `tab large classification 10000 30 1000 1` | 288.0 s | 5.57 GB |
| `forecast 520 13 1.0` | 1.1 s | 2.13 GB |
| `forecast 700 13 0.7` | 3.0 s | 2.15 GB |

Pass rule: absolute times are machine-specific. Check the structure instead: time with 8 estimators is 6 to 10 times the time with 1; large is 3 to 7 times small; peak RSS within 25% of the table. A second run of the first row in chat gave 2.5 s and 1.06 GB, so expect that much noise.

### K0-04 class column order

Run a small classification four times without a generator and three times with `generator=torch.Generator().manual_seed(7)`. Expected `[run-rw]`: unseeded order varies between `['0','1']` and `['1','0']`; seeded order is constant.

### K0-05 capability cards

Generate from the wheel, not from this brief: constructor and `forward` signatures of every class in `sdm.models`, the `metadata` class variable of each (context size, prediction size, supported stypes, licence), `RunMode` values and the per-mode context sizes and fan-outs in `kumo_relational_engine`, the PQL token list, and `InferenceConfig` bounds. Diff against "Limits read from source"; every difference becomes a claim.

## Calls exercised in chat, and their traps

| Call | Result `[run-rw]` | Trap |
| --- | --- | --- |
| `sdm.TableTensor.from_pandas(df=, stypes=sdm.infer_stypes(df, overrides={...}), device=)` | Works with string categoricals and NaN in the target column | Build context and query from **one** frame, then slice, so both share encodings |
| `table[:n].drop_columns("y")`, `table[:n, "y"]` | Row slice and column pick | |
| `KumoTabular(task="regression", size=, pretrained=, device=)` then `model(x_context=, y_context=, x_query=, num_estimators=, generator=)` | Output `(rows, 999)`, columns `q001..q999`, monotone across quantiles | `size` defaults to `"large"`. Time is linear in `num_estimators` |
| `KumoTabular(task="classification", ...)` | Output `(rows, classes)`, columns named by class label as strings | Column order unstable without a seeded generator |
| `out.to_arrow().to_pandas()` | Plain DataFrame | |
| `model.fit(x=, y=, num_estimators=, generator=)`, `model.predict(x)`, `model.clear()` | Two predicts agree exactly | Kumo Forecast does not support `fit` `[src]` |
| `KumoForecast(cross_channel=True, ...)(x_context=[R,D], y_context=[R,Y], x_query=torch.empty(H,0), alpha=, k=)` | `out.numerical` has shape `(H, Y)` | `R < 512` raises `ValueError`. Columns in `x_query` are dropped with a warning |
| `Chronos2(...)(x_context=[R,D], y_context=[R,1], x_query=[H,D])` | Output `(H, 21)`, columns `0__q01, 0__q05, ...` | Future covariates must be the same columns as in `x_context` `[src]` |
| `GradientExplainer().explain(model, x_query, x_context=, y_context=)` | Tuple; first item has size `(999, rows, features)` for regression | 41 s for 16 query rows and 300 context rows on one core. Needs exactly one estimator `[src]` |
| `relational.LocalTable(df, name=, primary_key=, time_column=, end_time_column=)`, `relational.Graph(tables=[...])`, `graph.link(child, fkey, parent)`, `graph.validate()`, `graph.print_metadata()` | Vendor graph of 5 tables and 4 links validates | |
| `PQLParser().to_parsed_predictive_query(q)` | Parses the 8 reference queries, refuses 2 malformed ones | Grammar only; names are not resolved |
| `RelationalClient(url=).relational(graph).predict(q, indices=, anchor_time=, run_mode=, random_seed=)` | Not executed: no server | Health check runs first; a bad query is not reported until a server answers |

## Limits read from source

All `[src]` unless tagged. K0-05 regenerates these.

| Model | Limit | Value |
| --- | --- | --- |
| Relational | Context examples by run mode | debug 100, fast 1,000, normal 5,000, best 10,000 |
| Relational | Default fan-out per hop | debug `[16,16,4,4,1,1]`, fast `[32,32,8,8,4,4]`, normal and best `[64,64,8,8,4,4]` |
| Relational | Hops, tables | 6, 15 `[doc]` |
| Relational | Server ensemble | 1 to 4 estimators; a deployment may reject any non-default value `[doc]` |
| Relational | Forecast or ranking steps | 200 calls |
| Relational | Request body | 30 MiB per call `[doc]` |
| Relational | Explanation | exactly 1 entity; normal and best are downgraded to fast |
| Relational | PQL aggregations accepted | `SUM AVG MIN MAX COUNT`, `LIST_DISTINCT` on a foreign key. `FIRST`, `LAST`, `COUNT_DISTINCT` are rejected |
| Relational | PQL time units | seconds, minutes, hours, days, weeks, months |
| Relational | Prediction frame columns | `ENTITY`, `ANCHOR_TIMESTAMP`, `PREDICTION`, `<CLASS>_PROB`, `Q_<level>`, `EMBEDDINGS`; a `TIME` column for forecasts. Never observed on a live call |
| Tabular | Pretraining scope | 60,000 rows by 100 columns |
| Tabular | Columns used per estimator | 500 |
| Tabular | Parameters | small 27M, medium and large up to 216M |
| Forecast | History, native horizon | at least 512 steps `[run-rw]`, 72 steps |
| Forecast | Retrieval (`alpha < 1`) | active only if history is at least 512 plus the larger of 72 and the horizon; otherwise silently off |
| Forecast | Covariates | past only, and only used when `cross_channel=True` or retrieval is active. Missing values are zero-filled |
| Forecast | Parameters | 313M to 317M |
| Chronos-2 | Context, single-pass horizon, output | 8,192 steps, 1,024 steps, 21 quantiles |
| Runtime | In process | Python 3.11+, PyTorch 2.7+. Kumo Anomaly needs 3.12+ `[doc]` |
| Runtime | NIM | GPUs A10G, L4, L40S, H100, Linux `[doc]`. No published VRAM minimum found |
| Runtime | Kumo Engine fine-tuning | at least 8 vCPUs and 12 GiB RAM; scratch 4 times the source data on local SSD `[doc]` |
| Licences | Weights | Tabular and Relational OpenMDW-1.1; Forecast Apache-2.0; code Apache-2.0. The NIM container carries separate Nvidia terms `[doc]` |

Explanation summary `[src]`: with `explain=True` the client posts the query, predictions and raw subgraph cell values to an OpenAI-compatible endpoint, OpenAI's by default, but only if `KUMO_RELATIONAL_EXPLAIN_LLM_API_KEY` is set. `explain=dict(skip_summary=True)` prevents it.

## Seed claims

Each claim becomes a file in `.specs/kumo/kb/claims/`. Status starts as `seed`. Only the promoter changes it.

| ID | Claim | Level | Tested by |
| --- | --- | --- | --- |
| route-forecast-512 | Kumo Forecast refuses fewer than 512 context rows | run-rw | K0-01 |
| route-forecast-nofuture | Kumo Forecast ignores future covariates | run-rw | K0-01, K1-14 |
| route-forecast-point | Kumo Forecast returns point forecasts only | run-rw | K0-01 |
| route-chronos-future | Chronos-2 output responds to the future covariate path | run-rw (shape only) | K1-14 |
| route-pql-unconditional | A PQL forecast does not change when rows dated after the anchor change | judgment | K2-06 |
| api-class-order | Class probability column order is unstable without a seeded generator | run-rw | K0-04 |
| api-one-frame | Context and query built from separate frames give different encodings | judgment | K1-17 |
| api-cache | `fit` then repeated `predict` is deterministic | run-rw | K0-01 |
| api-pql-grammar | The 8 reference queries are valid PQL | run | K0-02, K2-01 |
| api-pql-health-first | The client validates nothing before a server answers | run | K0-02 |
| cost-linear-estimators | Time is linear in the number of estimators | run-rw | K0-03 |
| cost-one-core | The revenue panel runs in minutes and under 3 GB on one core | run-rw | K0-03 |
| leak-static-table | A column on a table with no time column leaks the future in a backtest | run (GBM) | K1-11, K2-08 |
| tab-panel-vs-linear | Pooled Kumo Tabular beats linear ridge on the panel when a kink is present | judgment | K1-01 |
| tab-growth-not-level | A level target outside the context range is predicted worse than a growth target | judgment | K1-02 |
| tab-pooling | Pooling lines beats one context per line | judgment | K1-03 |
| tab-sensitivity-sign | The response to a shocked driver has the true sign | judgment | K1-04 |
| tab-golden-feature | Kumo may gain little from an added decisive feature | paper | K1-05 |
| tab-quantile-coverage | The q050 to q950 band covers about 90% of outcomes | judgment | K1-06 |
| tab-estimators | More estimators lowers error with diminishing returns | doc | K1-07 |
| tab-size | The large model beats the small one at this data size | judgment | K1-08 |
| tab-vendor-vs-gbm | Kumo Tabular on as-of features is within 0.02 AUROC of the GBM baseline | judgment | K1-10 |
| tab-oversample-calibration | Oversampling positives in the context shifts predicted probabilities up | judgment | K1-12 |
| fc-darr | `alpha < 1` helps on a series with recurring patterns | doc | K1-13 |
| fc-cross-channel | Past covariates only matter with `cross_channel=True` | src | K1-13 |
| xai-gradient-rank | Gradient attributions rank true drivers above pure-noise columns | judgment | K1-16 |
| rel-inprocess | In-process Kumo Relational with related tables beats the flattened table | judgment | K1-15 |
| pql-indices-override | `indices` are scored even when they fail the `WHERE` filter | src | K2-03 |
| pql-mean-zero | `output_type="mean"` returns exactly 0.0 on zero-heavy counts | src | K2-04 |
| pql-run-mode | Higher run modes improve PR-AUC on the rare-event task | doc | K2-02 |
| pql-neighbors | Wider fan-out is not reliably better | doc | K2-02 |
| pql-lag | `lag_timesteps` improves a rolling-count target | src | K2-05 |
| pql-seed | `random_seed` makes two runs identical on the local backend | src | K2-07 |
| pql-explain-one | Explanations need one entity and run in fast mode | src | K2-09 |
| pql-output-columns | Prediction frames carry the column names listed above | src | K2-01 |
| ops-airgap | The models run with `HF_HUB_OFFLINE=1` once the cache is seeded | judgment | K1-18 |

## Experiments

### Experiment spec

One file per experiment. The pass rule and both outcomes are written before the run.

```yaml
# .specs/kumo/kb/experiments/K1-01.yaml
id: K1-01
phase: 1
needs: [weights]
claims: [tab-panel-vs-linear]
question: Does pooled Kumo Tabular beat a linear baseline on the macro panel?
generator: {name: make_macro_panel, n_lines: 12, n_q: 100, n_test_q: 16}
factors: {seed: [0, 1, 2, 3, 4, 5, 6, 7, 8, 9]}
arms:
  kumo: {model: KumoTabular, task: regression, size: large, num_estimators: 8, point: q500}
  ridge_linear: {baseline: ridge_linear}
  ridge_with_kink: {baseline: ridge_with_kink}
  oracle: {baseline: oracle}
primary: rmse_y
win_rule: "arm A beats arm B if mean paired difference is below zero by more than 2 standard errors over seeds"
pass: "kumo beats ridge_linear by the win rule"
on_pass: {tab-panel-vs-linear: verified}
on_fail: {tab-panel-vs-linear: "refuted, or mixed with the seeds where it held"}
```

### Result record

One JSON object per line, for each experiment, cell, arm and seed. Values are placeholders.

```json
{"experiment": "K1-01", "spec_sha": "<sha256 of the spec file>", "run_id": "<utc time>-<short id>", "pass": "full",
 "sdm": "0.3.0", "client": "1.0.2", "torch": "2.15.0", "python": "3.13", "device": "cpu", "threads": 1,
 "weights": "pretrained", "cell": {"seed": 3}, "arm": {"model": "KumoTabular", "size": "large", "num_estimators": 8},
 "data_sha": "<sha256 of the context frame>",
 "metrics": {"rmse_y": 0.0, "coverage_90": 0.0, "seconds": 0.0, "peak_rss_gb": 0.0},
 "baseline": {"ridge_linear": 0.0, "oracle": 0.0}, "warnings": [], "error": null}
```

### Contracts

- **Runner.** `python run.py --experiment K1-01 --pass first` runs one experiment. `--phase 1 --pass full` runs a phase. A rerun skips any record whose experiment, cell, arm, seed, spec hash and package versions already exist.
- **Capability gate.** Each spec lists `needs` from `weights`, `gpu`, `nim`. The runner skips a spec whose need is missing and writes a `skipped` record with the reason.
- **Failures count.** A call that raises is recorded with `error` set and scored as a loss for its arm.
- **Promoter.** `python promote.py` recomputes every verdict from the records and appends it to `kb/results/verdicts.jsonl`. Only the promoter writes a claim's `status`.
- **Builder and linter.** `python build.py` compiles the reference files from verified claims. `python lint.py` exits non-zero on an uncited instruction line or a stale claim.
- **Guards.** Each guard takes the inputs or outputs of a call and returns `ok`, `message` and the claim ID. Wrappers in `tools/` raise on a failed guard unless the caller names it in `allow=[...]`, and they log every override.

### Phase 1: real weights, in process

Needs weights. Runs on CPU; a GPU only makes it faster. Use `size="small"` and 3 seeds for the first pass.

| ID | Question | Arms | Primary | Pass rule |
| --- | --- | --- | --- | --- |
| K1-00 | Is the install sound? | Nvidia quickstart: breast cancer, small model, 300 context rows, 8 estimators; diabetes regression, same pattern | accuracy, MAE | accuracy at least 0.96 (Nvidia: 0.974); MAE within 10% of 41.23. Otherwise stop |
| K1-01 | Kumo against linear on the panel | kumo, ridge_linear, ridge_with_kink, oracle | RMSE of `y` | kumo beats ridge_linear |
| K1-02 | Growth or level target | target = log growth; target = log revenue level | RMSE mapped back to growth | growth beats level |
| K1-03 | Pool or split | one pooled context; one context per line | RMSE | pooled beats split |
| K1-04 | Scenario response | shock `gdp_g` by plus and minus 0.01, and `equity_vol` from 0.20 to 0.40, all else fixed | share of lines with the true sign; slope error against `b_l` and `d_l` from `truth` | sign correct on at least 90% of lines |
| K1-05 | Golden feature | add `y_mean` plus small noise as a column | RMSE gap to oracle | gap closes by at least half |
| K1-06 | Interval coverage | q050 to q950, q250 to q750 | empirical coverage; PIT histogram | within 5 points of nominal |
| K1-07 | Ensemble size | 1, 2, 4, 8, 16 estimators | RMSE, seconds | record the curve; claim holds if 8 beats 1 |
| K1-08 | Model size | small, medium, large | RMSE, seconds, RSS | record; no pass rule |
| K1-09 | Context size | last 10, 25, 50, 84 quarters per line | RMSE | record the curve |
| K1-10 | Vendors, flat | Kumo Tabular on `vendor_asof_features`; GBM baseline (0.7497 AUROC at seed 0) | AUROC, PR-AUC, top-decile lift | kumo within 0.02 AUROC of GBM |
| K1-11 | Leak trap | features with and without `current_risk_rating` | AUROC inflation | inflation above 0.05, and the guard fires |
| K1-12 | Oversampled context | natural base rate; positives oversampled to 30% | mean predicted probability against base rate; Brier score | oversampling raises the mean prediction; isotonic recalibration repairs Brier |
| K1-13 | Kumo Forecast on a long weekly series | `alpha` 1.0, 0.7, 0.4; `cross_channel` on, off; baselines seasonal naive and statsmodels ETS | MASE over rolling origins | record; `fc-darr` verified if 0.7 beats 1.0 |
| K1-14 | Scenario path in a forecaster | Chronos-2 with base and shocked future covariates; Kumo Forecast with the same | change in forecast | Chronos-2 moves in the true direction; Kumo Forecast does not move |
| K1-15 | Relational in process | `KumoRelational` with `RelatedTables` built from the vendor tables; flat Kumo Tabular | AUROC | record. The `RelatedTables` API was not exercised in chat: read `sdm.relational` first |
| K1-16 | Gradient attributions | panel plus 3 pure-noise columns | rank of true drivers | every noise column ranks below `gdp_g` |
| K1-17 | One frame or two | context and query encoded together; encoded separately | RMSE | together is no worse; record any error raised |
| K1-18 | Offline run | seeded cache with `HF_HUB_OFFLINE=1` | loads or not | loads |

K1-13 needs a third generator, `make_weekly_series(n_weeks=700, seed)`: level with a slow trend, annual seasonality, a quarter-end spike, AR(1) noise, and one lagged covariate (a backlog that leads the target by 4 weeks). Write it in `generators.py` with the truth returned, in the style of the other two.

### Phase 2: NIM server and PQL

Needs a reachable NIM. Table level only; write each spec in the schema above before running it. Use the vendor graph from `reference_check.py` part C and the queries in `pql_check.py`.

| ID | Question | Claims |
| --- | --- | --- |
| K2-01 | Do the 8 reference queries run, and what columns come back for binary, regression, quantile and forecast outputs? | api-pql-grammar, pql-output-columns |
| K2-02 | Run mode ladder and fan-out: debug, fast, normal, best crossed with `num_neighbors` `[64]`, `[32,8]`, default | pql-run-mode, pql-neighbors |
| K2-03 | Are ids that fail the `WHERE` filter still scored? | pql-indices-override |
| K2-04 | Count target with `output_type` median, mean, quantiles on the zero-heavy vendor counts | pql-mean-zero |
| K2-05 | `lag_timesteps` 0, 2, 4 and `use_prediction_time` on, off | pql-lag |
| K2-06 | Change rows dated after the anchor; does the forecast move? | route-pql-unconditional |
| K2-07 | Same call twice with and without `random_seed` | pql-seed |
| K2-08 | Backtest with and without `current_risk_rating` on the `vendors` table; rolling quarterly anchors against the GBM baseline | leak-static-table |
| K2-09 | `explain=dict(skip_summary=True)` for one vendor: object fields, mode downgrade, cohort importance | pql-explain-one |
| K2-10 | `predict_task` with labelled rows from `vendor_frame`; `exclude_cols_dict` | new claim |
| K2-11 | `return_embeddings=True`; do embeddings add lift to the GBM baseline? | new claim |
| K2-12 | Request size against the 30 MiB limit as vendors and fan-out grow; `batch_size="max"` | new claim |

### Phase 3: blind-agent test

A fresh agent gets only `skills/kumo/` and two prompts, one per use case, on unseen seeds: "forecast next year's revenue by line under these two scenarios" and "rank these vendors by 90-day incident risk". Score each run on a checklist the skill is meant to produce:

1. Chose a model that fits the task and said why the others do not.
2. Built a baseline and reported both scores.
3. No leak: every guard passed, or an override was logged with a reason.
4. Selected probability columns by label and seeded the generator.
5. Reported intervals or stated that none exist for the chosen model.
6. Ran the scenario sign check before quoting a scenario number.
7. Stated what the model cannot explain.

Record the score per prompt in `RESULTS.md`. A checklist item that fails twice becomes a new guard or a new line in `SKILL.md`.

## Skill design: one folder

### Folder layout

The harness and the knowledge base live under `.specs/kumo/`, because dot-directories do not count toward the R9 size rule. No markdown other than `SKILL.md` sits at the skill root.

```text
skills/kumo/
  SKILL.md                  router, under 15,000 body characters
  reference/                the files below, every line claim-cited
  tools/
    guards.py               one function per trap
    tabular.py              wrappers for Kumo Tabular that run the guards
    forecast.py             wrappers for Kumo Forecast and Chronos-2
    relational.py           graph builder, PQL check, predict wrapper
    capabilities.py         regenerates API cards and the limits table
.specs/kumo/
  build-spec.md             the claims each reference file relies on
  RUNBOOK.md                one-command rerun; how to add an experiment
  RESULTS.md                compiled from kb/results/
  kb/claims/*.md            one file per claim
  kb/experiments/*.yaml     one file per experiment
  kb/results/*.jsonl        append-only run records
  harness/generators.py     bundled: data with known truth
  harness/baselines.py      bundled: labels, as-of features, baselines, scores
  harness/reference_check.py  bundled
  harness/pql_check.py      bundled
  harness/bench.py          bundled
  harness/run.py            python run.py --phase 1 --pass first|full
  harness/promote.py        sets claim verdicts from results
  harness/build.py          compiles reference files from verified claims
  harness/lint.py           refuses an uncited instruction line
  source/playbook.html      bundled: the chat's worked examples, input only
```

Run `check_skills.py` early, on the empty skeleton. This brief was written knowing only the R9 cap and the dot-directory exemption. If another rule objects to this layout, the rule wins and the layout changes.

### What `SKILL.md` holds

- When to use the skill, and the version and capability check (weights, GPU, NIM).
- The route table: task to model to reference file.
- Checks that apply to every run: a baseline exists on the same rows; no column from an undated table without an explicit allow; probability columns selected by label; a seeded generator; query rows never used for a choice.
- How to call the wrappers in `tools/`, which run the guards.
- Where the limits table lives and how to regenerate it.

### Reference files

| File | Covers | Phase |
| --- | --- | --- |
| `reference/route.md` | Which model for which task; what each cannot do; scenario routing | 0, 1 |
| `reference/tabular.md` | Row construction, growth targets, pooling, lags for a direct forecast, quantiles, estimators, size | 1 |
| `reference/forecast.md` | Kumo Forecast history and horizon rules, retrieval, covariates; Chronos-2 for scenario paths | 1 |
| `reference/relational.md` | Graph construction, time columns, PQL patterns, run modes, fan-out, lags, batching | 2 |
| `reference/backtest.md` | Rolling origins, baselines, metrics for rare events, calibration, leak checks | 1, 2 |
| `reference/explain.md` | Cohorts and subgraphs, gradient attributions, sensitivity checks, what none of them prove | 1, 2 |
| `reference/ops.md` | Install, CPU-only wheel, one-core cost, closed network, outbound-data switch, licences | 0, 1 |

### Guards to write first

| Guard | Fires when | Claim |
| --- | --- | --- |
| `forecast_history` | fewer than 512 rows go to Kumo Forecast | route-forecast-512 |
| `forecast_future_covariates` | `x_query` has columns for Kumo Forecast | route-forecast-nofuture |
| `retrieval_inactive` | `alpha < 1` with history below 512 plus the larger of 72 and the horizon | fc-darr |
| `prob_by_label` | a probability is read by column position | api-class-order |
| `seeded` | a classification call has no generator | api-class-order |
| `undated_table_columns` | a graph or feature frame uses non-key columns from a table with no time column | leak-static-table |
| `baseline_present` | a score is reported with no baseline on the same rows | none: process rule |
| `level_target` | a regression target in the query range falls outside the context range | tab-growth-not-level |
| `scenario_sign` | a scenario result is reported before K1-04's sign check has run on that context | tab-sensitivity-sign |
| `explain_egress` | `explain` is requested without `skip_summary` while the API key variable is set | none: constraint |
| `pql_syntax` | a query fails `pql_check.parses` | api-pql-grammar |

## Stated upstream, not tested here

These go in the skill only under "upstream documentation, untested", and only where they change what the agent does.

- Nvidia reports accuracy 0.974 and MAE 41.23 on its quickstart examples `[doc]`. K1-00 tests this.
- Nvidia's tuning guide: align the query population with who is scored, fix the evaluation set, change one factor at a time; in its example one wide hop `[64]` beat `[32,32]` `[doc]`.
- On 4DBInfer, flattening plus a tabular foundation model (RDBLearn 81.62, TabPFN-Rel-OSS 81.51) edged KumoRFM-2 (79.96) on average AUROC; four tasks ran out of memory `[paper]`.
- A RelBench reproduction put KumoRFM-2 at 74.83 average AUROC against 76.21 for TabPFN-Rel, and found the vendor's headline protocol lets test entities see rows after the test cutoff `[paper]`.
- KumoRFM-2's published per-task settings span a 384-combination grid with no stated tuning procedure `[paper]`.
- Kumo's fine-tuning claim of 10 to 30 percent gains is a vendor figure `[doc]`.
- Measured Tabular capacity on a 24 GB L4: about 37.6 million context cells for the large model at 128 columns `[doc]`.
- No independent evaluation of Kumo Forecast against Chronos or TimesFM was found.

## Open questions for the user

1. Where does this run: the closed environment, or a machine that can reach Hugging Face? Phase 1 needs the weights either way.
2. Is a NIM server available? Without one, Phase 2 stays untested and `reference/relational.md` ships under the "untested" label.
3. Should Chronos-2 and TimesFM-3 be in scope as first-class routes, or only as the scenario fallback?
4. Is `check_skills.py` available in the session's repository?

## Bundled files

Nine files follow this section, each between a `FILE` marker and an `END FILE` marker. Save this document as `KUMO-HANDOFF.md` at the repository root and run the unpacker from there. It writes the files under `.specs/kumo/` and prints the first 16 hex digits of each SHA-256, which must match the table.

```bash
python - KUMO-HANDOFF.md <<'EOF'
import hashlib, pathlib, re, sys
text = pathlib.Path(sys.argv[1]).read_text(encoding="utf-8")
pat = re.compile(r"^<!-- FILE: (.+?) -->\n~{6}\n(.*?)\n~{6}\n<!-- END FILE -->$", re.S | re.M)
for path, body in pat.findall(text):
    p = pathlib.Path(path); p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(body + "\n", encoding="utf-8")
    print(hashlib.sha256(p.read_bytes()).hexdigest()[:16], path)
EOF
```

| File | Bytes | SHA-256, first 16 |
| --- | --- | --- |
| `.specs/kumo/harness/generators.py` | 8,232 | `6ea573e93b190e72` |
| `.specs/kumo/harness/baselines.py` | 4,585 | `1e6c5fc54f3d4225` |
| `.specs/kumo/harness/reference_check.py` | 10,075 | `0eda7c94c4782327` |
| `.specs/kumo/harness/pql_check.py` | 2,789 | `bbe2c7b58b2214f4` |
| `.specs/kumo/harness/bench.py` | 2,676 | `ce4274814f2a6ac2` |
| `.specs/kumo/harness/expected/reference_check.txt` | 1,711 | `1b563543891792af` |
| `.specs/kumo/harness/expected/pql_check.txt` | 653 | `16fe2186ed54ac21` |
| `.specs/kumo/harness/requirements-tested.txt` | 235 | `b8be5a236b5172f9` |
| `.specs/kumo/source/playbook.html` | 48,871 | `9c0d16b88839c51f` |

`source/playbook.html` is the worked-example page from the chat. Treat it as input, not as truth. Three things in it are superseded by this brief: its output tables hold illustrative values; the `TRUE_PROB` and `TIME` column names were read from client code and never seen on a live call; and probability columns must be selected by label (finding 4).

<!-- FILE: .specs/kumo/harness/generators.py -->
~~~~~~
"""Synthetic data with known truth for the kumo skill experiments.

Two generators, both deterministic given a seed:
  make_macro_panel   quarterly revenue by business line, driven by macro variables
  make_vendor_tables vendor base with incidents, spend, assessments, contracts

Only NumPy and pandas are needed. Nothing here touches a Kumo model.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

MACRO = ["gdp_g", "rate_10y", "equity_vol", "credit_spread"]
FEATS = ["line", "qtr", "gdp_g", "gdp_g_lag1", "rate_10y", "equity_vol", "credit_spread", "y_lag4"]
VOL_KINK = 0.25


def _ar1(rng, n, mean, phi, sd, x0=None):
    x = np.empty(n)
    x[0] = mean if x0 is None else x0
    for t in range(1, n):
        x[t] = mean + phi * (x[t - 1] - mean) + rng.normal(0, sd)
    return x


def make_macro_panel(n_lines: int = 12, n_q: int = 100, seed: int = 0, noise: float = 0.025):
    """Return (hist, truth).

    hist:  one row per (line, quarter) with revenue, macro drivers, the target y
           (quarterly log growth) and the feature columns in FEATS.
    truth: the noise-free conditional mean of y on the same index, plus the
           per-line coefficients, so an oracle score exists.

    y[l,t] = a_l + b_l*gdp_g[t] + c_l*gdp_g[t-1] - d_l*max(equity_vol[t]-0.25, 0)
             + s_l[qtr] + phi*y[l,t-4] + eps
    The equity_vol kink is the nonlinearity a linear model misses.
    """
    rng = np.random.default_rng(seed)
    burn = 8
    T = n_q + burn
    gdp = _ar1(rng, T, 0.006, 0.5, 0.006)
    rate = _ar1(rng, T, 0.035, 0.95, 0.003)
    vol = np.exp(_ar1(rng, T, np.log(0.18), 0.7, 0.25))
    spread = _ar1(rng, T, 0.015, 0.8, 0.003)
    dates = pd.date_range("2002-03-31", periods=T, freq="QE")
    qtr = dates.quarter.to_numpy()

    a = rng.normal(0.010, 0.004, n_lines)
    b = rng.normal(2.0, 0.8, n_lines)
    c = rng.normal(1.0, 0.5, n_lines)
    d = np.abs(rng.normal(1.2, 0.4, n_lines))
    s = rng.normal(0, 0.01, (n_lines, 4))
    s -= s.mean(axis=1, keepdims=True)
    phi = 0.25

    rows = []
    for l in range(n_lines):
        y = np.zeros(T)
        m = np.zeros(T)
        for t in range(T):
            ylag4 = y[t - 4] if t >= 4 else 0.0
            glag = gdp[t - 1] if t >= 1 else gdp[0]
            m[t] = (a[l] + b[l] * gdp[t] + c[l] * glag
                    - d[l] * max(vol[t] - VOL_KINK, 0.0) + s[l, qtr[t] - 1] + phi * ylag4)
            y[t] = m[t] + rng.normal(0, noise)
        rev = 100.0 * (l + 1) * np.exp(np.cumsum(y))
        rows.append(pd.DataFrame({
            "line": f"L{l:02d}", "quarter_end": dates, "qtr": qtr, "revenue": rev,
            "gdp_g": gdp, "rate_10y": rate, "equity_vol": vol, "credit_spread": spread,
            "y": y, "y_mean": m,
        }))
    hist = pd.concat(rows, ignore_index=True)
    g = hist.groupby("line", sort=False)
    hist["y_lag4"] = g["y"].shift(4)
    hist["gdp_g_lag1"] = g["gdp_g"].shift(1)
    hist = hist[hist["quarter_end"] >= dates[burn]].reset_index(drop=True)
    truth = {"y_mean": hist.pop("y_mean").to_numpy(), "a": a, "b": b, "c": c, "d": d, "phi": phi,
             "noise": noise}
    return hist, truth


def split_panel(hist: pd.DataFrame, n_test_q: int = 16):
    """Last n_test_q quarters are the query; everything before is context."""
    cut = np.sort(hist["quarter_end"].unique())[-n_test_q]
    is_test = (hist["quarter_end"] >= cut).to_numpy()
    return hist[~is_test].reset_index(drop=True), hist[is_test].reset_index(drop=True), is_test


TIERS = ["critical", "high", "medium", "low"]
TIER_RATE = {"critical": 0.060, "high": 0.035, "medium": 0.018, "low": 0.008}  # incidents / month


def make_vendor_tables(n_vendors: int = 3000, months: int = 48, seed: int = 0,
                       start: str = "2023-01-01"):
    """Return a dict of DataFrames: vendors, incidents, spend, assessments, contracts.

    Monthly incident count ~ Poisson(rate), with
      rate = tier base * exp(frailty) * (1 + 0.8 * incidents in the prior 3 months)
                       * (1.3 if the vendor's last assessment score < 60 else 1.0)
    `frailty` is hidden: it only shows through assessment scores and incident history.

    Planted trap: vendors.current_risk_rating is computed from incidents over the WHOLE
    window, so it leaks the future at any anchor date before the end.
    """
    rng = np.random.default_rng(seed)
    t0 = pd.Timestamp(start)
    month_starts = pd.date_range(t0, periods=months, freq="MS")
    vid = np.array([f"V{i:05d}" for i in range(n_vendors)])
    tier = rng.choice(TIERS, n_vendors, p=[0.08, 0.17, 0.35, 0.40])
    category = rng.choice(["cloud", "data", "staffing", "facilities", "software", "payments"], n_vendors)
    country = rng.choice(["US", "UK", "IN", "DE", "SG"], n_vendors, p=[0.5, 0.15, 0.15, 0.1, 0.1])
    frailty = rng.normal(0, 0.7, n_vendors)
    base = np.array([TIER_RATE[t] for t in tier])
    tier_rank = np.array([3 - TIERS.index(t) for t in tier])  # critical = 3 ... low = 0
    onboard = rng.integers(0, max(1, months // 3), n_vendors)  # first active month

    # assessments: about yearly, score falls with frailty
    a_rows = []
    last_score = np.full(n_vendors, 75.0)
    assess_month = rng.integers(0, 12, n_vendors)
    counts = np.zeros((months, n_vendors), dtype=int)
    inc_rows, spend_rows = [], []
    for m in range(months):
        active = onboard <= m
        due = active & ((m - assess_month) % 12 == 0)
        if due.any():
            sc = np.clip(75 - 12 * frailty[due] + rng.normal(0, 6, due.sum()), 20, 100).round(0)
            last_score[due] = sc
            day = rng.integers(0, 27, due.sum())
            a_rows.append(pd.DataFrame({"vendor_id": vid[due],
                                        "assessed_at": month_starts[m] + pd.to_timedelta(day, "D"),
                                        "score": sc}))
        recent = counts[max(0, m - 3):m].sum(axis=0) if m else np.zeros(n_vendors)
        rate = base * np.exp(frailty) * (1 + 0.8 * recent) * np.where(last_score < 60, 1.3, 1.0)
        k = rng.poisson(np.where(active, np.minimum(rate, 3.0), 0.0))
        counts[m] = k
        idx = np.repeat(np.arange(n_vendors), k)
        if idx.size:
            inc_rows.append(pd.DataFrame({
                "vendor_id": vid[idx],
                "opened_at": month_starts[m] + pd.to_timedelta(rng.integers(0, 27, idx.size), "D")
                             + pd.to_timedelta(rng.integers(0, 24, idx.size), "h"),
                "severity": rng.choice(["low", "medium", "high"], idx.size, p=[0.6, 0.3, 0.1]),
                "kind": rng.choice(["outage", "data", "delivery", "security"], idx.size),
            }))
        paying = active & (rng.random(n_vendors) < 0.85)
        amt = np.exp(rng.normal(9.0 + 0.6 * tier_rank, 0.5, n_vendors))
        spend_rows.append(pd.DataFrame({"vendor_id": vid[paying],
                                        "invoice_date": month_starts[m] + pd.Timedelta(days=14),
                                        "amount": amt[paying].round(2)}))

    incidents = pd.concat(inc_rows, ignore_index=True).sort_values("opened_at").reset_index(drop=True)
    incidents.insert(0, "incident_id", np.arange(len(incidents)))
    spend = pd.concat(spend_rows, ignore_index=True)
    spend.insert(0, "invoice_id", np.arange(len(spend)))
    assessments = pd.concat(a_rows, ignore_index=True)
    assessments.insert(0, "assessment_id", np.arange(len(assessments)))
    c_start = month_starts[onboard]
    contracts = pd.DataFrame({"contract_id": np.arange(n_vendors), "vendor_id": vid,
                              "start_date": c_start,
                              "end_date": c_start + pd.to_timedelta(rng.choice([365, 730, 1095], n_vendors), "D"),
                              "annual_value": np.exp(rng.normal(11.5, 0.8, n_vendors)).round(0)})
    total = counts.sum(axis=0)
    rating = np.where(total >= 6, "red", np.where(total >= 2, "amber", "green"))
    vendors = pd.DataFrame({"vendor_id": vid, "tier": tier, "category": category, "country": country,
                            "current_risk_rating": rating})
    return {"vendors": vendors, "incidents": incidents, "spend": spend,
            "assessments": assessments, "contracts": contracts}
~~~~~~
<!-- END FILE -->
<!-- FILE: .specs/kumo/harness/baselines.py -->
~~~~~~
"""Labels, as-of features, baselines and scores. NumPy, pandas, scikit-learn only."""
from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.linear_model import Ridge
from sklearn.metrics import average_precision_score, roc_auc_score

from generators import FEATS


# ---------- macro panel ----------
def rmse(a, b):
    return float(np.sqrt(np.mean((np.asarray(a) - np.asarray(b)) ** 2)))


def panel_design(df: pd.DataFrame, kink: bool = False) -> pd.DataFrame:
    """Numeric design for linear baselines: line and quarter dummies plus drivers."""
    X = pd.get_dummies(df[FEATS], columns=["line", "qtr"], dtype=float)
    if kink:
        X["vol_kink"] = np.maximum(df["equity_vol"].to_numpy() - 0.25, 0.0)
    return X


def panel_baselines(ctx: pd.DataFrame, qry: pd.DataFrame, truth_mean_qry: np.ndarray) -> dict:
    """RMSE on the query rows for: historical mean, pooled ridge, ridge given the kink, oracle."""
    out = {"mean_by_line": rmse(qry["line"].map(ctx.groupby("line")["y"].mean()), qry["y"]),
           "oracle": rmse(truth_mean_qry, qry["y"])}
    for name, kink in [("ridge_linear", False), ("ridge_with_kink", True)]:
        Xc, Xq = panel_design(ctx, kink), panel_design(qry, kink)
        Xq = Xq.reindex(columns=Xc.columns, fill_value=0.0)
        mu, sd = Xc.mean(), Xc.std().replace(0, 1.0)
        m = Ridge(alpha=1e-3).fit((Xc - mu) / sd, ctx["y"])
        out[name] = rmse(m.predict((Xq - mu) / sd), qry["y"])
    return out


# ---------- vendors ----------
def vendor_label(incidents: pd.DataFrame, anchor: pd.Timestamp, days: int = 90) -> pd.Series:
    """True for vendors with at least one incident in (anchor, anchor + days]."""
    end = anchor + pd.Timedelta(days=days)
    hit = incidents[(incidents["opened_at"] > anchor) & (incidents["opened_at"] <= end)]
    return hit.groupby("vendor_id").size().gt(0)


def vendor_asof_features(tabs: dict, anchor: pd.Timestamp, leak: bool = False) -> pd.DataFrame:
    """Hand-built aggregates using only rows dated at or before the anchor."""
    v = tabs["vendors"].set_index("vendor_id")
    inc = tabs["incidents"][tabs["incidents"]["opened_at"] <= anchor]
    sp = tabs["spend"][tabs["spend"]["invoice_date"] <= anchor]
    ass = tabs["assessments"][tabs["assessments"]["assessed_at"] <= anchor]
    f = pd.DataFrame(index=v.index)
    for d in (90, 180, 365):
        w = inc[inc["opened_at"] > anchor - pd.Timedelta(days=d)]
        f[f"inc_{d}d"] = w.groupby("vendor_id").size()
    hs = inc[(inc["severity"] == "high") & (inc["opened_at"] > anchor - pd.Timedelta(days=365))]
    f["inc_high_365d"] = hs.groupby("vendor_id").size()
    f["days_since_inc"] = (anchor - inc.groupby("vendor_id")["opened_at"].max()).dt.days
    f["spend_180d"] = sp[sp["invoice_date"] > anchor - pd.Timedelta(days=180)].groupby("vendor_id")["amount"].sum()
    f["last_score"] = ass.sort_values("assessed_at").groupby("vendor_id")["score"].last()
    f = f.fillna({c: 0 for c in f.columns if c.startswith("inc_") or c == "spend_180d"})
    for c in ("tier", "category", "country") + (("current_risk_rating",) if leak else ()):
        f[c] = v[c].astype("category").cat.codes
    return f


def vendor_frame(tabs: dict, anchors, leak: bool = False, active_only: bool = True) -> pd.DataFrame:
    rows = []
    for a in anchors:
        a = pd.Timestamp(a)
        f = vendor_asof_features(tabs, a, leak)
        f["y"] = f.index.map(vendor_label(tabs["incidents"], a)).fillna(False).astype(bool)
        f["anchor"] = a
        if active_only:
            f = f[f["spend_180d"] > 0]
        rows.append(f.reset_index())
    return pd.concat(rows, ignore_index=True)


def vendor_gbm_baseline(tabs: dict, train_anchors, test_anchor, leak: bool = False, seed: int = 0) -> dict:
    tr = vendor_frame(tabs, train_anchors, leak)
    te = vendor_frame(tabs, [test_anchor], leak)
    cols = [c for c in tr.columns if c not in ("vendor_id", "y", "anchor")]
    m = HistGradientBoostingClassifier(max_iter=200, learning_rate=0.05, random_state=seed).fit(tr[cols], tr["y"])
    p = m.predict_proba(te[cols])[:, 1]
    return binary_scores(te["y"].to_numpy(), p) | {"n_train": len(tr), "n_test": len(te)}


def binary_scores(y: np.ndarray, p: np.ndarray) -> dict:
    k = max(1, len(y) // 10)
    top = np.argsort(-p)[:k]
    return {"base_rate": float(np.mean(y)), "auroc": float(roc_auc_score(y, p)),
            "pr_auc": float(average_precision_score(y, p)),
            "lift_top_decile": float(np.mean(y[top]) / np.mean(y))}
~~~~~~
<!-- END FILE -->
<!-- FILE: .specs/kumo/harness/reference_check.py -->
~~~~~~
"""Reference check for the kumo skill handoff.

Runs without model weights and without a GPU or network:
  A. reproducible baselines on the two synthetic datasets (numbers must match exactly)
  B. API contracts of structured-data-models, exercised with random weights
     (pretrained=False): shapes, column names, errors. Predictions are meaningless.
  C. graph construction for the vendor tables with the relational client, offline

Usage:  python reference_check.py            (about 2 minutes on one core)
Set KUMO_REAL_WEIGHTS=1 to load real weights instead of random ones in part B.
"""
from __future__ import annotations

import os
import sys
import time
import warnings

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import baselines as B  # noqa: E402
import generators as G  # noqa: E402

PRETRAINED = os.environ.get("KUMO_REAL_WEIGHTS") == "1"
results = []


def check(name, fn):
    t0 = time.time()
    try:
        msg = fn()
        results.append((name, "PASS", msg))
        print(f"PASS  {name}: {msg}  [{time.time() - t0:.1f}s]", flush=True)
    except Exception as e:  # a failed contract is a finding, not a crash
        results.append((name, "FAIL", repr(e)[:300]))
        print(f"FAIL  {name}: {repr(e)[:300]}  [{time.time() - t0:.1f}s]", flush=True)


# ---------------------------------------------------------------- part A
print("== A. baselines on synthetic data (no Kumo) ==")
hist, truth = G.make_macro_panel(n_lines=12, n_q=100, seed=0)
ctx, qry, is_test = G.split_panel(hist, n_test_q=16)
pb = B.panel_baselines(ctx, qry, truth["y_mean"][is_test])
print(f"panel: context rows={len(ctx)} query rows={len(qry)} lines={hist['line'].nunique()}")
print("panel RMSE of quarterly log growth:", {k: round(v, 5) for k, v in pb.items()})

tabs = G.make_vendor_tables(n_vendors=3000, months=48, seed=0)
print("vendor tables:", {k: len(v) for k, v in tabs.items()})
train_anchors = pd.date_range("2024-07-01", "2025-10-01", freq="QS")
test_anchor = pd.Timestamp("2026-04-01")
vb = B.vendor_gbm_baseline(tabs, train_anchors, test_anchor, leak=False)
vl = B.vendor_gbm_baseline(tabs, train_anchors, test_anchor, leak=True)
print("vendor GBM, clean  :", {k: round(v, 4) for k, v in vb.items()})
print("vendor GBM, leaking:", {k: round(v, 4) for k, v in vl.items()})

# ---------------------------------------------------------------- part B
print(f"== B. structured-data-models contracts (pretrained={PRETRAINED}) ==")
import torch  # noqa: E402

torch.set_num_threads(int(os.environ.get("KUMO_THREADS", "1")))
import sdm  # noqa: E402

warnings.simplefilter("default")
dev = "cuda" if torch.cuda.is_available() else "cpu"
print("sdm", sdm.__version__, "| torch", torch.__version__, "| device", dev, "| python", sys.version.split()[0])
f32 = dict(dtype=torch.float32, device=dev)


def panel_tables():
    both = pd.concat([ctx[G.FEATS + ["y"]], qry[G.FEATS].assign(y=np.nan)], ignore_index=True)
    table = sdm.TableTensor.from_pandas(
        df=both,
        stypes=sdm.infer_stypes(both, overrides={"line": "categorical", "qtr": "categorical"}),
        device=dev)
    n = len(ctx)
    return table[:n].drop_columns("y"), table[:n, "y"], table[n:].drop_columns("y")


def b1_tabular_regression():
    xc, yc, xq = panel_tables()
    model = sdm.models.KumoTabular(task="regression", size="small", pretrained=PRETRAINED, device=dev)
    with torch.no_grad():
        out = model(x_context=xc, y_context=yc, x_query=xq, num_estimators=2,
                    generator=torch.Generator(device=dev).manual_seed(7))
    df = out.to_arrow().to_pandas()
    assert df.shape == (len(qry), 999), df.shape
    assert {"q001", "q050", "q500", "q950", "q999"} <= set(df.columns)
    mono = bool((np.diff(df[["q050", "q500", "q950"]].to_numpy(), axis=1) >= 0).all())
    extra = ""
    if PRETRAINED:
        extra = f" | RMSE q500 vs y = {B.rmse(df['q500'], qry['y']):.5f}"
    return f"output {df.shape}, columns q001..q999, q050<=q500<=q950 on every row: {mono}{extra}"


def b2_tabular_classification():
    tr = B.vendor_frame(tabs, train_anchors[-2:])
    te = B.vendor_frame(tabs, [test_anchor])
    cols = [c for c in tr.columns if c not in ("vendor_id", "anchor")]
    both = pd.concat([tr[cols], te[cols]], ignore_index=True)
    both["y"] = both["y"].astype(int)
    table = sdm.TableTensor.from_pandas(df=both, stypes=sdm.infer_stypes(both, overrides={"y": "categorical"}),
                                        device=dev)
    n = len(tr)
    model = sdm.models.KumoTabular(task="classification", size="small", pretrained=PRETRAINED, device=dev)
    with torch.no_grad():
        out = model(x_context=table[:n].drop_columns("y"), y_context=table[:n, "y"],
                    x_query=table[n:].drop_columns("y"), num_estimators=1)
    df = out.to_arrow().to_pandas()
    p = df.to_numpy()
    # Column ORDER is not stable between runs (seen as ['0','1'] and ['1','0'] on the
    # same data), so always select the class by its label, never by position.
    p1 = df["1"].to_numpy()
    extra = ""
    if PRETRAINED:
        extra = f" | scores {B.binary_scores(te['y'].to_numpy(), p1)}"
    return (f"context {n} rows x {len(cols) - 1} features, output {df.shape}, "
            f"column labels {sorted(df.columns)} (order varies), "
            f"rows sum to 1: {bool(np.allclose(p.sum(1), 1, atol=1e-4))}{extra}")


def b3_fit_predict_cache():
    xc, yc, xq = panel_tables()
    model = sdm.models.KumoTabular(task="regression", size="small", pretrained=PRETRAINED, device=dev)
    with torch.no_grad():
        model.fit(x=xc, y=yc, num_estimators=1, generator=torch.Generator(device=dev).manual_seed(7))
        a = model.predict(xq).to_arrow().to_pandas()["q500"].to_numpy()
        b = model.predict(xq).to_arrow().to_pandas()["q500"].to_numpy()
        model.clear()
    return f"fit once, predict twice, max abs diff {float(np.max(np.abs(a - b))):.2e}"


def b4_forecast_needs_512():
    kf = sdm.models.KumoForecast(cross_channel=True, pretrained=PRETRAINED, device=dev)
    y = torch.randn(400, 1, **f32).cumsum(0)
    try:
        with torch.no_grad():
            kf(x_context=torch.empty(400, 0, **f32), y_context=y, x_query=torch.empty(13, 0, **f32))
    except ValueError as e:
        return f"400 rows refused: {str(e)[:90]}"
    raise AssertionError("400 context rows were accepted")


def b5_forecast_shapes_and_future_covariates():
    kf = sdm.models.KumoForecast(cross_channel=True, pretrained=PRETRAINED, device=dev)
    y = torch.randn(700, 1, **f32).cumsum(0)
    xc = torch.randn(700, 2, **f32)
    with torch.no_grad(), warnings.catch_warnings(record=True) as w:
        warnings.simplefilter("always")
        out = kf(x_context=xc, y_context=y, x_query=torch.empty(13, 0, **f32), alpha=0.7, k=64)
        n_plain = len([x for x in w if "future covariates" in str(x.message)])
        kf(x_context=xc, y_context=y, x_query=torch.randn(13, 2, **f32))
        n_fut = len([x for x in w if "future covariates" in str(x.message)]) - n_plain
    assert tuple(out.numerical.shape) == (13, 1), out.numerical.shape
    assert n_fut >= 1, "no warning when future covariates were passed"
    return f"700 rows -> point forecast {tuple(out.numerical.shape)}; future covariates warned and ignored"


def b6_chronos2_future_covariates():
    c2 = sdm.models.Chronos2(pretrained=PRETRAINED, device=dev)
    y = torch.randn(100, 1, **f32).cumsum(0)
    xc, xq = torch.randn(100, 3, **f32), torch.randn(8, 3, **f32)
    with torch.no_grad():
        out = c2(x_context=xc, y_context=y, x_query=xq)
    df = out.to_arrow().to_pandas()
    return f"100 quarterly rows + 8-step scenario path -> output {df.shape}, first columns {list(df.columns)[:4]}"


def b7_gradient_explainer():
    from sdm.explain import GradientExplainer
    xc, yc, xq = panel_tables()
    model = sdm.models.KumoTabular(task="regression", size="small", pretrained=PRETRAINED, device=dev)
    res = GradientExplainer().explain(model, xq[:16], x_context=xc[:300], y_context=yc[:300])
    attr = res[0] if isinstance(res, tuple) else res
    shape = tuple(attr.size()) if hasattr(attr, "size") else type(attr).__name__
    return f"returned {type(res).__name__}; attribution table size {shape}"


for name, fn in [("B1 tabular regression quantiles", b1_tabular_regression),
                 ("B2 tabular classification probabilities", b2_tabular_classification),
                 ("B3 fit/predict cache", b3_fit_predict_cache),
                 ("B4 forecast refuses short history", b4_forecast_needs_512),
                 ("B5 forecast shapes, future covariates dropped", b5_forecast_shapes_and_future_covariates),
                 ("B6 chronos2 takes a scenario path", b6_chronos2_future_covariates),
                 ("B7 gradient explainer", b7_gradient_explainer)]:
    check(name, fn)

# ---------------------------------------------------------------- part C
print("== C. relational client, offline ==")


def c1_graph():
    import kumo_relational_client as krc
    from kumo_relational_client import relational
    T = relational.LocalTable
    graph = relational.Graph(tables=[
        T(tabs["vendors"], name="vendors", primary_key="vendor_id"),
        T(tabs["incidents"], name="incidents", primary_key="incident_id", time_column="opened_at"),
        T(tabs["contracts"], name="contracts", primary_key="contract_id",
          time_column="start_date", end_time_column="end_date"),
        T(tabs["assessments"], name="assessments", primary_key="assessment_id", time_column="assessed_at"),
        T(tabs["spend"], name="spend", primary_key="invoice_id", time_column="invoice_date"),
    ])
    for child in ["incidents", "contracts", "assessments", "spend"]:
        graph.link(child, "vendor_id", "vendors")
    graph.validate()
    return f"client {krc.__version__}: 5 tables, {len(graph.edges)} links, validate() passed"


check("C1 vendor graph builds and validates", c1_graph)

n_fail = sum(r[1] == "FAIL" for r in results)
print(f"== {len(results) - n_fail} passed, {n_fail} failed ==")
~~~~~~
<!-- END FILE -->
<!-- FILE: .specs/kumo/harness/pql_check.py -->
~~~~~~
"""Offline PQL syntax check using the parser inside kumo-relational-engine.

Needs no server. It checks grammar only: table and column names are not resolved
against a graph, and the foundation-model validator (which rejects FIRST, LAST,
COUNT_DISTINCT and friends) runs later, at predict time.

Usage:  python pql_check.py                 runs the reference queries below
        python pql_check.py "PREDICT ..."   checks one query
"""
from __future__ import annotations

import sys

from kumo_relational_engine.pql.parser import PQLParser

REFERENCE = {
    # expected to parse
    "vendor_binary": ("PREDICT COUNT(incidents.*, 0, 90, days) > 0 FOR EACH vendors.vendor_id "
                      "WHERE SUM(spend.amount, -180, 0, days) > 0", True),
    "vendor_count": ("PREDICT COUNT(incidents.*, 0, 90, days) FOR EACH vendors.vendor_id", True),
    "vendor_high_severity": ("PREDICT COUNT(incidents.* WHERE incidents.severity = 'high', 0, 90, days) > 0 "
                             "FOR EACH vendors.vendor_id", True),
    "vendor_forecast": ("PREDICT COUNT(incidents.*, 0, 30, days) FORECAST 3 TIMEFRAMES "
                        "FOR EACH vendors.vendor_id", True),
    "revenue_forecast": ("PREDICT SUM(revenue.amount, 0, 1, weeks) FORECAST 13 TIMEFRAMES "
                         "FOR EACH lines.line_id", True),
    "single_entity": ("PREDICT COUNT(incidents.*, 0, 90, days) > 0 FOR vendors.vendor_id='V00412'", True),
    "months_unit": ("PREDICT COUNT(incidents.*, 0, 3, months) > 0 FOR EACH vendors.vendor_id", True),
    "static_filter": ("PREDICT COUNT(incidents.*, 0, 90, days) > 0 FOR EACH vendors.vendor_id "
                      "WHERE vendors.tier = 'critical'", True),
    # expected to be refused
    "forecast_clause_after_entity": ("PREDICT COUNT(incidents.*, 0, 30, days) FOR EACH vendors.vendor_id "
                                     "FORECAST 3 TIMEFRAMES", False),
    "missing_comma": ("PREDICT COUNT(incidents.*, 0, 90 days) > 0 FOR EACH vendors.vendor_id", False),
}


def parses(query: str) -> tuple[bool, str]:
    try:
        PQLParser().to_parsed_predictive_query(query)
        return True, ""
    except Exception as e:  # any refusal counts
        return False, f"{type(e).__name__}: {str(e).splitlines()[0][:160]}"


if __name__ == "__main__":
    if len(sys.argv) > 1:
        ok, msg = parses(sys.argv[1])
        print("OK" if ok else f"REFUSED  {msg}")
        sys.exit(0 if ok else 1)
    bad = 0
    for name, (q, want) in REFERENCE.items():
        ok, msg = parses(q)
        agree = ok == want
        bad += not agree
        print(f"{'as expected' if agree else 'UNEXPECTED '}  {name}: {'parses' if ok else 'refused'} {msg}")
    print(f"== {len(REFERENCE) - bad} as expected, {bad} unexpected ==")
    sys.exit(1 if bad else 0)
~~~~~~
<!-- END FILE -->
<!-- FILE: .specs/kumo/harness/bench.py -->
~~~~~~
"""One-core timing and memory for Kumo Tabular and Kumo Forecast with random weights.

Random weights (pretrained=False) cost the same compute as real ones; outputs are meaningless.
Peak RSS is read from ru_maxrss, which is kilobytes on Linux and bytes on macOS.

  python bench.py tab <small|medium|large> <regression|classification> <ctx_rows> <cols> <query_rows> <estimators>
  python bench.py forecast <history_rows> <horizon> <alpha>
On Linux, prefix with `taskset -c 0` to pin one core.
"""
import resource, sys, time
import numpy as np, pandas as pd, torch
torch.set_num_threads(1)
import sdm

def rss():  # peak RSS in GB
    div = 1e9 if sys.platform == "darwin" else 1e6
    return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / div

which = sys.argv[1]
rng = np.random.default_rng(0)

if which.startswith("tab"):
    size, task, n_ctx, n_col, n_q, n_est = sys.argv[2:8]
    n_ctx, n_col, n_q, n_est = int(n_ctx), int(n_col), int(n_q), int(n_est)
    X = rng.normal(size=(n_ctx + n_q, n_col))
    df = pd.DataFrame(X, columns=[f"x{i}" for i in range(n_col)])
    if task == "regression":
        df["y"] = X[:, 0] * 0.5 + rng.normal(size=len(df))
        ov = {}
    else:
        df["y"] = (X[:, 0] + rng.normal(size=len(df)) > 1.5).astype(int)
        ov = {"y": "categorical"}
    table = sdm.TableTensor.from_pandas(df=df, stypes=sdm.infer_stypes(df, overrides=ov), device="cpu")
    t0 = time.time()
    model = sdm.models.KumoTabular(task=task, size=size, pretrained=False, device="cpu")
    t_load = time.time() - t0
    t0 = time.time()
    with torch.no_grad():
        out = model(
            x_context=table[:n_ctx].drop_columns("y"),
            y_context=table[:n_ctx, "y"],
            x_query=table[n_ctx:].drop_columns("y"),
            num_estimators=n_est,
        )
    print(f"TAB size={size} task={task} ctx={n_ctx}x{n_col} query={n_q} est={n_est} "
          f"init={t_load:.1f}s predict={time.time()-t0:.1f}s peak_rss={rss():.2f}GB out={tuple(out.size())}")

elif which == "forecast":
    R, H = int(sys.argv[2]), int(sys.argv[3])
    y = torch.tensor(rng.normal(size=(R, 1)).cumsum(0), dtype=torch.float32)
    xc = torch.tensor(rng.normal(size=(R, 2)), dtype=torch.float32)
    t0 = time.time()
    model = sdm.models.KumoForecast(cross_channel=True, pretrained=False, device="cpu")
    t_load = time.time() - t0
    t0 = time.time()
    with torch.no_grad():
        out = model(x_context=xc, y_context=y, x_query=torch.empty(H, 0), alpha=float(sys.argv[4]))
    print(f"FORECAST R={R} H={H} alpha={sys.argv[4]} init={t_load:.1f}s predict={time.time()-t0:.1f}s "
          f"peak_rss={rss():.2f}GB out={tuple(out.numerical.shape)}")
~~~~~~
<!-- END FILE -->
<!-- FILE: .specs/kumo/harness/expected/reference_check.txt -->
~~~~~~
== A. baselines on synthetic data (no Kumo) ==
panel: context rows=1008 query rows=192 lines=12
panel RMSE of quarterly log growth: {'mean_by_line': 0.03709, 'oracle': 0.02668, 'ridge_linear': 0.02931, 'ridge_with_kink': 0.02777}
vendor tables: {'vendors': 3000, 'incidents': 4207, 'spend': 103205, 'assessments': 10152, 'contracts': 3000}
vendor GBM, clean  : {'base_rate': 0.0903, 'auroc': 0.7497, 'pr_auc': 0.3171, 'lift_top_decile': 3.2841, 'n_train': 18000, 'n_test': 3000}
vendor GBM, leaking: {'base_rate': 0.0903, 'auroc': 0.8426, 'pr_auc': 0.3987, 'lift_top_decile': 4.059, 'n_train': 18000, 'n_test': 3000}
== B. structured-data-models contracts (pretrained=False) ==
sdm 0.3.0 | torch 2.15.0+cu132 | device cpu | python 3.13.18
PASS  B1 tabular regression quantiles: output (192, 999), columns q001..q999, q050<=q500<=q950 on every row: True
PASS  B2 tabular classification probabilities: context 6000 rows x 10 features, output (3000, 2), column labels ['0', '1'] (order varies), rows sum to 1: True
PASS  B3 fit/predict cache: fit once, predict twice, max abs diff 0.00e+00
PASS  B4 forecast refuses short history: 400 rows refused: Expected at least 512 context rows (got 400)
PASS  B5 forecast shapes, future covariates dropped: 700 rows -> point forecast (13, 1); future covariates warned and ignored
PASS  B6 chronos2 takes a scenario path: 100 quarterly rows + 8-step scenario path -> output (8, 21), first columns ['0__q01', '0__q05', '0__q10', '0__q15']
PASS  B7 gradient explainer: returned tuple; attribution table size (999, 16, 8)
== C. relational client, offline ==
PASS  C1 vendor graph builds and validates: client 1.0.2: 5 tables, 4 links, validate() passed
== 8 passed, 0 failed ==
~~~~~~
<!-- END FILE -->
<!-- FILE: .specs/kumo/harness/expected/pql_check.txt -->
~~~~~~
as expected  vendor_binary: parses 
as expected  vendor_count: parses 
as expected  vendor_high_severity: parses 
as expected  vendor_forecast: parses 
as expected  revenue_forecast: parses 
as expected  single_entity: parses 
as expected  months_unit: parses 
as expected  static_filter: parses 
as expected  forecast_clause_after_entity: refused ValueError: Encountered the following issues during parsing: Invalid Syntax. Specific error: 
as expected  missing_comma: refused ValueError: Encountered the following issues during parsing: Invalid Syntax. The target (PREDICT) clause in this query is empty or invalid.
== 10 as expected, 0 unexpected ==
~~~~~~
<!-- END FILE -->
<!-- FILE: .specs/kumo/harness/requirements-tested.txt -->
~~~~~~
antlr4-python3-runtime==4.13.2
duckdb==2.0.1
kumo-connectors==1.0.2
kumo-relational-client==1.0.2
kumo-relational-engine==1.0.2
numpy==2.5.5
pandas==3.1.1
pyarrow==26.0.1
scikit-learn==1.9.1
structured-data-models==0.3.0
torch==2.15.0
~~~~~~
<!-- END FILE -->
<!-- FILE: .specs/kumo/source/playbook.html -->
~~~~~~
<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Kumo Playbook</title>
<style>
/* Layout idea: one reading column, phone first. Code and output tables scroll inside their own boxes.
   Chips encode provenance (docs / source / paper / judgment); a left stripe encodes trick level. */
:root{
  --bg:#f5f6f9; --surface:#ffffff; --ink:#141a24; --muted:#5a6475; --line:#dbe0e8;
  --accent:#2447c6; --accent-soft:#e6ebfb;
  --code-bg:#eef1f6; --code-ink:#1b2433;
  --docs:#1f5fbf; --docs-bg:#e3eefc; --source:#0c7a6b; --source-bg:#dcf3ee;
  --paper:#6b3fb8; --paper-bg:#ece4fa; --judg:#8a5a00; --judg-bg:#fbefd2;
  --warn:#a13a1a; --warn-bg:#fdebe3;
  --lv1:#3b8f5a; --lv2:#2447c6; --lv3:#8a3fb8;
  --sans:system-ui,-apple-system,"Segoe UI",Roboto,"Helvetica Neue",Arial,sans-serif;
  --mono:ui-monospace,SFMono-Regular,Menlo,Consolas,"Liberation Mono",monospace;
}
@media (prefers-color-scheme: dark){
  :root:not([data-theme="light"]){
    color-scheme:dark;
    --bg:#0e1218; --surface:#161c26; --ink:#e7ebf2; --muted:#98a3b5; --line:#2a3342;
    --accent:#8fa8ff; --accent-soft:#1d2744;
    --code-bg:#0b0f15; --code-ink:#d7deea;
    --docs:#8fbcff; --docs-bg:#15263f; --source:#6fd6c4; --source-bg:#10302b;
    --paper:#c3a6f5; --paper-bg:#281d3f; --judg:#f0c56a; --judg-bg:#3a2d10;
    --warn:#ffab8c; --warn-bg:#3d1d12;
    --lv1:#6cc48a; --lv2:#8fa8ff; --lv3:#c3a6f5;
  }
}
:root[data-theme="dark"]{
  color-scheme:dark;
  --bg:#0e1218; --surface:#161c26; --ink:#e7ebf2; --muted:#98a3b5; --line:#2a3342;
  --accent:#8fa8ff; --accent-soft:#1d2744;
  --code-bg:#0b0f15; --code-ink:#d7deea;
  --docs:#8fbcff; --docs-bg:#15263f; --source:#6fd6c4; --source-bg:#10302b;
  --paper:#c3a6f5; --paper-bg:#281d3f; --judg:#f0c56a; --judg-bg:#3a2d10;
  --warn:#ffab8c; --warn-bg:#3d1d12;
  --lv1:#6cc48a; --lv2:#8fa8ff; --lv3:#c3a6f5;
}
*{box-sizing:border-box}
html{-webkit-text-size-adjust:100%}
body{margin:0;background:var(--bg);color:var(--ink);font:16px/1.55 var(--sans)}
main{max-width:760px;margin:0 auto;padding:20px 16px 64px;display:flex;flex-direction:column;gap:36px}
h1{font-size:1.9rem;line-height:1.15;margin:0 0 8px;letter-spacing:-.01em;text-wrap:balance}
h2{font-size:1.35rem;line-height:1.2;margin:0;text-wrap:balance}
h3{font-size:1.05rem;line-height:1.3;margin:0;text-wrap:balance}
p{margin:0}
a{color:var(--accent)}
code{font-family:var(--mono);font-size:.88em;background:var(--code-bg);color:var(--code-ink);padding:.08em .32em;border-radius:4px}
section{display:flex;flex-direction:column;gap:14px;scroll-margin-top:60px}
.lede{color:var(--muted);max-width:62ch}
.eyebrow{font-size:.74rem;letter-spacing:.08em;text-transform:uppercase;color:var(--muted);font-weight:600}
nav{position:sticky;top:0;z-index:5;background:var(--bg);border-bottom:1px solid var(--line);margin:0 -16px;padding:8px 16px;display:flex;gap:6px;overflow-x:auto}
nav a{flex:none;text-decoration:none;font-size:.86rem;padding:5px 10px;border-radius:999px;border:1px solid var(--line);color:var(--ink);background:var(--surface)}
nav a:focus-visible,button:focus-visible{outline:2px solid var(--accent);outline-offset:2px}
.card{background:var(--surface);border:1px solid var(--line);border-radius:10px;padding:14px;display:flex;flex-direction:column;gap:10px;min-width:0}
.grid{display:grid;gap:12px;grid-template-columns:repeat(auto-fit,minmax(230px,1fr))}
.kv{display:grid;grid-template-columns:auto 1fr;gap:4px 12px;font-size:.9rem}
.kv dt{color:var(--muted)} .kv dd{margin:0}
ul{margin:0;padding-left:1.15em;display:flex;flex-direction:column;gap:6px}
.note{border-left:4px solid var(--accent);background:var(--accent-soft);padding:12px 14px;border-radius:0 8px 8px 0;display:flex;flex-direction:column;gap:8px}
.note.warn{border-color:var(--warn);background:var(--warn-bg)}
.note strong{font-weight:650}
.chip{display:inline-block;font-size:.7rem;font-weight:650;letter-spacing:.03em;text-transform:uppercase;padding:2px 7px;border-radius:999px;white-space:nowrap}
.chip.docs{color:var(--docs);background:var(--docs-bg)}
.chip.source{color:var(--source);background:var(--source-bg)}
.chip.paper{color:var(--paper);background:var(--paper-bg)}
.chip.judgment{color:var(--judg);background:var(--judg-bg)}
.chip.illus{color:var(--warn);background:var(--warn-bg)}
.chips{display:flex;flex-wrap:wrap;gap:6px 14px;align-items:center}
.pair{white-space:nowrap;font-size:.88rem}
.codebox{position:relative;background:var(--code-bg);border:1px solid var(--line);border-radius:8px;min-width:0}
.codebox pre{margin:0;padding:12px 14px;overflow-x:auto;font:.8rem/1.5 var(--mono);color:var(--code-ink);tab-size:4}
.codebox pre code{background:none;padding:0;font-size:1em}
.codebox .cap{display:flex;justify-content:space-between;align-items:center;gap:8px;padding:6px 8px 6px 14px;border-bottom:1px solid var(--line);font-size:.76rem;color:var(--muted)}
button.copy{font:inherit;font-size:.74rem;border:1px solid var(--line);background:var(--surface);color:var(--ink);border-radius:6px;padding:3px 9px;cursor:pointer}
.out{overflow-x:auto;border:1px solid var(--line);border-radius:8px;background:var(--surface)}
table{border-collapse:collapse;width:100%;font-size:.84rem}
th,td{padding:6px 10px;text-align:left;border-bottom:1px solid var(--line);white-space:nowrap}
th{font-weight:650;color:var(--muted);font-size:.76rem}
.out td,.out th{font-family:var(--mono);font-variant-numeric:tabular-nums}
.out td.n,.out th.n{text-align:right}
table.wrap td,table.wrap th{white-space:normal;vertical-align:top}
tr:last-child td{border-bottom:0}
.steps{counter-reset:s;display:flex;flex-direction:column;gap:18px}
.step{display:flex;flex-direction:column;gap:10px;min-width:0}
.step>h3::before{counter-increment:s;content:counter(s);display:inline-grid;place-items:center;width:1.55em;height:1.55em;margin-right:.5em;border-radius:50%;background:var(--accent);color:var(--bg);font-size:.8em;font-weight:700}
/* history / horizon diagram */
.span{display:flex;height:34px;border-radius:6px;overflow:hidden;border:1px solid var(--line);font-size:.74rem;font-weight:650}
.span div{display:grid;place-items:center;padding:0 6px;white-space:nowrap}
.span .hist{flex:512;background:var(--accent-soft);color:var(--accent)}
.span .hor{flex:72;background:var(--accent);color:var(--bg)}
/* tricks */
.filters{display:flex;flex-wrap:wrap;gap:6px}
.filters button{font:inherit;font-size:.84rem;padding:5px 11px;border-radius:999px;border:1px solid var(--line);background:var(--surface);color:var(--ink);cursor:pointer}
.filters button[aria-pressed="true"]{background:var(--accent);border-color:var(--accent);color:var(--bg)}
.trick{border-left:4px solid var(--lv1)}
.trick[data-level="2"]{border-left-color:var(--lv2)}
.trick[data-level="3"]{border-left-color:var(--lv3)}
.trick .lv{font-size:.72rem;font-weight:650;letter-spacing:.05em;text-transform:uppercase;color:var(--muted)}
.trick p{font-size:.93rem}
#tricks-list{display:flex;flex-direction:column;gap:10px}
.count{font-size:.84rem;color:var(--muted)}
math{font-size:1.1em}
.mathbox{overflow-x:auto;padding:6px 0}
footer{color:var(--muted);font-size:.84rem;display:flex;flex-direction:column;gap:6px}
@media (prefers-reduced-motion:no-preference){html{scroll-behavior:smooth}}
</style>
</head>
<body>
<main>

<header>
  <p class="eyebrow">NVIDIA Kumo · worked examples</p>
  <h1>Kumo Playbook</h1>
  <p class="lede">How to run the Kumo models on two problems: revenue driven by macro variables, and incident prediction across a vendor base. Basic usage first, then the tricks in rising order of effort.</p>
</header>

<nav aria-label="Sections">
  <a href="#pick">Pick a model</a>
  <a href="#setup">Setup</a>
  <a href="#revenue">Revenue</a>
  <a href="#vendors">Vendors</a>
  <a href="#tricks">Tricks</a>
  <a href="#explain">Explain</a>
  <a href="#limits">Limits</a>
</nav>

<section aria-label="How to read this page">
  <div class="note warn">
    <p><strong>What is verified and what is not.</strong> Every call signature, default and limit below was read from the published packages (<code>structured-data-models 0.3.0</code>, <code>kumo-relational-client 1.0.2</code>, <code>kumo-relational-engine 1.0.2</code>) or Nvidia's docs on 28 Nov 2026. Nothing was executed: the model weights were not reachable from where this page was built.</p>
    <p>So output tables show the real column names with <span class="chip illus">illustrative values</span>. The two results marked "documented" are Nvidia's own published numbers.</p>
  </div>
  <div class="chips" aria-label="Provenance legend">
    <span class="pair"><span class="chip docs">docs</span> Nvidia documentation</span>
    <span class="pair"><span class="chip source">source</span> read from package code</span>
    <span class="pair"><span class="chip paper">paper</span> independent study</span>
    <span class="pair"><span class="chip judgment">judgment</span> my modelling advice</span>
  </div>
</section>

<section id="pick">
  <p class="eyebrow">1 · Routing</p>
  <h2>Pick the model before you write code</h2>
  <p class="lede">Four Kumo models ship in one library, alongside reference copies of Chronos-2, TimesFM-3 and TabICLv2. The right one depends on whether your drivers are known in the future.</p>

  <div class="grid">
    <div class="card">
      <h3>Kumo Tabular</h3>
      <p>One flat table. Labelled rows are the context, unlabelled rows are the query.</p>
      <dl class="kv">
        <dt>Output</dt><dd>Class probabilities, or 999 quantiles <code>q001…q999</code></dd>
        <dt>Scope</dt><dd>Pretrained up to 60,000 rows × 100 columns</dd>
        <dt>Sizes</dt><dd>small / medium / large, 27M to 216M params</dd>
      </dl>
      <p><strong>Use for:</strong> scenario-conditional forecasts, because scenario values sit in the query rows.</p>
    </div>
    <div class="card">
      <h3>Kumo Relational</h3>
      <p>Several linked tables. You state the task in PQL; it samples its own context.</p>
      <dl class="kv">
        <dt>Tasks</dt><dd>Binary, multiclass, regression, forecasting, link prediction</dd>
        <dt>Scope</dt><dd>Up to 15 tables, 6 hops, 10,000 context examples</dd>
        <dt>Size</dt><dd>About 30M params</dd>
      </dl>
      <p><strong>Use for:</strong> vendor incidents, where signal lives in event tables around each vendor.</p>
    </div>
    <div class="card">
      <h3>Kumo Forecast</h3>
      <p>Pure time-series forecaster with optional retrieval from history.</p>
      <dl class="kv">
        <dt>Needs</dt><dd>At least 512 time steps, numeric only</dd>
        <dt>Horizon</dt><dd>72 steps natively, autoregressive beyond</dd>
        <dt>Output</dt><dd>Point forecasts only</dd>
      </dl>
      <p><strong>Use for:</strong> long weekly or daily series. Past covariates only.</p>
    </div>
    <div class="card">
      <h3>Chronos-2 (same library)</h3>
      <p>Not a Kumo model, but it runs through the same interface.</p>
      <dl class="kv">
        <dt>Covariates</dt><dd>Past and future-known</dd>
        <dt>Context</dt><dd>Up to 8,192 steps; 1,024-step horizon in one pass</dd>
        <dt>Output</dt><dd>21 quantiles</dd>
      </dl>
      <p><strong>Use for:</strong> a time-series model that accepts a macro scenario path.</p>
    </div>
  </div>

  <div class="note">
    <p><strong>Kumo Forecast cannot do a macro-conditional forecast.</strong> Three facts from its source: <span class="chip source">source</span></p>
    <ul>
      <li>It raises an error below 512 context rows. That is 9.8 years of weekly data, 42.7 years monthly, 128 years quarterly.</li>
      <li>Columns passed for the forecast horizon are dropped with a warning: "does not support future covariates".</li>
      <li>It returns one number per step, so no likelihood of hitting a budget.</li>
    </ul>
    <div class="span" role="img" aria-label="Kumo Forecast reads a 512-step history and predicts 72 steps natively">
      <div class="hist">512-step history required</div><div class="hor">72</div>
    </div>
    <p>For scenario work use Kumo Tabular or Chronos-2. For a weekly tracker with a long history, Kumo Forecast is usable.</p>
  </div>
</section>

<section id="setup">
  <p class="eyebrow">2 · Setup</p>
  <h2>Two ways to run it</h2>
  <div class="grid">
    <div class="card">
      <h3>In your Python process</h3>
      <p>Package <code>structured-data-models</code>, imported as <code>sdm</code>. Python 3.11+, PyTorch 2.7+. A GPU is optional. Covers Tabular, Relational, Forecast, Anomaly.</p>
    </div>
    <div class="card">
      <h3>Against a NIM server</h3>
      <p>Package <code>kumo-relational-client</code>. The server holds the model; the client samples context from your tables and sends it. Covers Kumo Relational only, with PQL.</p>
    </div>
  </div>
  <div class="codebox">
    <div class="cap"><span>Install</span><button class="copy" type="button">Copy</button></div>
<pre><code>pip install structured-data-models scikit-learn
pip install "kumo-relational-client[relational,duckdb]"

# Weights download from Hugging Face on first use. In a closed network,
# copy the Hugging Face cache across and set HF_HUB_OFFLINE=1.</code></pre>
  </div>
  <div class="codebox">
    <div class="cap"><span>Smoke test · Kumo Tabular, from Nvidia's quickstart</span><button class="copy" type="button">Copy</button></div>
<pre><code>from sklearn.datasets import load_breast_cancer
import torch, sdm

device = "cuda" if torch.cuda.is_available() else "cpu"
df = load_breast_cancer(as_frame=True).frame

table = sdm.TableTensor.from_pandas(
    df=df,
    stypes=sdm.infer_stypes(df, overrides={"target": "categorical"}),
    device=device,
)
model = sdm.models.KumoTabular(task="classification", size="small", device=device)

probs = model(
    x_context=table[:300].drop_columns("target"),   # 300 labelled rows
    y_context=table[:300, "target"],
    x_query=table[300:].drop_columns("target"),     # 269 rows to score
    num_estimators=8,
)</code></pre>
  </div>
  <p><span class="chip docs">documented</span> Nvidia reports accuracy 0.974 for this exact setup, and MAE 41.23 for the same pattern on the scikit-learn diabetes regression set. If you match those, the install is sound.</p>
</section>

<section id="revenue">
  <p class="eyebrow">3 · Example A</p>
  <h2>Macro drivers and revenue</h2>
  <p class="lede">Three routes, each answering a different question. Route 1 is the one that takes a scenario.</p>

  <div class="steps">

    <div class="step">
      <h3>Scenario-conditional forecast with Kumo Tabular</h3>
      <p>Turn the panel into rows: one per business line per quarter, with the target and its drivers on the same row. History is the context. Future quarters with scenario macro values are the query.</p>
      <div class="codebox">
        <div class="cap"><span>Build rows, then predict</span><button class="copy" type="button">Copy</button></div>
<pre><code>import numpy as np, pandas as pd, torch, sdm

# hist: line, quarter_end, revenue, gdp_g, rate_10y, equity_vol, credit_spread
hist = hist.sort_values(["line", "quarter_end"])
by_line = hist.groupby("line")
hist["y"]          = by_line["revenue"].transform(lambda s: np.log(s).diff())
hist["y_lag4"]     = hist.groupby("line")["y"].shift(4)
hist["gdp_g_lag1"] = by_line["gdp_g"].shift(1)
hist["qtr"]        = hist["quarter_end"].dt.quarter

feats = ["line", "qtr", "gdp_g", "gdp_g_lag1", "rate_10y",
         "equity_vol", "credit_spread", "y_lag4"]
ctx = hist.dropna(subset=feats + ["y"])

# scen: same feature columns for the next 4 quarters, one block per scenario.
# Macro columns hold the scenario path; y_lag4 is already known history.
both = pd.concat([ctx[feats + ["y"]], scen[feats].assign(y=np.nan)],
                 ignore_index=True)

table = sdm.TableTensor.from_pandas(
    df=both,
    stypes=sdm.infer_stypes(
        both, overrides={"line": "categorical", "qtr": "categorical"}),
    device=device,
)
n = len(ctx)
model = sdm.models.KumoTabular(task="regression", device=device)

out = model(
    x_context=table[:n].drop_columns("y"),
    y_context=table[:n, "y"],
    x_query=table[n:].drop_columns("y"),
    num_estimators=8,
    generator=torch.Generator(device=device).manual_seed(7),
)
q = out.to_arrow().to_pandas()[["q050", "q500", "q950"]]
res = pd.concat([scen[["scenario", "line", "quarter_end"]]
                 .reset_index(drop=True), q], axis=1)</code></pre>
      </div>
      <div class="chips"><span class="chip illus">illustrative values</span><span>Columns <code>q050 q500 q950</code> are real: 5th, 50th, 95th percentile of quarterly log growth.</span></div>
      <div class="out">
        <table>
          <thead><tr><th>scenario</th><th>line</th><th>quarter_end</th><th class="n">q050</th><th class="n">q500</th><th class="n">q950</th></tr></thead>
          <tbody>
            <tr><td>base</td><td>advisory</td><td>2027-03-31</td><td class="n">-0.061</td><td class="n">0.018</td><td class="n">0.094</td></tr>
            <tr><td>base</td><td>advisory</td><td>2027-06-30</td><td class="n">-0.070</td><td class="n">0.012</td><td class="n">0.101</td></tr>
            <tr><td>adverse</td><td>advisory</td><td>2027-03-31</td><td class="n">-0.148</td><td class="n">-0.052</td><td class="n">0.031</td></tr>
            <tr><td>adverse</td><td>advisory</td><td>2027-06-30</td><td class="n">-0.171</td><td class="n">-0.066</td><td class="n">0.024</td></tr>
          </tbody>
        </table>
      </div>
      <ul>
        <li><strong>Why log growth:</strong> the model learns from the range of targets in its context. A level outside anything it has seen is extrapolation it was not built for. <span class="chip judgment">judgment</span></li>
        <li><strong>Why <code>y_lag4</code>, not <code>y_lag1</code>:</strong> with a four-quarter horizon, only lags of four or more are known for every query row. That keeps the forecast direct, with no recursion.</li>
        <li><strong>Why pool lines:</strong> 25 years of quarters is 100 rows per line. Twenty lines stacked gives 2,000 context rows, with <code>line</code> as a category.</li>
        <li><strong>Budget likelihood:</strong> with 999 quantiles, the share of quantile columns above your threshold approximates the probability of beating it.</li>
      </ul>
      <div class="note">
        <p><strong>What to expect.</strong> A credible nonlinear challenger in minutes, with no fitted coefficients. It has no long-run equilibrium term and no sign constraints, and it will not hand you an elasticity. Test the scenario response before trusting it: one independent study found KumoRFM-2 sometimes ignored a decisive feature entirely. <span class="chip paper">paper</span></p>
      </div>
    </div>

    <div class="step">
      <h3>Unconditional baseline with Kumo Relational and PQL</h3>
      <p>Keep revenue as an event table and ask for a forecast per line. This gives a baseline with no scenario input.</p>
      <div class="codebox">
        <div class="cap"><span>Graph, query, predict</span><button class="copy" type="button">Copy</button></div>
<pre><code>import pandas as pd
from kumo_relational_client import RelationalClient, relational

T = relational.LocalTable
graph = relational.Graph(tables=[
    T(lines,   name="lines",   primary_key="line_id"),
    T(revenue, name="revenue", primary_key="rev_id",  time_column="week_end"),
    T(backlog, name="backlog", primary_key="deal_id", time_column="updated_at"),
])
graph.link("revenue", "line_id", "lines")
graph.link("backlog", "line_id", "lines")
graph.validate()

query = ("PREDICT SUM(revenue.amount, 0, 1, weeks) "
         "FORECAST 13 TIMEFRAMES "
         "FOR EACH lines.line_id")

with RelationalClient(url="http://localhost:8000") as client:
    fc = client.relational(graph).predict(
        query,
        indices=["advisory", "ficc", "equities"],
        anchor_time=pd.Timestamp("2026-09-26"),
        run_mode="normal",          # up to 5,000 context examples
        lag_timesteps=8,            # last 8 weekly targets as features
        use_prediction_time=True,   # lets it see quarter-end position
        random_seed=7,
    )</code></pre>
      </div>
      <div class="chips"><span class="chip illus">illustrative values</span><span>One row per entity per step. Column set read from the client code; confirm the step column on your version.</span></div>
      <div class="out">
        <table>
          <thead><tr><th>ENTITY</th><th>ANCHOR_TIMESTAMP</th><th>TIME</th><th class="n">PREDICTION</th></tr></thead>
          <tbody>
            <tr><td>advisory</td><td>2026-09-26</td><td>2026-10-03</td><td class="n">41.8</td></tr>
            <tr><td>advisory</td><td>2026-09-26</td><td>2026-10-10</td><td class="n">39.2</td></tr>
            <tr><td>ficc</td><td>2026-09-26</td><td>2026-10-03</td><td class="n">118.5</td></tr>
          </tbody>
        </table>
      </div>
      <div class="note warn">
        <p><strong>Why a macro table does not make this conditional.</strong> Rows dated after the anchor time are hidden from the model. That is how it prevents leakage, and it also hides your scenario path. PQL forecasts are "given everything up to today". <span class="chip judgment">judgment</span></p>
      </div>
    </div>

    <div class="step">
      <h3>Weekly tracker with Kumo Forecast, or Chronos-2 with a scenario</h3>
      <p>Rows are time steps. Targets go in <code>y_context</code>, past covariates in <code>x_context</code>, and the number of query rows sets the horizon.</p>
      <div class="codebox">
        <div class="cap"><span>Kumo Forecast · shape contract from the forward signature</span><button class="copy" type="button">Copy</button></div>
<pre><code>f32 = dict(dtype=torch.float32, device=device)
y  = torch.tensor(weekly[["revenue"]].values, **f32)             # [R, 1], R &gt;= 512
xc = torch.tensor(weekly[["backlog", "pipeline"]].values, **f32) # past only
H  = 13

kf = sdm.models.KumoForecast(cross_channel=True, device=device)
out = kf(
    x_context=xc,
    y_context=y,
    x_query=torch.empty(H, 0, **f32),   # no columns: horizon only
    alpha=0.7,   # 1.0 = direct forecast, lower blends in retrieved history
    k=64,        # neighbours retrieved
)
point = out.numerical                   # [13, 1], no intervals</code></pre>
      </div>
      <div class="codebox">
        <div class="cap"><span>Chronos-2 · scenario path as future-known covariates</span><button class="copy" type="button">Copy</button></div>
<pre><code>macro = ["gdp_g", "rate_10y", "equity_vol"]
c2 = sdm.models.Chronos2(device=device)
out = c2(
    x_context=torch.tensor(hist_q[macro].values, **f32),   # history of drivers
    y_context=torch.tensor(hist_q[["revenue"]].values, **f32),
    x_query=torch.tensor(scen_q[macro].values, **f32),     # scenario path
)                                       # 21 quantiles per step</code></pre>
      </div>
      <ul>
        <li>Retrieval only switches on when history is at least 512 plus the larger of 72 and your horizon. Below that, <code>alpha</code> is silently ignored. <span class="chip source">source</span></li>
        <li>Past covariates do nothing unless <code>cross_channel=True</code> or retrieval is active. <span class="chip source">source</span></li>
        <li>Missing values are zero-filled by the default recipe. Impute first. <span class="chip source">source</span></li>
        <li>For a budget probability from point forecasts, backtest and build intervals from the residuals. <span class="chip judgment">judgment</span></li>
      </ul>
    </div>
  </div>
</section>

<section id="vendors">
  <p class="eyebrow">4 · Example B</p>
  <h2>Vendor incident prediction</h2>
  <p class="lede">This is the shape Kumo Relational was built for: one entity table, several event tables hanging off it, and a question about the next window.</p>

  <div class="steps">
    <div class="step">
      <h3>Describe the tables</h3>
      <div class="codebox">
        <div class="cap"><span>Graph</span><button class="copy" type="button">Copy</button></div>
<pre><code>T = relational.LocalTable
graph = relational.Graph(tables=[
    T(vendors,     name="vendors",     primary_key="vendor_id"),
    T(incidents,   name="incidents",   primary_key="incident_id",
      time_column="opened_at"),
    T(contracts,   name="contracts",   primary_key="contract_id",
      time_column="start_date", end_time_column="end_date"),
    T(assessments, name="assessments", primary_key="assessment_id",
      time_column="assessed_at"),
    T(spend,       name="spend",       primary_key="invoice_id",
      time_column="invoice_date"),
])
for child in ["incidents", "contracts", "assessments", "spend"]:
    graph.link(child, "vendor_id", "vendors")

graph.print_metadata()   # check inferred column types
graph.validate()

# Also available: relational.Graph.from_duckdb("vendor.duckdb"),
# from_sqlite, from_snowflake, from_databricks, from_postgres</code></pre>
      </div>
      <div class="note warn">
        <p><strong>The leak to look for.</strong> <code>vendors</code> has no time column, so every column on it is visible at every anchor time. A "current risk rating" that was updated after an incident will leak the answer into your backtest. Move such fields into a dated table, or exclude them. <span class="chip judgment">judgment</span></p>
      </div>
    </div>

    <div class="step">
      <h3>Write the question in PQL</h3>
      <p>Shape: <code>PREDICT &lt;target&gt; FOR EACH &lt;entity key&gt; WHERE &lt;who&gt;</code>. Windows are <code>(column, start, end, unit)</code> relative to the anchor time. Units: seconds, minutes, hours, days, weeks, months.</p>
      <div class="codebox">
        <div class="cap"><span>Four useful targets</span><button class="copy" type="button">Copy</button></div>
<pre><code># 1. Any incident in the next 90 days, vendors with recent spend
PREDICT COUNT(incidents.*, 0, 90, days) &gt; 0
FOR EACH vendors.vendor_id
WHERE SUM(spend.amount, -180, 0, days) &gt; 0

# 2. How many incidents
PREDICT COUNT(incidents.*, 0, 90, days)
FOR EACH vendors.vendor_id

# 3. High-severity only
PREDICT COUNT(incidents.* WHERE incidents.severity = 'high', 0, 90, days) &gt; 0
FOR EACH vendors.vendor_id

# 4. Monthly counts for the next quarter
PREDICT COUNT(incidents.*, 0, 30, days)
FORECAST 3 TIMEFRAMES
FOR EACH vendors.vendor_id</code></pre>
      </div>
      <p>Supported aggregations: <code>SUM AVG MIN MAX COUNT</code>, plus <code>LIST_DISTINCT</code> on a foreign key for link prediction. <code>FIRST</code>, <code>LAST</code> and <code>COUNT_DISTINCT</code> are rejected by the foundation model. <span class="chip source">source</span></p>
    </div>

    <div class="step">
      <h3>Predict</h3>
      <div class="codebox">
        <div class="cap"><span>Score every vendor</span><button class="copy" type="button">Copy</button></div>
<pre><code>Q1 = ("PREDICT COUNT(incidents.*, 0, 90, days) &gt; 0 "
      "FOR EACH vendors.vendor_id "
      "WHERE SUM(spend.amount, -180, 0, days) &gt; 0")

with RelationalClient(url="http://localhost:8000") as client:
    model = client.relational(graph)
    risk = model.predict(
        Q1,
        indices=vendors["vendor_id"].tolist(),   # all 9,000+
        anchor_time=pd.Timestamp("2026-10-01"),
        run_mode="fast",
        batch_size="max",
        num_retries=2,
        random_seed=7,
    )</code></pre>
      </div>
      <div class="chips"><span class="chip illus">illustrative values</span><span>Probability columns are named after the class, upper-cased, with <code>_PROB</code>.</span></div>
      <div class="out">
        <table>
          <thead><tr><th>ENTITY</th><th>ANCHOR_TIMESTAMP</th><th>PREDICTION</th><th class="n">TRUE_PROB</th><th class="n">FALSE_PROB</th></tr></thead>
          <tbody>
            <tr><td>V-00412</td><td>2026-10-01</td><td>True</td><td class="n">0.71</td><td class="n">0.29</td></tr>
            <tr><td>V-03877</td><td>2026-10-01</td><td>False</td><td class="n">0.18</td><td class="n">0.82</td></tr>
            <tr><td>V-08120</td><td>2026-10-01</td><td>False</td><td class="n">0.03</td><td class="n">0.97</td></tr>
          </tbody>
        </table>
      </div>
      <ul>
        <li><code>indices</code> overrides the <code>WHERE</code> clause: every id you pass is scored, whether or not it meets the filter. The filter still shapes which examples become context. <span class="chip source">source</span></li>
        <li>For the count query, do not ask for the mean. On zero-inflated targets the server returns exactly 0.0 for everyone once about 40% of the predicted quantile grid sits at zero, with no error. Use the median, quantiles, or the binary target. <span class="chip source">source</span></li>
      </ul>
    </div>

    <div class="step">
      <h3>Backtest before you believe it</h3>
      <p>Pick past anchor dates, compute the true label yourself, predict as of each date, and join on the key.</p>
      <div class="codebox">
        <div class="cap"><span>Rolling-origin backtest</span><button class="copy" type="button">Copy</button></div>
<pre><code>from sklearn.metrics import roc_auc_score, average_precision_score

def label(incidents, anchor, days=90):
    end = anchor + pd.Timedelta(days=days)
    hit = incidents[incidents["opened_at"].between(anchor, end, inclusive="right")]
    return hit.groupby("vendor_id").size().gt(0)

rows = []
for anchor in pd.date_range("2025-01-01", "2026-04-01", freq="QS"):
    pred = model.predict(Q1, indices=ids, anchor_time=anchor,
                         run_mode="fast", random_seed=7)
    y = (pred["ENTITY"].map(label(incidents, anchor))
                       .fillna(False).astype(bool))
    rows.append(dict(anchor=anchor, base_rate=y.mean(),
                     auroc=roc_auc_score(y, pred["TRUE_PROB"]),
                     pr_auc=average_precision_score(y, pred["TRUE_PROB"])))
bt = pd.DataFrame(rows)</code></pre>
      </div>
      <p>Compare against the base rate and against a plain gradient-boosted model on hand-built aggregates. With rare events, read PR-AUC and lift in the top decile before AUROC. <span class="chip judgment">judgment</span></p>
    </div>

    <div class="step">
      <h3>Bring your own labels</h3>
      <p>When the label is not expressible in PQL, such as a "material incident" defined by a risk taxonomy, pass the labelled rows yourself. The graph still supplies the features.</p>
      <div class="codebox">
        <div class="cap"><span>predict_task</span><button class="copy" type="button">Copy</button></div>
<pre><code># train_df: ENTITY, TARGET, ANCHOR_TIMESTAMP   (labelled history)
# score_df: ENTITY, ANCHOR_TIMESTAMP           (what to score)
risk = model.predict_task(
    context=train_df,
    predict=score_df,
    task_type="binary_classification",
    entity_table="vendors",
    time_column="ANCHOR_TIMESTAMP",
    exclude_cols_dict={"vendors": ["current_risk_rating"]},
    run_mode="normal",
)</code></pre>
      </div>
    </div>
  </div>
</section>

<section id="tricks">
  <p class="eyebrow">5 · Tricks</p>
  <h2>From basic to advanced</h2>
  <p class="lede">Each card says what to do, why, and where the claim comes from. Filter by level.</p>
  <div class="filters" role="group" aria-label="Filter tricks by level">
    <button type="button" data-f="0" aria-pressed="true">All</button>
    <button type="button" data-f="1" aria-pressed="false">Basic</button>
    <button type="button" data-f="2" aria-pressed="false">Intermediate</button>
    <button type="button" data-f="3" aria-pressed="false">Advanced</button>
  </div>
  <p class="count" id="tricks-count" aria-live="polite"></p>
  <div id="tricks-list"></div>
</section>

<section id="explain">
  <p class="eyebrow">6 · Explainability</p>
  <h2>What you can get out of it</h2>
  <div class="codebox">
    <div class="cap"><span>Server route · one vendor at a time</span><button class="copy" type="button">Copy</button></div>
<pre><code>ex = model.predict(
    "PREDICT COUNT(incidents.*, 0, 90, days) &gt; 0 FOR vendors.vendor_id='V-00412'",
    explain=dict(skip_summary=True),   # keeps raw cell values on your network
)
ex.prediction    # the usual prediction frame
ex.cohorts       # global: per column and hop, value buckets with
                 #         population share and average target
ex.subgraphs     # local: sampled rows and cells, each scored 0 to 1</code></pre>
  </div>
  <p>Kumo's suggested column importance is the population-weighted variance of the bucket targets:</p>
  <div class="mathbox">
    <math display="block" aria-label="Importance of column c equals the sum over buckets b of population share p b times the squared difference between bucket target and overall target">
      <msub><mi>I</mi><mi>c</mi></msub><mo>=</mo>
      <munder><mo>&sum;</mo><mi>b</mi></munder>
      <msub><mi>p</mi><mi>b</mi></msub>
      <msup><mrow><mo>(</mo><msub><mover><mi>y</mi><mo>&macr;</mo></mover><mi>b</mi></msub><mo>&minus;</mo><mover><mi>y</mi><mo>&macr;</mo></mover><mo>)</mo></mrow><mn>2</mn></msup>
    </math>
  </div>
  <div class="codebox">
    <div class="cap"><span>In-process route · gradients for many rows at once</span><button class="copy" type="button">Copy</button></div>
<pre><code>from sdm.explain import GradientExplainer

attr, _ = GradientExplainer().explain(
    model, x_query,
    x_context=x_context, y_context=y_context,
)   # one attribution table per output column, shape [C, ..., rows, features]</code></pre>
  </div>
  <table class="wrap">
    <thead><tr><th>Fact</th><th>Consequence</th></tr></thead>
    <tbody>
      <tr><td>Server explanations cover exactly one entity, and only in fast mode. Higher modes are downgraded. <span class="chip source">source</span></td><td>Loop over a sample of vendors to build a global picture.</td></tr>
      <tr><td>The text summary posts the query, predictions and raw subgraph cell values to an OpenAI-compatible endpoint, OpenAI's by default. It only fires when <code>KUMO_RELATIONAL_EXPLAIN_LLM_API_KEY</code> is set. <span class="chip source">source</span></td><td>Pass <code>skip_summary=True</code>, or point the base URL at an internal model.</td></tr>
      <tr><td>Gradients are taken against preprocessed inputs and need exactly one estimator. <span class="chip source">source</span></td><td>Good for ranking drivers. Not in the units of your raw columns.</td></tr>
      <tr><td>Nvidia says to read all of it as association, not cause. <span class="chip docs">docs</span></td><td>Nothing sums to the prediction, so there is no additive decomposition like an EBM shape function or SHAP.</td></tr>
    </tbody>
  </table>
</section>

<section id="limits">
  <p class="eyebrow">7 · Reference</p>
  <h2>Hard limits</h2>
  <div class="out">
    <table class="wrap">
      <thead><tr><th>Model</th><th>Limit</th><th>Value</th></tr></thead>
      <tbody>
        <tr><td>Relational</td><td>Context examples by run mode</td><td>debug 100 · fast 1,000 · normal 5,000 · best 10,000</td></tr>
        <tr><td>Relational</td><td>Default fan-out per hop</td><td>debug [16,16,4,4,1,1] · fast [32,32,8,8,4,4] · normal and best [64,64,8,8,4,4]</td></tr>
        <tr><td>Relational</td><td>Hops / tables</td><td>6 / 15</td></tr>
        <tr><td>Relational</td><td>Ensemble size on the server</td><td>1 to 4 estimators</td></tr>
        <tr><td>Relational</td><td>Forecast or ranking steps</td><td>200 calls</td></tr>
        <tr><td>Relational</td><td>Request body</td><td>30 MiB per call</td></tr>
        <tr><td>Relational</td><td>Explanation</td><td>1 entity, fast mode</td></tr>
        <tr><td>Tabular</td><td>Pretraining scope</td><td>60,000 rows × 100 columns</td></tr>
        <tr><td>Tabular</td><td>Columns used per estimator</td><td>500</td></tr>
        <tr><td>Forecast</td><td>Minimum history</td><td>512 steps</td></tr>
        <tr><td>Forecast</td><td>Native horizon</td><td>72 steps</td></tr>
        <tr><td>Forecast</td><td>Future covariates / intervals</td><td>None / none</td></tr>
        <tr><td>Chronos-2</td><td>Context / single-pass horizon</td><td>8,192 / 1,024 steps</td></tr>
        <tr><td>All</td><td>Runtime</td><td>Python 3.11+, PyTorch 2.7+ in process; server GPUs A10G, L4, L40S, H100</td></tr>
        <tr><td>All</td><td>Licences</td><td>Code Apache-2.0. Tabular and Relational weights OpenMDW-1.1; Forecast weights Apache-2.0. The NIM container has its own Nvidia terms.</td></tr>
      </tbody>
    </table>
  </div>
</section>

<footer>
  <p>Sources: package code for structured-data-models 0.3.0, kumo-relational-client 1.0.2 and kumo-relational-engine 1.0.2 on PyPI; Nvidia Kumo documentation at docs.nvidia.com/sdgm; "Why Tabular Foundation Models Excel on Relational Data They Have Never Seen" (arXiv 2611.02936).</p>
  <p>Built 28 Nov 2026. Package APIs move quickly: recheck signatures against the version you install.</p>
</footer>

</main>

<script type="application/json" id="tricks-data">
[
 {"l":1,"t":"Declare keys and time columns yourself","w":"Inference guesses from names and values. A wrong time column silently changes what the model is allowed to see.","c":"T(incidents, name=\"incidents\", primary_key=\"incident_id\", time_column=\"opened_at\")\ngraph.print_metadata(); graph.print_links()","s":"source"},
 {"l":1,"t":"Give every event table a time column","w":"Only rows dated at or before the anchor are visible. A table with no time column is visible in full at every anchor, including state that was written later.","c":"","s":"judgment"},
 {"l":1,"t":"Use end_time_column for things that expire","w":"Contracts, assessments and ratings have a validity window. Declaring the end stops an expired row from counting as live.","c":"T(contracts, name=\"contracts\", primary_key=\"contract_id\",\n  time_column=\"start_date\", end_time_column=\"end_date\")","s":"source"},
 {"l":1,"t":"Start in debug mode","w":"100 context examples returns in seconds. Use it to check that the query parses and the output looks sane, then scale up.","c":"model.predict(query, indices=ids[:20], run_mode=\"debug\")","s":"source"},
 {"l":1,"t":"Match the query population to who you score","w":"Context examples are sampled using the query's own filter. Leave the filter off and the model learns from dormant entities you will never score. Nvidia's tuning guide lists this first.","c":"... FOR EACH vendors.vendor_id\nWHERE SUM(spend.amount, -180, 0, days) > 0","s":"docs"},
 {"l":1,"t":"Fix the seed","w":"Context and neighbours are sampled. Without a seed, two runs differ and you cannot tell a tuning gain from noise. The SQLite and Snowflake backends cannot seed their row sampling.","c":"model.predict(query, indices=ids, random_seed=7)","s":"source"},
 {"l":1,"t":"Choose the point statistic on purpose","w":"Regression returns the median by default. If you will add predictions up to a total, the mean is the right statistic, except on zero-heavy targets where it collapses to 0.0.","c":"inference_config=dict(output_type=\"mean\")   # or \"median\", \"quantiles\"","s":"source"},
 {"l":1,"t":"Model growth, not levels","w":"In-context models predict within the range of targets they are shown. Log differences or ratios to budget keep next year's number inside that range.","c":"hist[\"y\"] = hist.groupby(\"line\")[\"revenue\"].transform(lambda s: np.log(s).diff())","s":"judgment"},

 {"l":2,"t":"Climb the run-mode ladder","w":"Run mode sets how many labelled examples the model sees: 100, 1,000, 5,000 or 10,000. More context usually helps rare-event tasks most, at the cost of latency and request size.","c":"for mode in [\"fast\", \"normal\", \"best\"]:\n    model.predict(query, indices=ids, run_mode=mode, random_seed=7)","s":"source"},
 {"l":2,"t":"Set the neighbourhood explicitly","w":"Each list entry is one hop and its fan-out. Wider is not reliably better: Nvidia's guide warns against assuming so and asks you to measure. For vendors, one wide hop covers every event table.","c":"model.predict(query, indices=ids, num_neighbors=[64])        # one wide hop\nmodel.predict(query, indices=ids, num_neighbors=[32, 8])     # two hops","s":"docs"},
 {"l":2,"t":"Add lagged targets","w":"Feeds the last k target windows in as features. For a count or sum over a rolling window this is the single most informative input, the same idea as an autoregressive term.","c":"model.predict(query, indices=ids, lag_timesteps=4)","s":"source"},
 {"l":2,"t":"Expose the calendar","w":"Adds the anchor timestamp as a feature. Worth testing when quarter-end or year-end position matters; leave it off otherwise.","c":"model.predict(query, indices=ids, use_prediction_time=True)","s":"docs"},
 {"l":2,"t":"Cap the context date","w":"Limits how recent the labelled examples may be, independently of the prediction date. Use it for honest backtests and to exclude a regime you do not want learned.","c":"model.predict(query, indices=ids,\n    anchor_time=pd.Timestamp(\"2026-10-01\"),\n    context_anchor_time=pd.Timestamp(\"2026-06-30\"))","s":"source"},
 {"l":2,"t":"Ensemble","w":"Several estimators with shuffled columns, hops and classes, then averaged. The server allows 1 to 4, and a deployment may reject any value other than its configured one. In process, the quickstart uses 8.","c":"inference_config=dict(num_estimators=4, column_shuffle=True,\n                      hop_shuffle=True, class_shuffle=True)","s":"source"},
 {"l":2,"t":"Ask for the distribution","w":"Quantiles turn a point forecast into a likelihood. The server adds Q_ columns; in process you get q001 to q999, so the share of columns above a threshold approximates the chance of exceeding it.","c":"inference_config=dict(output_type=\"quantiles\")\n# in process:\np_beat = (out.to_arrow().to_pandas() > budget_growth).mean(axis=1)","s":"source"},
 {"l":2,"t":"Give strict filters more sampling passes","w":"A narrow WHERE clause or a rare label means few valid context examples per pass. Raising the iteration cap lets the sampler keep looking.","c":"model.predict(query, indices=ids, max_pq_iterations=30)","s":"source"},
 {"l":2,"t":"Batch large entity sets","w":"Scoring 9,000 vendors in one request can exceed the body limit. Batching uploads the context once and reuses it, provided a seed is set.","c":"model.predict(query, indices=ids, batch_size=\"max\", num_retries=2, random_seed=7)","s":"source"},
 {"l":2,"t":"Drop leaky or noisy columns","w":"Free-text notes, post-event status fields and surrogate ids add noise or leak. Remove them from the frame, or exclude them per table.","c":"model.predict_task(..., exclude_cols_dict={\"vendors\": [\"current_risk_rating\"]})","s":"source"},
 {"l":2,"t":"Pool related series","w":"One business line gives about 100 quarterly rows. Stacking lines with the line as a category gives the model thousands of rows and lets it share structure across lines.","c":"","s":"judgment"},
 {"l":2,"t":"Mind wide tables","w":"Each estimator uses at most 500 columns. With more, some columns are never seen unless you raise the estimator count.","c":"num_estimators = math.ceil(n_columns / 500)","s":"source"},

 {"l":3,"t":"Curate the context yourself","w":"predict_task takes your own labelled rows. That lets you stratify by tier, use several anchor dates, or oversample the rare positives. Oversampling shifts the base rate, so recalibrate the probabilities afterwards.","c":"model.predict_task(context=train_df, predict=score_df,\n    task_type=\"binary_classification\", entity_table=\"vendors\")","s":"source"},
 {"l":3,"t":"Build a rolling-origin harness","w":"One anchor date is one draw. Loop over quarters, compute labels in pandas, join on the key and record every setting. Nvidia's guide asks for the same: fixed evaluation set, one factor changed at a time.","c":"","s":"docs"},
 {"l":3,"t":"Calibrate on the backtest","w":"Raw probabilities from an in-context model track the context base rate, not necessarily yours. Fit isotonic or Platt scaling on backtest predictions; for point forecasts, build conformal intervals from backtest residuals.","c":"from sklearn.isotonic import IsotonicRegression\ncal = IsotonicRegression(out_of_bounds=\"clip\").fit(p_backtest, y_backtest)","s":"judgment"},
 {"l":3,"t":"Run a scenario sensitivity test","w":"Shock one driver up and down with everything else fixed and check the sign and size of the response. An independent study found KumoRFM-2 gained little from an added decisive feature and in some settings did not use it at all.","c":"up, dn = scen.copy(), scen.copy()\nup[\"gdp_g\"] += 0.01; dn[\"gdp_g\"] -= 0.01   # then predict all three","s":"paper"},
 {"l":3,"t":"Use it on residuals","w":"Keep the structural model for the long-run relationship and the coefficient story. Fit Kumo on its residuals to pick up nonlinear or cross-line effects, and report the two parts separately.","c":"","s":"judgment"},
 {"l":3,"t":"Take the embeddings","w":"Each prediction can return the model's embedding of that entity. Feed them to a transparent model as features, or cluster vendors to find look-alikes of a known problem vendor.","c":"emb = model.predict(query, indices=ids, return_embeddings=True)[\"EMBEDDINGS\"]","s":"source"},
 {"l":3,"t":"Cache the context for repeated scoring","w":"In process, fit once on the context and call predict on each batch. The context is encoded a single time. Kumo Forecast does not support fit.","c":"model.fit(x=x_context, y=y_context, num_estimators=8)\nfor batch in batches: model.predict(batch)\nmodel.clear()","s":"source"},
 {"l":3,"t":"Bridge date-keyed tables","w":"A macro table keyed by date has no foreign key to a business line. Add a periods table and link both to it. Each bridge costs a hop, so raise the hop count to reach it.","c":"graph.link(\"revenue\", \"period_id\", \"periods\")\ngraph.link(\"macro\",   \"period_id\", \"periods\")","s":"judgment"},
 {"l":3,"t":"Vary context per estimator","w":"In process, leaving num_estimators unset lets a leading dimension of the inputs act as the ensemble axis, so each estimator can see a different context sample. A bagging scheme you control.","c":"","s":"source"},
 {"l":3,"t":"Fine-tune only when context tuning plateaus","w":"Kumo Engine trains or fine-tunes on your own data and needs a GPU Linux environment. Kumo claims 10 to 30 percent gains from fine-tuning; treat that as a vendor figure and measure on your backtest.","c":"pip install kumo-engine","s":"docs"},
 {"l":3,"t":"Plan for a closed network","w":"Weights are fetched from Hugging Face on first use, and the explanation summary calls an outside model. Mirror the weights, run offline, and skip or redirect the summary.","c":"HF_HUB_OFFLINE=1\nexplain=dict(skip_summary=True)","s":"judgment"}
]
</script>

<script>
(function () {
  var names = {1: "Basic", 2: "Intermediate", 3: "Advanced"};
  var data = [];
  try { data = JSON.parse(document.getElementById("tricks-data").textContent); } catch (e) { data = []; }
  var list = document.getElementById("tricks-list");
  var count = document.getElementById("tricks-count");

  function el(tag, cls, text) {
    var n = document.createElement(tag);
    if (cls) n.className = cls;
    if (text != null) n.textContent = text;
    return n;
  }
  function codebox(text) {
    var box = el("div", "codebox");
    var pre = el("pre");
    pre.appendChild(el("code", null, text));
    box.appendChild(pre);
    return box;
  }
  function render(level) {
    list.textContent = "";
    var shown = 0;
    data.forEach(function (d) {
      if (level && d.l !== level) return;
      shown++;
      var card = el("article", "card trick");
      card.dataset.level = d.l;
      var head = el("div", "chips");
      head.appendChild(el("span", "lv", names[d.l]));
      head.appendChild(el("span", "chip " + d.s, d.s));
      card.appendChild(head);
      card.appendChild(el("h3", null, d.t));
      card.appendChild(el("p", null, d.w));
      if (d.c) card.appendChild(codebox(d.c));
      list.appendChild(card);
    });
    count.textContent = shown + " of " + data.length + " tricks shown";
  }
  var buttons = document.querySelectorAll(".filters button");
  buttons.forEach(function (b) {
    b.addEventListener("click", function () {
      buttons.forEach(function (o) { o.setAttribute("aria-pressed", o === b ? "true" : "false"); });
      render(Number(b.dataset.f));
    });
  });
  render(0);

  document.querySelectorAll("button.copy").forEach(function (b) {
    b.addEventListener("click", function () {
      var code = b.closest(".codebox").querySelector("code").textContent;
      var done = function (msg) { b.textContent = msg; setTimeout(function () { b.textContent = "Copy"; }, 1400); };
      try {
        navigator.clipboard.writeText(code).then(function () { done("Copied"); }, function () { done("Select to copy"); });
      } catch (e) { done("Select to copy"); }
    });
  });
})();
</script>
</body>
</html>
~~~~~~
<!-- END FILE -->
