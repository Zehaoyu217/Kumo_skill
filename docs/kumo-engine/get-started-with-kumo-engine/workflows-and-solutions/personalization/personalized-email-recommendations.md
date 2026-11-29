> This page is for Kumo Engine.

> For clean Markdown of any page, append .md to the page URL.
> For a complete documentation index, see https://docs.nvidia.com/sdgm/llms.txt.

# Personalized Email Recommendations

Choose products to feature in an email for each eligible customer.
The predictive target is an item the customer may purchase in the next 14 days.
Kumo Engine ranks possible purchases; your current customer and catalog data determine which ranked items can appear in the email.

## Data and relationships

For the purchase-ranking step, [Recommend products from synthetic purchase histories](https://github.com/NVIDIA/kumo-engine/blob/main/examples/kumo-example-notebooks/kumo-engine/retail/notebooks/local_kumo_engine_synthetic_product_recommendations.ipynb) demonstrates training and scoring a base temporal model over customers, products, and purchases for the next 30 days.
Use the example below for its 14-day prediction horizon and email eligibility and campaign filters.

This example assumes a prepared Kumo Engine `graph`, a matching `snapshot`, and these tables:

![Schema showing users with primary key user\_id and email\_opt\_in, items with primary key item\_id and email\_featured, and transactions linked to both through user\_id and item\_id, with timestamp as its time column.](/sdgm/_fern-files/nvidia-sdgm.docs.buildwithfern.com/f9097a02399f9dce2fc319202b005b3ded0130a2b0952184df73609a0ec23da3/_dot_dot_/images/diagrams/workflow-personalized-email-recommendations-schema.svg)

| Table          | Required columns                               | Purpose                                                |
| -------------- | ---------------------------------------------- | ------------------------------------------------------ |
| `users`        | `user_id` as the primary key, `email_opt_in`   | Defines customers and their current email eligibility. |
| `items`        | `item_id` as the primary key, `email_featured` | Defines products approved for this campaign.           |
| `transactions` | `user_id`, `item_id`, `timestamp`              | Records purchases and their times.                     |

The `users` and `items` pandas DataFrames below must reflect the campaign decision time.
Their eligibility columns define campaign rules applied after ranking, not predictions made by Kumo Engine.

## Rank purchases for the campaign window

This Python query ranks items each customer may purchase within 14 days after `prediction_time`.
`LIST_DISTINCT` treats repeated purchases of one item as a single target item in that window.
The query does not restrict the prediction population to customers who opted in.

The example uses `trainer`, a fitted model for this query.

```python
from datetime import datetime
from kumo.engine import PredictiveQuery

query_text = (
    "PREDICT LIST_DISTINCT(transactions.item_id, 0, 14, days) "
    "RANK TOP 12 FOR EACH users.user_id"
)
query = PredictiveQuery(graph, query_text)
query.validate()
print(query.get_task_type())  # temporal_link_prediction

prediction_time = datetime(2024, 5, 1)  # UTC in the source extracts.
prediction_table = query.generate_prediction_table(
    snapshot, prediction_time=prediction_time
)
ranked = trainer.predict(
    prediction_table, snapshot=snapshot, num_classes_to_return=12
).frame
```

Replace the example time with a UTC campaign decision time after the latest observed purchase.
In `ranked`, `ENTITY` identifies a customer, `CLASS` identifies an item, and `SCORE` orders the returned candidates for that customer.
The score is not a guaranteed purchase probability.

## Select customers and products for the email

Apply the current email eligibility and campaign catalog rules to the ranked rows.
These pandas filters are outside the predictive query.
Use the same `user_id` and `item_id` types as the graph tables.

```python
eligible_users = users.loc[users["email_opt_in"].eq(True), ["user_id"]]
featured_items = items.loc[items["email_featured"].eq(True), ["item_id"]]

campaign_candidates = (
    ranked.merge(eligible_users, left_on="ENTITY", right_on="user_id", how="inner")
    .merge(featured_items, left_on="CLASS", right_on="item_id", how="inner")
    .sort_values(["ENTITY", "SCORE"], ascending=[True, False])
    [["ENTITY", "CLASS", "SCORE"]]
)
```

Each remaining row is an allowed item candidate for one currently eligible customer, ordered for a possible purchase in the next 14 days.
Use the rows to select product cards for the campaign.

Recheck permission and product availability against the authoritative systems before sending, since either can change after scoring.
The query can generate rows for customers who cannot receive email, and the filters can leave a customer with fewer than 12 items or none.
This example does not claim that the model predicts email opens or that sending the email causes a purchase.