---
id: E001
slug: adventureworks-repeat-orders
title: AdventureWorks repeat orders in 90 days: baseline and one plan variant
status: planned        # planned | confirmed | running | done | abandoned
created: 2026-11-28
---

# E001: AdventureWorks repeat orders in 90 days: baseline and one plan variant

The workspace's first experiment, seeded from the docs' own example
(`docs/kumo-engine/user-code-guide/code-examples/linux-deployment/binary-classification.md`).
Its first job is to prove the pipeline end to end on this machine. The variant below is a
proposal until the user confirms it.

## Question

Does widening neighbour sampling change validation ranking quality for repeat-order prediction
enough to be worth its training cost, compared with the plan Kumo suggests?

## Hypothesis and decision rule

- Hypothesis: more sampled neighbours per hop give the model more order history per customer,
  so validation AUROC rises.
- Primary metric: validation AUROC. The exact key is read from the baseline's
  `training_result.metrics`; write it here after the smoke run. Direction: max.
- Decision (proposed): adopt the variant if validation AUROC improves by at least 0.01 under the
  same protocol and training time grows by less than 2x; otherwise keep the suggested plan.

## Data and graph (to confirm)

- Input: `$KUMO_DATA/adventureworks-inputs`, prepared by the engine repo's scripts:
  `$KUMO_SRC/examples/kumo-example-notebooks/kumo-engine/retail/sdk-code-examples/adventureworks_data/`
  `local_kumo_engine_download_adventureworks.py <source-dir>` then
  `local_kumo_engine_prepare_adventureworks.py <source-dir> <inputs-dir>` (Microsoft's public
  AdventureWorks OLTP extracts, checksums pinned; see `docs/kumo-engine/examples/linux-local-examples.md`).
- Tables: Customer (PK CustomerID), Product (PK ProductID), SalesOrderHeader (PK SalesOrderID,
  time OrderDate, → Customer), SalesOrderDetail (PK SalesOrderDetailID, time ModifiedDate,
  → SalesOrderHeader, Customer, Product).

## Task (to confirm)

```text
PREDICT COUNT(SalesOrderHeader.*, 0, 90, days) > 0
FOR EACH Customer.CustomerID
WHERE COUNT(SalesOrderHeader.*, -365, 0, days) > 0
```

- Task type: binary classification · Entity: customer · Window: next 90 days ·
  Population: customers with an order in the previous 365 days · Prediction time: 2025-06-30T00:00:00 (naive, UTC)

## Protocol (fixed for every run; passed to `Run(protocol=...)`)

- `query`: the PQL above, verbatim · `prediction_time`: "2025-06-30T00:00:00" ·
  `split`: Kumo default training-table plan · `metrics`/`tune_metric`: as suggested by the
  baseline plan, recorded in its plan.json, then held fixed for the variant.

## Variants

| label | what changes vs baseline | how (ModelPlan field) |
|---|---|---|
| smoke | 1 trial, 3 epochs, no refits; pipeline check only | `training_job.num_experiments=1`, `refit_trainval=False`, `refit_full=False`, `optimization.max_epochs=3` |
| baseline | nothing | `pquery.suggest_model_plan(snapshot, run_mode=RunMode.FAST)` |
| wide-sampling (proposed) | neighbours per hop | `neighbor_sampling.num_neighbors = [[32, 16]]` (record the baseline's value first) |

## Budget

- FAST run mode; trial count and refits as suggested, recorded in plan.json. Device: `mps` on
  this Mac (or `cpu`). Expected wall time: unknown until the smoke run; note it here afterwards.
- The smoke run decides nothing; only baseline and wide-sampling are compared.

## Script

`run_e001.py` in this folder: the repo's `local_kumo_engine_adventureworks_binary.py` adapted by
kumo-data-science, wrapped in `kumo_exp.Run` (see the kumo-experiments skill, step 3), with
`--variant smoke|baseline|wide-sampling`. Not written yet; it waits for the graph and task to be confirmed.

## Runs

Recorded under `runs/` by `lib/kumo_exp.py`. Inspect with `bin/kumo-exp show E001` and
`bin/kumo-exp compare E001`. Write the verdict in `RESULT.md` (template: `../_template/RESULT.md`).
