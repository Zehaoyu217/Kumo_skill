# Kumo Tabular

In-context prediction: no training. The context rows carry the target; the model reads them and predicts the query rows in one forward pass. [claim: api-cache]

## Build the rows

- `tools/tabular.py: tables()` encodes context and query in one `sdm.TableTensor.from_pandas` call and slices it. Encoding them separately gave identical predictions in sdm 0.3.0, even for a query with a subset of the categories or an unseen one, so either way is safe. [claim: api-one-frame=refuted]
- For a forecast, put one row per entity and period with the target and its drivers on the same row; for an h-period-ahead forecast use only lags of h or more, so every query row has them. [claim: tab-panel-vs-linear]
- Predict a growth rate or a ratio, not a level: a level that trends out of the context range is extrapolation, and here growth beat level on every seed. [claim: tab-growth-not-level]
- Use all the context history you have: on the panel, all 84 quarters per line beat the last 25 on every seed. [claim: tab-context-more]
- Add your strongest hand-built features: a near-oracle column closed about 93 percent of the gap to the oracle on average, so the model does use a decisive feature. [claim: tab-golden-feature=refuted]
- Declare categorical columns explicitly in `infer_stypes(overrides=...)`, including integer codes such as quarter or line. [claim: tab-quantile-coverage]

## Call it

- `size` defaults to `"large"`. Small has 28.5M parameters, medium 62.5M, large 215.7M. [claim: lim-tabular-small-params]
- Time grows linearly with `num_estimators`, and large costs 3 to 7 times small. [claim: cost-linear-estimators]
- More estimators did not reliably lower error on the panel: 8 against 1 split across seeds, and 1 had the lower mean RMSE; start at the default and add estimators only if a backtest says so. [claim: tab-estimators=mixed]
- `fit(x=, y=)` then `predict(x)` caches the context; repeated predicts agree exactly. [claim: api-cache]
- Classification: always pass `generator=torch.Generator(device=...).manual_seed(k)` and read columns by label: without a seed the column order flips between runs, and with one it is fixed but not sorted. [claim: api-class-order, api-seeded-order-unsorted]
- `sdm.evaluation.to_class_indices(probs, labels)` aligns probability columns with labels by name. [claim: api-to-class-indices]

## Quantiles

- Regression returns 999 quantiles; q050 to q950 covered close to 90 percent and q250 to q750 close to 50 percent of outcomes here. Use them as intervals and as probabilities of beating a threshold. [claim: tab-quantile-coverage]

## Against baselines

- Pooled Kumo Tabular beat a linear ridge on a macro panel with a kink, in 9 of 10 seeds (mean RMSE 0.0281 against 0.0351). [claim: tab-panel-vs-linear]
- A ridge given the true nonlinearity (the kink term) matched Kumo Tabular within 0.001 RMSE: the gain is the nonlinearity nobody specified, so fit the linear baseline and one with every nonlinear term you know of, and report all of them. [claim: tab-kink-ridge-ties]
- Pooling all lines into one context beat one context per line (mean RMSE 0.0281 against 0.0290 over 10 seeds). [claim: tab-pooling]
- On the vendor incident task, Kumo Tabular on as-of features scored within 0.02 AUROC of a gradient-boosting baseline on the same rows. [claim: tab-vendor-vs-gbm]

## Class balance

- Do not oversample by duplicating positive rows: on the vendor task, duplicates to a 30 percent positive share lowered AUROC by about 0.1 and pushed predicted probabilities down, not up. [claim: tab-duplicates-hurt, tab-oversample-calibration=refuted]
- To raise the positive share, drop negative rows at random instead (no duplicates); that shifted probabilities up. Read the outputs as scores until recalibrated on held-out context rows. [claim: tab-undersample-shift]
- The natural base rate in the context gave the best ranking here; rebalance only when you have a reason. [claim: tab-duplicates-hurt]

## Upstream documentation, untested

- Large against small on the panel: large had the lower RMSE in 9 of 10 seeds, about 2 percent lower on average, but one seed carried most of the gain and the 2-standard-error test was inconclusive; try small first. [doc: K1-08, inconclusive]
