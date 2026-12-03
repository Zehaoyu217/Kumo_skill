# Explaining a prediction

## Sensitivity first

- Shock one driver at a time with all else fixed and read the change in the median: on the panel the direction was right for every line and every shock. [claim: tab-sensitivity-sign]
- Sizes were not reliable: estimated slopes were off by 11 to 306 percent of the true coefficient for a linear driver (mean 54) and by 3 to 97 percent for a kinked one (mean 36), while the sign was right on every seed, so a passing sign check can hide a 97 percent underestimate. Quote the direction, not the slope. [claim: tab-sensitivity-sign]
- A sign alone does not show an effect: a driver with no effect passed the overall sign rule for one of the two signs in every run (50 percent of tests), and 33 to 35 percent of tests when 90 percent of lines had to agree. [claim: tab-sign-naive-null, tab-sign-naive-null-group]
- So `tools/tabular.py: sign_check()` adds a placebo band: the same shock in 19 contexts where the driver's link to the target is cut, and a pass only when the real response is beyond all of them (p = 0.05). The true driver passed in 30 of 30 runs. [claim: tab-sign-placebo-power]
- Cutting the link by shuffling the column is too weak for a driver that moves slowly over time: zero-effect macro drivers (a 10-year rate, a credit spread) still passed 25 percent of tests, because a shuffled persistent series looks like noise to the model. [claim: tab-sign-placebo-null=mixed]
- Pass `time="col"` (and `group=` for a panel): the placebo then shifts the driver's series in time by a random lag, keeping its persistence. Zero-effect drivers then passed 5 percent of tests, the nominal rate, and the true driver 30 of 30 on fresh seeds. [claim: tab-sign-shift-null, tab-sign-shift-power]
- `sign_check()` records the (context, driver) as checked only when it passes; `scenario()` refuses to run before it. `placebo=0` skips the band and says so in the result. [claim: guards-tested]
- For one series with given drivers, `tools/series.py: backtest(...).drivers()` does the same for Chronos-2 and for both Kumo Tabular layouts: each driver's given path is moved by 1 SD and the response is compared with the same shock after the driver's history was shifted in time. [claim: series-tested, tab-sign-shift-null]

## Gradient attributions

- `sdm.explain.GradientExplainer().explain(model, x_query, x_context=, y_context=)` returns a tuple; the first item has size `(999, rows, features)` for regression. It needs one estimator and is slow (seconds per query row on CPU). [claim: xai-gradient-rank]
- In the panel tests, attributions ranked the true driver `gdp_g` above three pure-noise columns: 3 of 3 seeds with the small model and 20 of 20 at the wrapper defaults. [claim: xai-gradient-rank]
- The explainer differentiates the preprocessed inputs: standardised, clipped, shuffled and sign-flipped per column by the recipe's FlipSign. Its own sign was wrong for the columns FlipSign flipped, so drivers with a positive slope in every line got a positive mean in only 52 percent of cases (gdp_g in 9 of 20 fits). [claim: xai-signs-raw-flip]
- `tools/tabular.py: gradients(fit, rows)` maps the gradients back through the fitted recipe into target units per unit of each raw column, for a one-estimator regression fit: by column name, times the recipe's own derivative for each row, measured through sdm's `CaptureInputs` (the FlipSign sign, the Standardize scale and the log compression past about 4 SD). Drivers with a positive slope then got a positive mean in 97 percent of cases (gdp_g in 20 of 20), and gdp_g's mean was within about 10 percent of a 0.05 SD difference of the median. [claim: xai-true-signs, xai-gradient-size]
- It is the local derivative of the median: against a central difference at 1e-3 SD it had the same sign on every column with a non-negligible effect and was within 0.6 percent on average, in 20 of 20 fits. [claim: xai-gradient-exact]
- With a driver 8 SD past its context mean, where the response is nearly flat, it stayed within 10 percent of the local derivative in 15 of 20 fits; the misses were slopes close to zero. [claim: xai-gradient-far=mixed]
- Over a 0.05 SD step the median moved the other way from its local slope on some moderate column (a lagged driver, a spread) in 6 of 20 fits: the response is not smooth even at that scale, so a gradient describes the point, not a change you would make. Use gradients for a ranking and a local slope, and `sign_check` for a direction. [claim: xai-signs-corrected=mixed]

## Which context rows carried a prediction

- Kumo Tabular predicts each query row from the context rows it is given, so a prediction can be traced to rows. `tools/tabular.py: context_influence(fit, rows, groups)` leaves each group of context rows out, refits on the rest (no training: 0.8 s per group with 1,008 context rows on CPU) and returns how far each prediction moves. [claim: ctx-influence-finds-plants]
- `context_attention(fit, rows)` reads each query row's attention over the context rows in the last in-context layer, at the attention kernel, averaged over heads and estimators (0.03 s per row): where the model looked. [claim: ctx-attention-beats-random]
- Three near-copies of a query row, labelled 4 SD away from it, pulled its median 103 percent of the way to their label on 10 seeds: a few look-alike rows can carry a prediction on their own. [claim: ctx-plant-moves]
- Leaving those three out moved the median more than leaving out any one of the panel's 12 lines (84 rows each), for every query row. [claim: ctx-influence-finds-plants]
- Leaving out one of the three moved it 1.8 percent as much as leaving out all three: the other two still carried it. Leave out groups (an entity, a period, a set of near-duplicates), not single rows, where rows repeat. [claim: ctx-loo-misses-duplicates]
- On natural rows, the 10 context rows a query row attended to most moved its median 2.6 times as much when left out as 10 random rows did, on every seed. [claim: ctx-attention-beats-random]
- Within those 10, attention ranked them poorly: its Spearman correlation with the change from leaving each out averaged 0.16 (above 0.3 in 2 of 10 seeds). Use attention to find candidate rows and `context_influence` to rank them. [claim: ctx-attention-rank-agrees=mixed]
- The three look-alikes took 91 percent of the three most-attended places (143 times their share of the context), not shown to be above 90 percent. [claim: ctx-attention-finds-plants=untested]
- On the pooled panel, the query row's own line was the most influential of the 12 lines for 67 percent of query rows (33 to 100 percent by seed) and drew 1.4 times its share of attention: the pooled model leans on the other lines too. [claim: ctx-own-line-top=mixed]

## What none of these prove

- Kumo Tabular has no fitted coefficients, no sign constraints and no long-run equilibrium term; a sensitivity is a property of this context, not a structural effect. [claim: tab-sensitivity-sign]
- Kumo Forecast returns points only, so it has no interval to report; say so. [claim: route-forecast-point]



## Upstream documentation, untested

Not verified here: stated by Nvidia, a paper or the brief, or measured without a clear verdict. Use only where it changes what you do. [claim: ops-macos-install]

- A numeric column with few distinct values (20 or fewer in the context) gets no gradient: for a claim count (0 to 5, true effect +0.3 per claim) the explainer's slope was -2.3 while finite differences of the median were +0.8 to +1.6 and one more claim moved it +0.30. Read a whole step instead. [doc: round-6 probe on examples/regression.py's data, one fit]
- PQL explanations through a NIM cover one entity, run in fast mode, and return cohort importances and subgraph values; Phase 2 did not run. [doc: brief, source read]
- `context_influence` is exact only while the rows left in keep every feature varying, every class present and every categorical column on the same side of 50 categories; otherwise sdm's recipe changes shape (a constant column is dropped, so the column shuffle moves every column) and the change includes that. `attrs["recipe_changed"]` names those groups. [doc: sdm 0.3.0 source read, round-7 cold review]
