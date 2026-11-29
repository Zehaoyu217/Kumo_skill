> This page is for Kumo Engine.

> For clean Markdown of any page, append .md to the page URL.
> For a complete documentation index, see https://docs.nvidia.com/sdgm/llms.txt.

# Kumo Engine Overview

> An open accelerator for neighborhood sampling and context generation over relational and graph data.

NVIDIA Kumo Engine is an open accelerator for context generation over structured data.
It accelerates neighborhood sampling and context generation for graph neural networks (GNNs), sequence transformers, and in-context learning models over relational and graph data.

Built in Rust, it is designed to move data from NVMe to GPU as quickly as possible for training and inference workloads.
As a result, it is about 40× faster than comparable SQL/NoSQL databases for ML workloads (for example, DuckDB and Neo4j), and can scale to datasets 10× larger than solutions that hold the data in RAM (for example, GraphStorm and Memgraph).

Kumo Engine includes a [built-in temporal hetero-GNN architecture](/sdgm/kumo-engine/user-code-guide/train-a-model/temporal-hetero-gnn) that performs well on classification, regression, and link prediction tasks.

See [Release Notes](/sdgm/kumo-engine/resources/release-notes) for released versions, changes, and compatibility information.

<path d="M6 3v18l16-9z" />

## Getting Started

Run Kumo Engine on a [local Linux, macOS, or Windows (WSL2) machine](/sdgm/kumo-engine/get-started-with-kumo-engine/available-deployment-options#local-machine-deployment), or in a GPU-enabled cloud notebook such as [Snowflake](/sdgm/kumo-engine/get-started-with-kumo-engine/installation/snowflake-notebook) and [Databricks](/sdgm/kumo-engine/get-started-with-kumo-engine/installation/databricks-notebook).
Install [Kumo Engine from PyPI](https://pypi.org/project/kumo-engine/):

```sh
pip install kumo-engine
```

The recommended production deployment is on [Linux](/sdgm/kumo-engine/get-started-with-kumo-engine/installation/linux-machine-deployment) with attached NVMe drives at least 4x larger than your dataset, and at least one attached NVIDIA GPU.

The following example trains a GNN that predicts 30-day purchase probability for each customer.
The predictive query specifies what to predict, for which entities, and over what time window:

```python
from kumo.engine import (
    FileConnector, Graph, PredictiveQuery, Table, Trainer, configure,
)
from kumoapi.graph import Edge

# Connect to Parquet tables. Keep working data on local SSD.
configure(scratch_dir="./kumo-scratch")
source = FileConnector(root_dir="./data")

# Define row identifiers and the time of each order.
customers = Table.from_source_table(
    source["customers"], primary_key="id",
)
orders = Table.from_source_table(
    source["orders"], primary_key="id", time_column="ordered_at",
)

# Connect each order to its customer, then build the graph.
graph = Graph(
    tables={"customers": customers, "orders": orders},
    edges=[Edge(
        src_table="orders", fkey="customer_id", dst_table="customers",
    )],
)
snapshot = graph.snapshot()

# Define the prediction: will this customer order in the next 30 days?
query = PredictiveQuery(
    graph,
    "PREDICT COUNT(orders.*, 0, 30, days) > 0 FOR EACH customers.id",
)

# Generate labeled examples and train a model.
training_table = query.generate_training_table(snapshot)
trainer = Trainer(query.suggest_model_plan(snapshot))
result = trainer.fit(training_table, snapshot=snapshot)
print(result.metrics)
```

For the full workflow, see [Train a Classification Model](/sdgm/kumo-engine/user-code-guide/code-examples/linux-deployment/train-a-classification-model).

## How It Works

### Universal Dataloader for Structured Data Models

Kumo Engine loads data directly from your cloud warehouse and can generate batches for a wide variety of models.

![Data sources connect through Kumo Engine to GPU workloads for tabular, relational, time-series, transaction, anomaly, and tabular-language models.](/sdgm/_fern-files/nvidia-sdgm.docs.buildwithfern.com/fd42c2917c995c1ac31f259c31419d274c504fd41270ac85eaf0c77bb69b12e1/_dot_dot_/images/diagrams/engine-universal-dataloader.svg)

### Compressed Graph Layout

Converting a relational dataset to a graph requires mapping all keys to integer IDs.
The key-to-integer mapping alone can be many times larger than RAM.

Kumo Engine uses minimal perfect hashing to compress that mapping to 2.4 bytes per key, enabling it to remain resident in RAM with room to spare.

![Relational tables are ingested into a compressed graph layout with an edge index and encoded rows. Offsets locate records containing edge IDs and attributes.](/sdgm/_fern-files/nvidia-sdgm.docs.buildwithfern.com/940397a51fb3d45ced560ae10f1588442cc1fd5e6e928dcd06597151898d0ccb/_dot_dot_/images/diagrams/engine-disk-layout.svg)

See [benchmark results](/sdgm/kumo-engine/resources/benchmarks) and [hardware recommendations](/sdgm/kumo-engine/get-started-with-kumo-engine/gpu-sizing).

### Model Training and Inference

Kumo Engine currently supports the built-in [temporal hetero-GNN architecture](/sdgm/kumo-engine/user-code-guide/train-a-model/temporal-hetero-gnn).
Support for custom PyTorch models and NVIDIA Structured Data Models (SDM) is coming soon.

![Within a computer with GPU and attached NVMe, the data loader reads graphs, sequences, or aggregations from DiskGraph and sends featurized tensors to the GPU for model training and inference.](/sdgm/_fern-files/nvidia-sdgm.docs.buildwithfern.com/2b1686bf5fd960ac7681c0756cb48df00d293a281f3ad564e9925ecfafcd3326/_dot_dot_/images/diagrams/engine-overview-architecture.svg)

## What You Can Build

#### [Fraud](/sdgm/kumo-engine/get-started-with-kumo-engine/workflows-and-solutions/fraud/credit-card-fraud-detection-solution)

Score transactions using card, merchant, and transaction history.

#### [Multiclass Classification](/sdgm/kumo-engine/get-started-with-kumo-engine/workflows-and-solutions/predictive-query-examples#predict-the-next-purchase-channel)

Predict a category, such as the channel a customer will use for their next purchase.

#### [Forecasting](/sdgm/kumo-engine/user-code-guide/code-examples/linux-deployment/forecasting)

Forecast customer order counts across future time windows.

#### [Regression](/sdgm/kumo-engine/get-started-with-kumo-engine/workflows-and-solutions/predictive-query-examples#forecast-an-active-customers-spending)

Estimate a numerical value, such as how much a customer will spend next month.

#### [Link Prediction](/sdgm/kumo-engine/user-code-guide/code-examples/linux-deployment/product-recommendations)

Rank the products each customer is likely to buy for personalized recommendations.

#### [Embeddings](/sdgm/kumo-engine/user-code-guide/advanced-prediction-configurations#generate-and-save-embeddings)

Generate customer and product vectors for downstream analysis.

See [Predictive Query Examples](/sdgm/kumo-engine/get-started-with-kumo-engine/workflows-and-solutions/predictive-query-examples).