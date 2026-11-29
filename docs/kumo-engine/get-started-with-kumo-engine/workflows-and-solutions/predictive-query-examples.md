> This page is for Kumo Engine.

> For clean Markdown of any page, append .md to the page URL.
> For a complete documentation index, see https://docs.nvidia.com/sdgm/llms.txt.

# Predictive Query

Use a predictive query to state what you want to predict and which entities to score.
A number, a yes-or-no outcome, a category, and a ranked set of items answer different questions even when they use the same tables.
These examples help you choose a prediction task, validate its query in Python, and interpret its predictions.

## Data and relationships

The examples assume a prepared Kumo Engine `graph` with the following retail data.
Replace the names with those in your graph.
You need only the tables and relationships used by the example you choose.

![Retail schema with customers, items, preferences, and purchases. Preferences and purchases each connect directly to customers by customer\_id and to items by item\_id. Age, rating, and likes may be missing; purchased\_at is the purchases time column.](/sdgm/_fern-files/nvidia-sdgm.docs.buildwithfern.com/182e9d50dd0590a3cd58a72dd4bd9bfe735f9163a03f8f26948d1691c9b08ed0/_dot_dot_/images/diagrams/workflow-predictive-query-examples-schema.svg)

| Table         | Required data and role                                                                                                                                                                                     |
| ------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `customers`   | `customer_id` primary key and numerical `age`. One row per customer. Age can be missing.                                                                                                                   |
| `items`       | `item_id` primary key. One row per product.                                                                                                                                                                |
| `preferences` | `pair_id` primary key; `customer_id`, `item_id`, numerical `rating`, and Boolean `likes`. One row per customer and item pair to score. A rating or like can be missing.                                    |
| `purchases`   | `purchase_id` primary key; `customer_id`, `item_id`, `purchased_at`, numerical `amount`, and categorical `channel`. One row per purchased item, with its amount and a channel such as `online` or `store`. |

The examples validate query definitions; they do not fit a model or generate model predictions.
Run this import before the example you choose:

```python
from kumo.engine import PredictiveQuery
```

| Question                                                 | Task shape                                               |
| -------------------------------------------------------- | -------------------------------------------------------- |
| What is an unknown customer attribute?                   | Regression on an entity.                                 |
| How would a customer rate or like a particular item?     | Regression or binary classification on an explicit pair. |
| How much will an active customer spend?                  | Regression over a future window.                         |
| Will an active customer stop purchasing?                 | Binary classification over a future window.              |
| Which channel will a customer's next purchase use?       | Multiclass classification over a future window.          |
| Which items will a customer buy in qualifying purchases? | Temporal link prediction.                                |

## Estimate a customer attribute

Predict a numerical value on the customer row, such as an unknown age.
Customers with known ages supply the training labels.

The default prediction population contains customers with missing ages.
The prediction is an estimated number for each customer you score.

```python
query_text = "PREDICT customers.age FOR EACH customers.customer_id"
query = PredictiveQuery(graph, query_text)
query.validate()
print(query.get_task_type())  # regression
```

## Score an explicit customer and item pair

Use the preferences table to score a specific customer and item pair already represented in your data.
A numeric rating expresses a degree of preference, such as a rating from 1 to 5.
The output is an estimated rating for each scored `pair_id`.

```python
query_text = (
    "PREDICT preferences.rating FOR EACH preferences.pair_id"
)
query = PredictiveQuery(graph, query_text)
query.validate()
print(query.get_task_type())  # regression
```

For a yes-or-no preference, compare the Boolean `likes` column with `true`.
The output expresses the probability that the scored pair is liked.
Use a Boolean literal here because the column contains `true`, `false`, or a missing value, rather than integer labels.

```python
query_text = (
    "PREDICT preferences.likes = true FOR EACH preferences.pair_id"
)
query = PredictiveQuery(graph, query_text)
query.validate()
print(query.get_task_type())  # binary_classification
```

Known ratings and likes supply labels for their respective tasks; missing labels do not become negative examples.

These queries score existing pair rows.
They do not enumerate every possible customer and item combination.
By default, prediction row generation selects pairs whose target rating or like is missing.

