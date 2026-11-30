# Relational data: Kumo Relational in process, and PQL through a NIM

## Graph construction

- Give every event table a time column; a column on a table with no time column is visible in full at every anchor and leaked the future in a backtest (AUROC inflated by more than 0.05). [claim: leak-static-table]
- `tools/relational.py: graph()` builds the `kumo_relational_client.relational.Graph` and raises on any non-key column of an undated table unless you allow it by `table.column` with a reason. [claim: guards-tested]
- `relational.LocalTable(df, name=, primary_key=, time_column=, end_time_column=)`, `graph.link(child, fkey, parent)`, `graph.validate()` build and check a graph offline. [claim: rel-graph-offline]

## Kumo Relational in process (no server)

- Sample related tables with `sdm.relational.RelationalSampler(data, time_columns={...})` and `task_time_column=` on the task table: no sampled related row was dated after the task row's time. [claim: rel-sampler-asof]
- The sampler needs `pyg-lib`, which `sdm` does not declare; without it `RelationalSampler(...)` raises `ImportError` (install: `ops.md`). [claim: ops-pyg-lib]
- Build the `RelationalData` and sample on CPU (the sampler refuses MPS tensors), then move the sampled task table and `related_tables` to the model's device with `.to(device)`. [claim: rel-sampler-cpu]
- On MPS, set `PYTORCH_ENABLE_MPS_FALLBACK=1` before Python starts: the Kumo Relational forward calls `aten::_convert_indices_from_coo_to_csr`, which MPS lacks, and raises `NotImplementedError`; with the variable that op runs on CPU and the forward completes. [claim: rel-mps-fallback]
- On the vendor backtest it scored below Kumo Tabular on hand-built as-of features over the same rows at matched estimators, on every one of 5 seeds: AUROC 0.730 against 0.773 with 1 estimator each, 0.746 against 0.773 with 4 (one hop of 64 neighbours; the first test, 3 seeds: 0.704 against 0.760). Build as-of features and use Kumo Tabular first; run Kumo Relational only as a comparison on the same rows. [claim: rel-inprocess=refuted]
- Gradient boosting on the same as-of rows scored 0.724, level with Kumo Relational (ahead of it in 1 of 5 seeds). [claim: rel-vs-gbm=mixed]
- Four estimators raised its AUROC by 0.015 (in 4 of 5 seeds, not settled on 5) for about 7 times the forward time. [claim: rel-estimators=mixed]
- Fan-out (`num_neighbors`): no vendor had more than 39 related rows of a kind before an anchor, so 64 and 256 neighbours sampled the same rows and scored the same; 16 trimmed most vendors' spend history and scored 0.736 against 0.730. Count an entity's related rows before raising the fan-out. [claim: rel-neighbors=mixed]

## PQL

- Check a query's grammar offline with `tools/relational.py: check_pql()`; names are not resolved offline. [claim: api-pql-grammar]
- The client validates nothing before a server answers: `predict` calls `/v1/health/ready` first, so a bad query and a good one fail the same way without a NIM. [claim: api-pql-health-first]
- One call scores at most 1,000 prediction rows (200 for temporal link prediction) and evaluates at most 2,000 (400); see `limits.md` for run modes, fan-outs and the 30 MiB request limit. [claim: lim-pred-size]
- Pass `explain=dict(skip_summary=True)`: with `KUMO_RELATIONAL_EXPLAIN_LLM_API_KEY` set, the client otherwise posts predictions and raw subgraph values to an external endpoint; `tools/relational.py: predict()` refuses that. [claim: guards-tested]



## Upstream documentation, untested

Not verified here: stated by Nvidia, a paper or the brief, or measured without a clear verdict. Use only where it changes what you do. [claim: ops-macos-install]

These need a NIM server; Phase 2 did not run. [doc: brief, Phase 2 not run]
- Aggregations accepted: `SUM AVG MIN MAX COUNT`, and `LIST_DISTINCT` on a foreign key; `FIRST`, `LAST`, `COUNT_DISTINCT` are rejected. Time units: seconds to months. [doc: brief, source read]
- Prediction frames carry `ENTITY`, `ANCHOR_TIMESTAMP`, `PREDICTION`, `<CLASS>_PROB`, `Q_<level>`, `EMBEDDINGS`, and `TIME` for forecasts; never observed on a live call. [doc: brief, source read]
- `indices` are scored even when they fail the query's `WHERE` filter. [doc: brief, source read]
- `output_type="mean"` returns exactly 0.0 on zero-heavy counts. [doc: brief, source read]
- Explanations need exactly one entity, and normal and best run modes are downgraded to fast. [doc: brief, source read]
- `random_seed` makes two runs identical on the local backend. [doc: brief, source read]
- Nvidia's tuning guide: align the query population with who is scored, fix the evaluation set, change one factor at a time; in its example one wide hop `[64]` beat `[32, 32]`. [doc: docs.nvidia.com/sdgm]
- Independent benchmarks put flattening plus a tabular foundation model level with or ahead of KumoRFM-2 on average AUROC (4DBInfer, RelBench), and found the vendor's protocol lets test entities see rows after the cutoff. [doc: arXiv 2611.02936, 2608.16319]
