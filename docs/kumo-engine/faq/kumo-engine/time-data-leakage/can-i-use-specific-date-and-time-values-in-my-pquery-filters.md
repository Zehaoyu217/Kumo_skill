> This page is for Kumo Engine.

> For clean Markdown of any page, append .md to the page URL.
> For a complete documentation index, see https://docs.nvidia.com/sdgm/llms.txt.

# Can I use dates and times in PQL filters?

> Use explicit dates and timestamps in predictive query filters

Yes. Use ISO 8601 dates (`YYYY-MM-DD`), with hours, minutes, and seconds when needed. Use UTC consistently with the timestamps in your graph.

For example, this query selects customers who joined before `2022-01-01 12:45:30`:

```text
PREDICT COUNT(transactions.*, 0, 10)
FOR EACH customers.customer_id
WHERE customers.date_joined < 2022-01-01 12:45:30
```

Replace the table and column names with those in your graph. See [Predictive Queries](/sdgm/kumo-engine/user-code-guide/train-a-model/predictive-queries) and [Timestamp Time Zones](/sdgm/faq/kumo-engine/time-data-leakage/how-does-kumo-handle-timezones-for-timestamp-values).