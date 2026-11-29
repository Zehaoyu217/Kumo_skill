---
id: tune-validation-beats-default
status: mixed
level: run
tested_by:
- K1-20
origin: added 2026-11-29 for the manual's tuning section, before K1-20 ran
scope: 'K1-20: mixed'
---
On the macro panel, the Kumo Tabular setting (size, num_estimators, context length) picked on a validation block cut from the end of the context beats the default (large, 1 estimator, all context) on the test block
