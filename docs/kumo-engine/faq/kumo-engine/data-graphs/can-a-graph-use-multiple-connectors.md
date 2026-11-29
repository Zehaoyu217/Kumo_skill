> This page is for Kumo Engine.

> For clean Markdown of any page, append .md to the page URL.
> For a complete documentation index, see https://docs.nvidia.com/sdgm/llms.txt.

# Can one graph use different connectors?

> Build one graph from tables in different data sources

Yes. A graph can combine tables from different connectors and clouds. For example, customer records in Amazon S3 and order records in Google Cloud Storage can belong to the same graph.

Configure credentials and permissions for each connector, create each `Table` from its connector, and add the tables and relationships to a `Graph`. Related key columns must have compatible types. The process creating the snapshot needs access to every source.

See Connect Your Data using [local Python](/sdgm/kumo-engine/user-code-guide/connect-your-data-linux), [Snowflake](/sdgm/kumo-engine/user-code-guide/connect-your-data-snowflake), or [Databricks](/sdgm/kumo-engine/user-code-guide/connect-your-data-databricks) and [Create a Graph](/sdgm/kumo-engine/user-code-guide/set-up-a-graph/graphs#create-a-graph).