# Backtests, baselines and leak checks

## Every score has a baseline on the same rows

- Fit the baseline on the same context rows and score it on the same query rows; report both or neither (`tools/tabular.py: report()` refuses one without the other). [claim: guards-tested]
- Regression panels: a historical mean by entity, a pooled ridge, a ridge with any known nonlinearity, and a linear model per entity when entities have their own slopes; Kumo Tabular beat the pooled ridge (one slope for every line) in 19 of 20 seeds. [claim: tab-panel-vs-linear]
- A ridge per line with the kink term (the generator's form) was ahead of Kumo Tabular in 5 of 10 fresh seeds (0.0268 against 0.0278): neither won. Without the kink a ridge per line was no better than the pooled ridge, and pooled gradient boosting trailed Kumo on every seed. [claim: tab-panel-perline-kink-wins=mixed, tab-panel-vs-perline, tab-panel-vs-gbm]
- The panel experiments feed same-quarter drivers and a 4-quarter lag of y into a 16-quarter test block, so quarters 5 to 16 use realised lags (teacher forcing). Scored on the first 4 quarters alone, Kumo Tabular still beat the pooled ridge (0.0271 against 0.0326, 9 of 10 seeds); score the steps you would actually know, or forecast the lags too. [claim: tab-panel-vs-linear-h4]
- Against the pooled ridge with the true kink, Kumo Tabular missed badly on 3 of 10 fresh seeds (RMSE about 0.04 against 0.03) and tied elsewhere; look at the worst seeds, not only the mean. Whether the two differ beyond 0.001 RMSE is not settled. [claim: tab-kink-ridge-ties=untested]
- Binary events: a gradient-boosting model on the same as-of features (scikit-learn `HistGradientBoostingClassifier`); Kumo Tabular landed within 0.02 AUROC of it. [claim: tab-vendor-vs-gbm]
- Weekly series: a seasonal-naive forecast and ETS (statsmodels); both beat Kumo Forecast here. [claim: fc-beats-naive=refuted, fc-beats-ets=refuted]
- One series with given drivers: `tools/series.py: backtest()` scores five simple forecasts (last value, last season, mean of the last one and two seasons, each period's mean over three seasons) from the same rolling origins as the models, by horizon block. MASE's scale is the history's mean absolute one-season change up to each origin; MAPE leaves out the actuals that are zero, of the other sign or under 5 percent of the typical level, and says how many (`series.wmape` has every one). [claim: series-tested]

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

- Three seeds with the small model were not enough: pooled against split and Kumo against the linear ridge looked split at 3 seeds and settled at 10 with the large model, while 8 estimators beat 1 at 3 seeds and split at 10. Run the full pass before you write a rule. [doc: first_pass_verdict in kb/results/verdicts.jsonl]
- Never use query rows for a choice: tuning, calibration (for example an isotonic fit) and model selection use held-out context rows or an earlier anchor. This is the brief's method rule; no experiment here measures the optimism of breaking it. [doc: brief constraint]
- On 4DBInfer and RelBench, independent reproductions scored KumoRFM-2 below flattening plus a tabular foundation model on average AUROC; benchmark against a baseline, never assume a win. [doc: arXiv 2611.02936, 2608.16319]
- Kumo's fine-tuning claim of 10 to 30 percent gains is a vendor figure. [doc: kumo.ai]
