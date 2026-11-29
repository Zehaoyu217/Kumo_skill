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
- More estimators did not reliably lower error on the panel: 8 against 1 split across seeds, and 1 had the lower mean RMSE. The wrappers default to `num_estimators=1`; raise it only if a backtest on your rows says so. [claim: tab-estimators=mixed]
- `fit(x=, y=)` then `predict(x)` caches the context; repeated predicts agree exactly. [claim: api-cache]
- Classification: always pass `generator=torch.Generator(device=...).manual_seed(k)` and read columns by label: without a seed the column order flips between runs, and with one it is fixed but not sorted. [claim: api-class-order, api-seeded-order-unsorted]
- `sdm.evaluation.to_class_indices(probs, labels)` aligns probability columns with labels by name. [claim: api-to-class-indices]

## Quantiles

- Regression returns 999 quantiles; q050 to q950 covered close to 90 percent and q250 to q750 close to 50 percent of outcomes here. Use them as intervals and as probabilities of beating a threshold. [claim: tab-quantile-coverage]

## Against baselines

- Pooled Kumo Tabular beat a linear ridge on a macro panel with a kink, in 19 of 20 seeds (mean RMSE 0.0281 against 0.0351 on seeds 0 to 9, 0.0315 against 0.0434 on fresh seeds 10 to 19). [claim: tab-panel-vs-linear]
- A ridge given the true nonlinearity (the kink term) was never beaten on average: it tied Kumo Tabular on seeds 0 to 9, and on fresh seeds 10 to 19 Kumo was better in 6 but missed badly in 3 (RMSE about 0.04 against 0.03), so the ridge had the lower mean. Fit the linear baseline and one with every nonlinear term you know of, and report all of them. [claim: tab-kink-ridge-ties=refuted]
- Pooling all lines into one context beat one context per line (mean RMSE 0.0281 against 0.0290 over 10 seeds). [claim: tab-pooling]
- On the vendor incident task, Kumo Tabular on as-of features scored within 0.02 AUROC of a gradient-boosting baseline on the same rows (mean 0.764 against 0.754 over 10 seeds). [claim: tab-vendor-vs-gbm]

## Class balance

- Do not oversample by duplicating positive rows: on the vendor task (base rate 0.081), duplicates to a 30 percent positive share cut AUROC from 0.763 to 0.661 and pushed the mean predicted probability from 0.084 down to 0.004, the opposite of the intended shift (10 seeds). [claim: tab-duplicates-hurt, tab-oversample-calibration=refuted]
- To raise the positive share, drop negative rows at random instead (no duplicates): the mean prediction rose to 0.256 and AUROC stayed at 0.764. Read those outputs as scores until recalibrated on held-out context rows; an isotonic fit on the last training anchor brought the Brier score from 0.105 to 0.065, level with the natural context. [claim: tab-undersample-shift]
- With the natural base rate the mean prediction (0.084) sat near the observed rate; rebalance only when you have a reason. [claim: tab-duplicates-hurt]

## Upstream documentation, untested


## Upstream documentation, untested

Not verified here: stated by Nvidia, a paper or the brief, or measured without a clear verdict. Use only where it changes what you do. [claim: ops-macos-install]

- Large against small on the panel: large had the lower RMSE in 9 of 10 seeds, about 2 percent lower on average, but one seed carried most of the gain and the 2-standard-error test was inconclusive; try small first. [doc: K1-08, inconclusive]
- Cost: time looked linear in `num_estimators` (8 cost 7.3 to 8.0 times 1) and large cost about 4 times small, in a one-core bench on an oversubscribed machine; untested here (`ops.md`). [doc: K0-03 r2 under load]
