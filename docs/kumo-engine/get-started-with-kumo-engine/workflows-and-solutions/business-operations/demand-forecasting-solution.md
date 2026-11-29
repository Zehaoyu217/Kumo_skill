> This page is for Kumo Engine.

> For clean Markdown of any page, append .md to the page URL.
> For a complete documentation index, see https://docs.nvidia.com/sdgm/llms.txt.

# Demand Forecasting Solution

Forecast demand for each item to plan inventory, replenishment, and procurement.
This example predicts a numeric total for each item over the next 30 days, making it a regression forecast rather than a ranking or a yes or no classification.
Kumo Engine learns the forecast from historical sales and the graph’s item and category structure.

## Data and relationships

The example assumes a prepared Kumo Engine `graph`, a matching `snapshot`, and these tables:

![Demand forecasting schema with sales.order\_id as the primary key, sales.timestamp as the time column, quantity, and foreign keys linking sales.item\_id to items.item\_id and sales.group\_id to groups.group\_id, the primary keys of items and groups.](/sdgm/_fern-files/nvidia-sdgm.docs.buildwithfern.com/ae9d1c95ff9f879f132325994ac78784d65d5481f0f8aadc9778284f97404383/_dot_dot_/images/diagrams/workflow-demand-forecasting-solution-schema.svg)

| Table    | Required columns                                           | Purpose                                                                           |
| -------- | ---------------------------------------------------------- | --------------------------------------------------------------------------------- |
| `sales`  | `order_id`, `item_id`, `group_id`, `timestamp`, `quantity` | Records each sale, its item and category, its time, and the number of units sold. |
| `items`  | `item_id` as the primary key                               | Defines the items to forecast.                                                    |
| `groups` | `group_id` as the primary key                              | Defines the item categories for aggregated forecasts.                             |

Each predictive query below specifies a forecast by aggregating the sales table over a future window measured from the prediction time.

## Forecast item demand

This query forecasts the total units sold for each item during the 30 days after the prediction time.
The 0 and 30 offsets define that window, `SUM(sales.quantity, ...)` totals the units, and `FOR EACH items.item_id` produces one forecast per item.

```python
from kumo.engine import PredictiveQuery

query_text = (
    "PREDICT SUM(sales.quantity, 0, 30, days) "
    "FOR EACH items.item_id"
)
query = PredictiveQuery(graph, query_text)
query.validate()
print(query.get_task_type())  # regression
```

To forecast the number of separate orders for each item instead of the unit total, count sales rows over the same window.
`COUNT(sales.*, ...)` counts qualifying sales, which is useful when order frequency matters more than units per order.

```python
query_text = (
    "PREDICT COUNT(sales.*, 0, 30, days) "
    "FOR EACH items.item_id"
)
query = PredictiveQuery(graph, query_text)
query.validate()
print(query.get_task_type())  # regression
```

## Forecast category demand

To plan at the category level, change the entity to `groups.group_id`.
This query totals the units sold across every item in a category during the next 30 days, smoothing the noise of individual items and supporting category buying decisions.

```python
query_text = (
    "PREDICT SUM(sales.quantity, 0, 30, days) "
    "FOR EACH groups.group_id"
)
query = PredictiveQuery(graph, query_text)
query.validate()
print(query.get_task_type())  # regression
```

To allow for procurement lead time, the window can start in the future rather than at the prediction time.
The offsets 35 and 42 select the week from 35 to 42 days ahead, roughly the sixth week out, for each category.

```python
query_text = (
    "PREDICT SUM(sales.quantity, 35, 42, days) "
    "FOR EACH groups.group_id"
)
query = PredictiveQuery(graph, query_text)
query.validate()
print(query.get_task_type())  # regression
```

## Reading the forecast

Each query is a regression task.
A trained model returns one numeric value for every entity in the prediction population: the forecast total of units or orders for that item or category over the requested window.
A forecast of zero means the model expects no demand in the window.
Every forecast is an estimate from past behavior, not a guarantee of future sales.

Use the forecasts to plan operations:

* Use item forecasts to set reorder points and safety stock.
* Use order count forecasts to size fulfillment and staffing.
* Use category forecasts for aggregate procurement and budgeting.

The future window horizon lets a planner order ahead of the demand it covers.
Refresh the forecast as new sales arrive so each decision uses the latest history.