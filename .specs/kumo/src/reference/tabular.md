# Kumo Tabular

In-context prediction: no training. The context rows carry the target; the model reads them and predicts the query rows in one forward pass. [claim: api-cache]

## Build the rows

- `tools/tabular.py: tables()` encodes context and query in one `sdm.TableTensor.from_pandas` call and slices it. Encoding them separately gave identical predictions in sdm 0.3.0, even for a query with a subset of the categories or an unseen one, so either way is safe. [claim: api-one-frame=refuted]
- For a forecast, put one row per entity and period with the target and its drivers on the same row; for an h-period-ahead forecast use only lags of h or more, so every query row has them. [claim: tab-panel-vs-linear=mixed]
- Predict a growth rate or a ratio, not a level: a level that trends out of the context range is extrapolation, and here growth beat level on every seed. [claim: tab-growth-not-level]
- Use all the context history you have: on the panel, all 84 quarters per line beat the last 25 on every seed. [claim: tab-context-more]
- Add your strongest hand-built features: a near-oracle column closed most of the gap to the oracle, so the model does use a decisive feature. [claim: tab-golden-feature=refuted]
- Declare categorical columns explicitly in `infer_stypes(overrides=...)`, including integer codes such as quarter or line. [claim: tab-quantile-coverage]

## Call it

- `size` defaults to `"large"`. Small has 28.5M parameters, medium 62.5M, large 215.7M. [claim: lim-tabular-small-params]
- Time grows linearly with `num_estimators`; 8 beat 1 on error, with little gained past 8. [claim: tab-estimators, cost-linear-estimators]
- The large model did not reliably beat small on the macro panel; try both on your own rows before paying for large. [claim: tab-size=mixed]
- `fit(x=, y=)` then `predict(x)` caches the context; repeated predicts agree exactly. [claim: api-cache]
- Classification: always pass `generator=torch.Generator(device=...).manual_seed(k)` and read columns by label: without a seed the column order flips between runs, and with one it is fixed but not sorted. [claim: api-class-order, api-seeded-order-unsorted]
- `sdm.evaluation.to_class_indices(probs, labels)` aligns probability columns with labels by name. [claim: api-to-class-indices]

## Quantiles

- Regression returns 999 quantiles; q050 to q950 covered close to 90 percent and q250 to q750 close to 50 percent of outcomes here. Use them as intervals and as probabilities of beating a threshold. [claim: tab-quantile-coverage]

## Against baselines

- Pooled Kumo Tabular did not reliably beat a linear ridge on the macro panel, even with a nonlinearity present; always fit the linear baseline and report both. [claim: tab-panel-vs-linear=mixed]
- Pooling lines into one context did not reliably beat one context per line; try both. [claim: tab-pooling=mixed]
- On the vendor incident task, Kumo Tabular on as-of features scored within 0.02 AUROC of a gradient-boosting baseline on the same rows. [claim: tab-vendor-vs-gbm]

## Class balance

- Do not oversample by duplicating positive rows: on the vendor task, duplicates to a 30 percent positive share lowered AUROC by about 0.1 and pushed predicted probabilities down, not up. [claim: tab-duplicates-hurt, tab-oversample-calibration=refuted]
- To raise the positive share, drop negative rows at random instead (no duplicates); that shifted probabilities up. Read the outputs as scores until recalibrated on held-out context rows. [claim: tab-undersample-shift]
- The natural base rate in the context gave the best ranking here; rebalance only when you have a reason. [claim: tab-duplicates-hurt]