## Forecast an active customer's spending

Predict the sum of purchase amounts over the next 30 days.
The trailing `WHERE` keeps customers who purchased in the preceding 30 days, so the decision concerns recently active buyers.
A historical window with no future purchases has a target of zero.

```python
query_text = (
    "PREDICT SUM(purchases.amount, 0, 30, days) "
    "FOR EACH customers.customer_id "
    "WHERE COUNT(purchases.*, -30, 0, days) > 0"
)
query = PredictiveQuery(graph, query_text)
query.validate()
print(query.get_task_type())  # regression
```

The prediction is expected revenue per eligible customer in the amount column's currency.
Remove the trailing `WHERE` clause if you want to estimate spending for all customers.
This is revenue over a chosen horizon, not a claim about a customer's entire lifetime.

## Predict whether an active customer will stop purchasing

For the same recently active customers, predict whether the next 30 days will contain no purchases.
The comparison with zero turns a count into a yes-or-no target.

```python
query_text = (
    "PREDICT COUNT(purchases.*, 0, 30, days) = 0 "
    "FOR EACH customers.customer_id "
    "WHERE COUNT(purchases.*, -30, 0, days) > 0"
)
query = PredictiveQuery(graph, query_text)
query.validate()
print(query.get_task_type())  # binary_classification
```

A higher churn probability means a greater estimated chance of no purchases during the next 30 days.
It does not mean that the customer has already stopped buying permanently.
Adjust the recent-activity and future windows to match your purchase cycle.

## Predict the next purchase channel

Predict the channel of the first purchase in the next seven days.
`FIRST` selects one future purchase's channel, so this task distinguishes categories such as `online` and `store`.

```python
query_text = (
    "PREDICT FIRST(purchases.channel, 0, 7, days) "
    "FOR EACH customers.customer_id"
)
query = PredictiveQuery(graph, query_text)
query.validate()
print(query.get_task_type())  # multiclass_classification
```

Historical windows with no purchase have no first channel and supply no training label.

The prediction describes which channel the next purchase would use, conditional on a purchase occurring in that window.
It does not estimate whether the customer will purchase.
A customer with no future purchase can still be in the scoring population.

## Rank items from qualifying purchases

Rank items a customer is likely to buy in purchases with an amount greater than 100 over the next 30 days.
The filter inside `LIST_DISTINCT` selects qualifying purchase events, while `LIST_DISTINCT` counts each item once in the target even if it appears in several qualifying purchases.

```python
query_text = (
    "PREDICT LIST_DISTINCT(purchases.item_id "
    "WHERE purchases.amount > 100, 0, 30, days) "
    "RANK TOP 10 FOR EACH customers.customer_id"
)
query = PredictiveQuery(graph, query_text)
query.validate()
print(query.get_task_type())  # temporal_link_prediction
```

The prediction ranks candidate items for each customer by the modeled purchase relationship.
It is link prediction because the target is an item identifier connected to the customer.

The amount filter changes the historical targets; it does not guarantee that every candidate has a current catalog price greater than 100.
Apply catalog eligibility rules separately when choosing items to display.
Removing the in-aggregation `WHERE` makes the target include purchases of any amount.

## Choose a prediction time

For the forward-looking examples, the window starts at a shared scoring time because the customers table has no time column.
A window from zero to 30 days excludes purchases at the exact scoring time and includes purchases through 30 days later.
The seven-day window follows the same convention.

The recent-buyer filter uses purchases after 30 days before the scoring time, through the scoring time itself.

Choose that time explicitly when generating a prediction table for the selected temporal query:

```python
from datetime import datetime

# Replace with your chosen UTC time.
prediction_time = datetime(2024, 8, 1, 12)
prediction_table = query.generate_prediction_table(
    snapshot, prediction_time=prediction_time
)
```

`snapshot` is the prepared snapshot for your graph.
The prediction table selects the entities and scoring time for a fitted model to use; it contains no model scores by itself.
Keep the query, fitted model, snapshot, and intended scoring population aligned when continuing to prediction.