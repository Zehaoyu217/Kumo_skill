> This page is for Kumo Engine.

> For clean Markdown of any page, append .md to the page URL.
> For a complete documentation index, see https://docs.nvidia.com/sdgm/llms.txt.

# Refresh a Model

> Choose a refresh cadence or use observed performance to trigger retraining

Refresh your model on a fixed cadence, in response to observed performance, or both. Keep retraining separate from recurring prediction: refreshing a graph snapshot supplies new data without fitting new model weights.

## Choose a Refresh Cadence

Base the interval on how quickly the data changes, when labels become available, and training cost. For example, score customers daily and evaluate a new candidate monthly.

For temporal tasks, allow the outcome window to complete before evaluating a prediction batch. A prediction of purchases over the next 30 days needs those outcomes before its accuracy can be measured.

Schedule a separate training workflow. Keep prediction jobs on the accepted model while the candidate trains and is evaluated.

## Retrain Based on Observed Performance

Measure each accepted batch with Kumo's monitoring calls instead of joining predictions to outcomes yourself. For batches scored inside a `kumo.mlops` block, [Monitor Predictions](/sdgm/kumo-engine/user-code-guide/operate-models/monitor) shows how to:

* Compare each run's scores with the model's holdout scores and the previous run, and its input columns with the training data, using `score_drift`.
* Measure realized accuracy with `evaluate` once the outcome window has closed, with the same metrics as the fit's holdout.

Without MLOps, retain each batch's model version and predictions with the identifiers needed to join them to outcomes, including [anchor metadata](/sdgm/kumo-engine/user-code-guide/advanced-prediction-configurations#select-timestamp-metadata) for temporal tasks; forecast outputs also identify their forecast window with `TIMESTAMP`. Scoring time is not a substitute for either. See [prediction result columns](/sdgm/kumo-engine/user-code-guide/advanced-prediction-configurations#understand-prediction-results).

Track a task-appropriate metric and business outcome, including important population segments; for segments, join the exported evaluation table to your entity attributes on `ENTITY`. Define the threshold or sustained decline that prompts review, and assign an owner. To follow realized accuracy over time, [export each evaluation](/sdgm/kumo-engine/user-code-guide/operate-models/monitor#export-evaluations) to a table and chart it in a [warehouse monitor](/sdgm/kumo-engine/user-code-guide/operate-models/warehouse-monitors).

Score drift and input changes can flag issues before labels arrive, but do not measure accuracy. Investigate source freshness, schema, scoring filters, and label definitions before retraining. Fix data pipeline problems at the source.

Use these observations to trigger retraining or adjust the regular refresh cadence.

## Evaluate and Replace the Model

1. Prepare updated data and regenerate training rows and labels with appropriate evaluation splits. Existing training tables retain their original labels.
2. [Train a candidate](/sdgm/kumo-engine/user-code-guide/train-a-model/training) and [retain its bundle](/sdgm/kumo-engine/user-code-guide/train-a-model/publish-and-retrieve-models) under a new path or registry version.
3. Compare it with the current model using the same evaluation population and outcome definition. Keep evaluation outcomes out of candidate training. Check your quality criteria and test prediction in the scheduled runtime with the candidate's required packages and embedding models.
4. If accepted, update the prediction job to load the new version, or [move the serving alias](/sdgm/kumo-engine/user-code-guide/operate-models/registry#promote-a-version) to it, and apply the same [batch acceptance checks](/sdgm/kumo-engine/user-code-guide/deploy-a-model/schedule-prediction-jobs#validate-outputs-and-handle-retries) to its first production output.

Keep the previous model, its required embedding assets, and compatible configuration for rollback. If the candidate fails acceptance checks, continue using the current version. Record which model produced each accepted batch so later performance measurements can distinguish the versions.

## Choose a Production Environment

* [Production on Snowflake](/sdgm/kumo-engine/user-code-guide/deploy-a-model/production-on-snowflake)
* [Production on Databricks](/sdgm/kumo-engine/user-code-guide/deploy-a-model/production-on-databricks)
* [Production on Ray and Anyscale](/sdgm/kumo-engine/user-code-guide/deploy-a-model/production-on-ray-and-anyscale)
* [Self-Hosted Production on Linux](/sdgm/kumo-engine/user-code-guide/deploy-a-model/self-hosted-production-on-linux)