# Explaining a prediction

## Sensitivity first

- Shock one driver at a time with all else fixed and read the change in the median: on the panel the direction was right for every line and every shock. [claim: tab-sensitivity-sign]
- Sizes were not reliable: estimated slopes were off by 10 to 90 percent of the true coefficient, worst for a kinked effect. Quote the direction, not the slope. [claim: tab-sensitivity-sign]
- `tools/tabular.py: sign_check()` runs one shock and records the context as checked; `scenario()` refuses to run before it. [claim: guards-tested]

## Gradient attributions

- `sdm.explain.GradientExplainer().explain(model, x_query, x_context=, y_context=)` returns a tuple; the first item has size `(999, rows, features)` for regression. It needs one estimator and is slow (seconds per query row on CPU). [claim: xai-gradient-rank]
- In the panel test, attributions ranked the true driver `gdp_g` above three pure-noise columns. [claim: xai-gradient-rank]

## What none of these prove

- Kumo Tabular has no fitted coefficients, no sign constraints and no long-run equilibrium term; a sensitivity is a property of this context, not a structural effect. [claim: tab-sensitivity-sign]
- Kumo Forecast returns points only, so it has no interval to report; say so. [claim: route-forecast-point]

## Upstream documentation, untested


## Upstream documentation, untested

Not verified here: stated by Nvidia, a paper or the brief, or measured without a clear verdict. Use only where it changes what you do. [claim: ops-macos-install]

- PQL explanations through a NIM cover one entity, run in fast mode, and return cohort importances and subgraph values; Phase 2 did not run. [doc: brief, source read]
