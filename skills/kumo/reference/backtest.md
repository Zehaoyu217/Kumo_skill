# Backtests, baselines and leak checks

## Every score has a baseline on the same rows

- Fit the baseline on the same context rows and score it on the same query rows; report both or neither (`tools/tabular.py: report()` refuses one without the other). [claim: guards-tested]
- Regression panels: a historical mean by entity, a pooled ridge, a ridge with any known nonlinearity, and a linear model per entity when entities have their own slopes; Kumo Tabular beat the pooled ridge (one slope for every line) in 19 of 20 seeds. [claim: tab-panel-vs-linear]
- The ridge with the true kink was not beaten on average, because Kumo Tabular missed badly on 3 of 10 fresh seeds; look at the worst seeds, not only the mean. [claim: tab-kink-ridge-ties=refuted]
- Binary events: a gradient-boosting model on the same as-of features (scikit-learn `HistGradientBoostingClassifier`); Kumo Tabular landed within 0.02 AUROC of it. [claim: tab-vendor-vs-gbm]
- Weekly series: a seasonal-naive forecast and ETS (statsmodels); both beat Kumo Forecast here. [claim: fc-beats-naive=refuted, fc-beats-ets=refuted]

## As-of features and leaks

- Compute every feature from rows dated at or before the anchor, and the label from rows strictly after it. [claim: leak-static-table]
- A planted "current risk rating" on an undated table inflated backtest AUROC from 0.764 to 0.854 (10 seeds), and the `undated_table_columns` guard flagged it. [claim: leak-static-table]

## Rare events and calibration

- Report AUROC, PR-AUC and top-decile lift together with the base rate. [claim: tab-vendor-vs-gbm]
- Duplicating positive rows to rebalance the context hurt the ranking; keep the natural base rate, or drop negatives without duplicating. [claim: tab-duplicates-hurt]

## Repeat over seeds

- One run is an anecdote: comparisons here flipped between seeds or origins (8 estimators against 1, retrieval on against off); decide on several seeds or rolling origins. [claim: tab-estimators=mixed, fc-darr=mixed]



## Upstream documentation, untested

Not verified here: stated by Nvidia, a paper or the brief, or measured without a clear verdict. Use only where it changes what you do. [claim: ops-macos-install]

- A linear model per line with the kink term was not run here; a reviewer's recomputation on the same 20 panels found it ahead of Kumo Tabular in 14 (mean 0.0027 RMSE). The panel experiments also feed same-quarter drivers and a 4-quarter lag of y into a 16-quarter test block, so their scores are 4-step predictions with known drivers. [doc: grill round 5 recomputation, not rerun here]
- Three seeds with the small model were not enough: pooled against split and Kumo against the linear ridge looked split at 3 seeds and settled at 10 with the large model, while 8 estimators beat 1 at 3 seeds and split at 10. Run the full pass before you write a rule. [doc: first_pass_verdict in kb/results/verdicts.jsonl]
- Never use query rows for a choice: tuning, calibration (for example an isotonic fit) and model selection use held-out context rows or an earlier anchor. This is the brief's method rule; no experiment here measures the optimism of breaking it. [doc: brief constraint]
- On 4DBInfer and RelBench, independent reproductions scored KumoRFM-2 below flattening plus a tabular foundation model on average AUROC; benchmark against a baseline, never assume a win. [doc: arXiv 2611.02936, 2608.16319]
- Kumo's fine-tuning claim of 10 to 30 percent gains is a vendor figure. [doc: kumo.ai]
