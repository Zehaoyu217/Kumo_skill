> This page is for Kumo Engine.

> For clean Markdown of any page, append .md to the page URL.
> For a complete documentation index, see https://docs.nvidia.com/sdgm/llms.txt.

# How do I use a feature store with Kumo?

> Include existing features as graph inputs

Export the features to a supported data source using [local Python](/sdgm/kumo-engine/user-code-guide/connect-your-data-linux), [Snowflake](/sdgm/kumo-engine/user-code-guide/connect-your-data-snowflake), or [Databricks](/sdgm/kumo-engine/user-code-guide/connect-your-data-databricks), create a table with the entity keys and feature columns, and connect it to your graph. A feature store is optional; Kumo Engine also learns features from source tables and their relationships.

For temporal tasks, preserve the feature values available at each historical prediction time. Joining today's feature values into historical examples can leak future information.

See [Tables](/sdgm/kumo-engine/user-code-guide/set-up-a-graph/tables) and [Graphs](/sdgm/kumo-engine/user-code-guide/set-up-a-graph/graphs) for setup.