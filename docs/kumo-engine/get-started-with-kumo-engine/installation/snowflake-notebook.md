> This page is for Kumo Engine.

> For clean Markdown of any page, append .md to the page URL.
> For a complete documentation index, see https://docs.nvidia.com/sdgm/llms.txt.

# Snowflake Notebook Setup

> Install Kumo in a Snowflake container notebook and connect to your source tables using its runtime identity

Run Kumo in your Snowflake notebook's Python process, using Snowflake tables as the source for a local graph.
The notebook runtime supplies the Snowflake identity, so you do not need a Kumo account or API key.
This guide prepares the environment and connector for the [Snowflake TPC-H notebook example](/sdgm/kumo-engine/user-code-guide/code-examples/snowflake-notebook).

## Prepare the Notebook

Use Snowflake GPU Container Runtime 2.9 with Python 3.12.
Choose an x86 compute pool and review [GPU sizing and working storage](/sdgm/kumo-engine/get-started-with-kumo-engine/gpu-sizing).

Your notebook role needs access to:

* Package access through Snowflake Artifact Repository or a PyPI external access integration.
* The query warehouse, database, schema, and source tables you will read.
* Output tables or a model registry if you plan to publish results there.

The compute pool runs the notebook, graph ingestion, and model computation.
The query warehouse supplies Snowflake SQL compute for source access.
They are separate resources.

See Snowflake's [compute pool configuration](https://docs.snowflake.com/en/developer-guide/snowpark-container-services/working-with-compute-pool).

## Install the Package

Install Kumo Engine with the Snowflake extra in a notebook cell before importing it:

```python
!pip install "kumo-engine[snowflake]"
```

Follow Snowflake's [container runtime package guidance](https://docs.snowflake.com/en/developer-guide/snowflake-ml/container-runtime-package-management).
Restart the kernel if prompted after installation.
After a restart, rerun the import, scratch configuration, and connector cells below.

Verify the installed packages and GPU access before configuring storage:

```python
import kumo.engine as kumo
import torch
import torch_geometric

if not torch.cuda.is_available():
    raise RuntimeError("No GPU is available to this notebook.")

values = torch.tensor([1.0, 2.0], device="cuda")
groups = torch.tensor([0, 0], device="cuda")
total = torch.zeros(1, device="cuda").scatter_add_(0, groups, values)
assert total.item() == 3.0

print("Kumo:", kumo.__version__)
print("PyTorch:", torch.__version__, "CUDA:", torch.version.cuda)
print("PyG:", torch_geometric.__version__)
print("GPU:", torch.cuda.get_device_name(0))
```

Save this output when reporting an installation problem.

This check verifies package imports and a built-in PyTorch CUDA operation.
It does not verify source access or a full training job.

If the check fails, confirm that your package build is compatible with the runtime's PyTorch and CUDA versions.

## Configure Working Storage

Choose a writable directory on local storage with room for staged source data, the graph index, training artifacts, and predictions.
The example uses `/tmp/kumoai-local`; confirm that this path is on the intended working disk in your compute pool, or replace it with the appropriate local path.
A directory name alone does not identify its storage backing.

```python
from pathlib import Path
import shutil
import tempfile

SCRATCH_DIR = "/tmp/kumoai-local"
scratch = Path(SCRATCH_DIR)
scratch.mkdir(parents=True, exist_ok=True)
with tempfile.TemporaryFile(dir=scratch) as probe:
    probe.write(b"kumo scratch check")
    probe.flush()
kumo.configure(scratch_dir=SCRATCH_DIR)

print("Kumo version:", kumo.__version__)
print("Free working space (GiB):", round(shutil.disk_usage(scratch).free / 2**30, 1))
```

This checks write access and available space, not whether an entire workload will fit.

Keep source data in Snowflake and export results you need beyond the runtime's storage lifetime.
See [Publish and Retrieve Models](/sdgm/kumo-engine/user-code-guide/train-a-model/publish-and-retrieve-models) and [Making Predictions](/sdgm/kumo-engine/user-code-guide/making-predictions).

## Connect Your Data

Prepare the views described in the [Snowflake TPC-H notebook example](/sdgm/kumo-engine/user-code-guide/code-examples/snowflake-notebook).
Replace the example warehouse, database, and schema below with the target warehouse, database, and schema for those views:

```python
WAREHOUSE = "COMPUTE_WH"
DATABASE = "ANALYTICS"
SCHEMA = "TPCH"

connector = kumo.SnowflakeConnector.from_spcs_env(
    warehouse=WAREHOUSE,
    database=DATABASE,
    schema_name=SCHEMA,
)
```

`from_spcs_env()` creates both the connector and its identity from the runtime's account, host, and mounted OAuth token.
Do not copy the token into the notebook.

The environment must provide the Snowflake runtime credentials.
An active Snowpark session by itself is not sufficient.

If the helper reports missing runtime credentials, check that the notebook is running in the intended container environment.
See Snowflake's [service-user credential documentation](https://docs.snowflake.com/en/developer-guide/snowpark-container-services/spcs-execute-sql#using-snowflake-provided-service-user-credentials).

Inspect the catalog and one table's schema to verify source access:

```python
print(connector.table_names())
print([
    (column.name, column.dtype, column.stype)
    for column in connector["ORDERS"].columns
])
```

For the example, the schema must contain `CUSTOMER`, `PART`, `ORDERS`, and `LINEITEM` with the columns specified in the notebook, including the synthetic `LINEITEM_ID` column in the `LINEITEM` view.
Use the source table names and casing reported by your connector.

A successful schema read establishes access to that table's metadata.
The later graph snapshot reads and stages the table's data.

Continue to the [Snowflake TPC-H notebook example](/sdgm/kumo-engine/user-code-guide/code-examples/snowflake-notebook).