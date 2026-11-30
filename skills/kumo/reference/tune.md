# Tuning the configuration

Kumo's models are pretrained and read the context in one forward pass, so tuning means choosing the rows, the features and a few call settings. `examples/tuning.py` runs the protocol below on a panel. [claim: skill-examples-run]

## Protocol

1. Cut three blocks by time: a validation context, a validation block as long as the test block, and the test block. Make every choice on the validation block and read the test block once. [claim: tune-validation-beats-default=mixed]
   On 10 panels, picking on the test rows would have reported an RMSE 4.5 percent lower on average (median 1.1, up to 34.7 percent) than the validation pick achieved; one panel carried most of it, so the size of that optimism is not settled. [claim: tune-query-optimism=untested]
2. Tune the data first: how much history goes into the context, which features, the target transform, pooling. These moved the error most here. [claim: tab-context-more, tab-growth-not-level, tab-pooling, tab-golden-feature=refuted]
3. Then the model settings, with the data fixed. Picking the lowest validation RMSE among size and estimator settings did not beat the defaults on 10 fresh panels: better in 4, worse in 4, the default picked in 2, and one pick scored 0.0463 on test against 0.0302 for the default. [claim: tune-validation-beats-default=mixed]
4. Keep the defaults (large, 1 estimator, all history) unless a setting wins clearly on several validation blocks or seeds; `examples/tuning.py` moves only on a paired gain of more than 2 standard errors. [claim: tune-validation-beats-default=mixed]
5. In the same 10 panels, validation chose all the history every time: the one choice it made the same way on every seed. [claim: tune-validation-beats-default=mixed]
6. Compare against the baselines after tuning, on the test block, as for any score. [claim: guards-tested]

## Kumo Tabular settings

| Setting | Where | Default | What it did here |
| --- | --- | --- | --- |
| Context rows | the rows you pass as `x_context`, `y_context` | all you have | the largest effect: last 10, 25, 50 and all 84 quarters gave RMSE 0.0368, 0.0351, 0.0307 and 0.0281; after a planted break the last 25 won 6 of 10 seeds, not on average [claim: tab-context-more, tab-context-break=mixed]
| Pooling | one context for every entity, entity as a categorical column | pooled | pooled 0.0281 against 0.0290 for one context per line [claim: tab-pooling]
| Target | the column you predict | growth or ratio | growth beat level on every seed [claim: tab-growth-not-level]
| Features | your columns | add the strong ones | a near-oracle feature closed about 93 percent of the gap to the oracle [claim: tab-golden-feature=refuted]
| `num_estimators` | `fit`, `forward` | 1 in `tools/` | 1, 2, 4, 8, 16 gave 0.0279, 0.0280, 0.0281, 0.0281, 0.0281 while time grew linearly [claim: tab-estimators=mixed, cost-linear-estimators]
| `size` | `KumoTabular(size=)` | `"large"` | picked with `num_estimators` on validation, it beat the default on test in 4 of 10 panels and lost in 4; on its own, large beat small in 22 of 30 seeds and medium in 20, by about 1 percent in a typical seed [claim: tune-validation-beats-default=mixed, tab-size, tab-size-medium]
| `generator` | `fit`, `forward` | always pass a seeded one | fixes the class column order, which is not sorted [claim: api-class-order, api-seeded-order-unsorted]
| Class balance | the context rows | natural, no duplicate rows | duplicated positives cut AUROC from 0.763 to 0.661; 20 percent random duplicates cut it by 0.007 [claim: tab-duplicates-hurt, tab-duplicates-any]
| `device` | `KumoTabular(device=)` | `"mps"` on Apple silicon | same score as CPU, several times faster [claim: ops-mps]

The model card's pretraining scope is up to 60,000 rows and 100 columns; past it you are outside what the model saw. [claim: cap-cards-current]

## Kumo Forecast settings

| Setting | Where | Default | What it did here |
| --- | --- | --- | --- |
| `alpha` | `forward` | 1.0 (retrieval off) | 0.7 and 0.4 split by seed: mean MASE 1.67 and 1.74 against 1.68 [claim: fc-darr=mixed]
| `cross_channel` | `KumoForecast(cross_channel=)` | `True` | past covariates changed the forecast only with it on [claim: fc-cross-channel]
| History length | the rows you pass | at least 512 | fewer raise `ValueError` [claim: route-forecast-512]
| `device` | `KumoForecast(device=)` | `"cpu"` | fails on MPS [claim: fc-mps]

The `retrieval_inactive` guard raises when `alpha < 1` is asked for on a history too short for retrieval to switch on. [claim: guards-tested]

## Cost

- Time is linear in `num_estimators`, and large costs about 4 times small on CPU; `ops.md` has the measured seconds and memory. [claim: cost-linear-estimators, cost-one-core]

## Kumo Relational settings

- `num_neighbors`: 64 and 256 scored the same on the vendor task because no vendor had more than 39 related rows of a kind; 16 scored 0.736 against 0.730. Raise the fan-out only when entities have more related rows than it takes. [claim: rel-neighbors=mixed]
- `num_estimators`: 4 raised AUROC by 0.015 over 1 (4 of 5 seeds) for about 7 times the time; Kumo Tabular on as-of features still scored 0.773 at either count. [claim: rel-estimators=mixed, rel-inprocess=refuted]



## Upstream documentation, untested

Not verified here: stated by Nvidia, a paper or the brief, or measured without a clear verdict. Use only where it changes what you do. [claim: ops-macos-install]

- `context_only_columns`, `estimator_batch_size` and `recipe` (Kumo Tabular `fit`), `k` (64) and `temperature` (0.05) (Kumo Forecast `forward`) and `cross_learning` (Chronos-2) exist in the signatures in `capabilities.json`; none was varied here. [doc: capabilities.json signatures]
- A second hop of Kumo Relational's fan-out was not run: on the vendor schema (a star) it would only return to the vendor row. [doc: K1-32 scope note]
- Fine-tuning with `kumo-engine` is a different route with its own settings; see the `kumo-data-science` skill. [doc: brief]
