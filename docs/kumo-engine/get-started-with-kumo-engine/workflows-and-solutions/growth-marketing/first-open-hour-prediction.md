> This page is for Kumo Engine.

> For clean Markdown of any page, append .md to the page URL.
> For a complete documentation index, see https://docs.nvidia.com/sdgm/llms.txt.

# First Open Hour Prediction

Predict the hour of a client's first recorded notification open over the next day, assuming the client opens at least one notification in that period.
Kumo Engine learns from clients and their connected open history to classify that first open into an hour of the day.
Notification teams can use the predicted hour to plan campaigns, evaluating it alongside sending rules and campaign experiments.

## Data and relationships

The example assumes a prepared Kumo Engine `graph`, a matching `snapshot`, and these tables:

![The clients table has primary key client\_id and optional profile columns. The opens table has primary key open\_id, time column open\_timestamp, categorical open\_hour, and foreign key client\_id linked directly to clients.client\_id.](/sdgm/_fern-files/nvidia-sdgm.docs.buildwithfern.com/aa388a2f11b8d18a44ed3c40c07e4978ea34879af9513d2ae8b2b6b5636544e4/_dot_dot_/images/diagrams/workflow-first-open-hour-prediction-schema.svg)

| Table     | Required columns                                                                  | Purpose                                                                                                                                        |
| --------- | --------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------- |
| `clients` | `client_id` as the primary key                                                    | The clients to score, with optional profile columns describing each client.                                                                    |
| `opens`   | `open_id` as the primary key, plus `client_id`, `open_timestamp`, and `open_hour` | One row per recorded notification open; `open_hour` is the UTC hour of `open_timestamp`, stored as a categorical string from `"00"` to `"23"`. |

The target predicts an hour category.
Prepare the hour column from each open timestamp in UTC before creating the graph, and keep the timestamp and hour in the same timezone.
Include only the notification types you want this prediction to describe.

The `clients` table has no time column of its own, so the one-day window starts at the scoring time.
It excludes opens at that exact time and includes opens through 24 hours later.
For example, a prediction made at noon looks through noon the next day, rather than stopping at midnight.

## Predict the first open hour over the next day

`FIRST(opens.open_hour, 0, 1, days)` selects the hour recorded on the earliest open by timestamp in the next day.
If a client first opens at 20:00 and opens twice more at 02:00 the following morning, the target is `"20"`.
It is the first observed hour in the window, rather than the most frequent hour or the lowest hour number.

```python
from kumo.engine import PredictiveQuery

query_text = (
    "PREDICT FIRST(opens.open_hour, 0, 1, days) "
    "FOR EACH clients.client_id "
    "ASSUMING COUNT(opens.*, 0, 1, days) > 0"
)
query = PredictiveQuery(graph, query_text)
query.validate()
print(query.get_task_type())  # multiclass_classification
```

The `ASSUMING` clause makes this a conditional prediction: historical client windows with no opens do not supply training labels.
It does not predict whether a client will open a notification, and it does not remove clients with no future opens from the scoring population.
Each scored client receives an estimate of the first open hour under the stated assumption.

## Reading the predictions

The prediction assigns probabilities to hour categories for each client.
A higher probability for `"20"` means a stronger expectation that the client's first open in the next 24 hours will occur during the UTC hour starting at 20:00, conditional on an open occurring.
It is not a probability of opening a message sent at 20:00.

Use the hour estimate to form engagement segments or candidate scheduling rules that you evaluate in a campaign experiment.
The query predicts an hour for each client, with no candidate send time or campaign in its prediction entity.
It therefore does not compare send times, establish an optimal sending hour, or estimate how changing the send time would change engagement.
Keep this distinction when using observed opening patterns to plan notifications.