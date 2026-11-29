> This page is for Kumo Engine.

> For clean Markdown of any page, append .md to the page URL.
> For a complete documentation index, see https://docs.nvidia.com/sdgm/llms.txt.

# Kumo Engine Benchmarks

> Measured context-generation, training, and batch-prediction performance, with datasets, hardware, and comparison scope.

The chart compares neighborhood retrieval on the October 21, 2026 synthetic commerce graph: **50 billion nodes and 175.5 billion edges**. Kumo Engine and both DuckDB representations ran on the same AWS i4i.32xlarge, with 128 vCPUs, 1 TiB RAM, and 30 TB local NVMe.

![Warm neighborhood retrieval at two, three, and four hops, comparing Kumo Engine with prepared DuckDB and DuckDB on Parquet. All bars use the same zero-based seconds axis.](/sdgm/_fern-files/nvidia-sdgm.docs.buildwithfern.com/424c786d73eb567d4b67cadbf038ceae326870b3f534fc0e795477b3c1924f3e/_dot_dot_/images/diagrams/context-retrieval-duckdb.svg)

Values are normalized seconds per million seed evaluations, derived from warm sampling throughput. They exclude graph preparation, seed mapping, worker initialization, and model training. Lower is faster. The sections below describe this experiment and separate training, prediction, and framework comparisons.

## Context Neighborhood Generation

Context generation retrieves connected records and their raw features for each starting entity, or seed.
These neighborhoods supply model inputs for graph models, transformers, and in-context learning workloads.
The Kumo Engine and DuckDB results below are from the October 21, 2026 trial.

This experiment used a synthetic commerce graph with **50 billion nodes, 175.5 billion edges, seven tables, and nine foreign keys**. The source contained **2.8 TB of uncompressed data**, stored as **500 GiB of Parquet files**. DiskGraph's **2.6 TiB index exceeded the Kumo host's 1 TiB RAM**.

| Methods                | Hardware                                                                                |
| ---------------------- | --------------------------------------------------------------------------------------- |
| Kumo Engine and DuckDB | One AWS i4i.32xlarge: 128 vCPUs, 1 TiB RAM, and eight striped NVMe disks totaling 30 TB |
| Polars GPU             | One AWS g6e.48xlarge: 192 vCPUs and 1,536 GiB RAM                                       |

The methods used different data representations:

* **Kumo Engine:** Reads the DiskGraph index from local NVMe storage.
* **Prepared DuckDB:** Reads native on-disk tables and key-and-time-sorted lookup tables prepared from Parquet.
* **DuckDB on Parquet:** Reads source Parquet files directly.
* **Polars GPU:** Queries sorted Parquet files with GPU execution.

### Neighborhood Retrieval Time

These are **normalized seconds per million seed evaluations**, calculated as one million divided by measured seeds per second.
They exclude graph preparation, seed mapping, worker initialization and model training.
Kumo Engine and both DuckDB representations used warm passes that repeated the same seeds immediately after a cold pass.
The index exceeded RAM, so warm does not mean the complete index was memory resident.

| Depth  | Nodes per Seed | Kumo Engine, Warm | Prepared DuckDB, Warm | DuckDB on Parquet, Warm | Polars GPU, Prior Report |
| ------ | -------------- | ----------------- | --------------------- | ----------------------- | ------------------------ |
| 2 hops | 76             | **5.3 seconds**   | 46.9 seconds          | 103.4 seconds           | 1.8 minutes              |
| 3 hops | 576            | **19.9 seconds**  | 63.6 seconds          | 148.4 seconds           | 5.1 minutes              |
| 4 hops | 1,049          | **38.9 seconds**  | 94.9 seconds          | 208.5 seconds           | 6.2 minutes              |

At these two-to-four-hop depths, Kumo Engine achieved **2.4 to 8.9 times the warm sampling throughput of prepared DuckDB**.
The Polars GPU column is a prior report on different hardware, without matching raw GPU records for verification.

Neighborhood checks matched node identities for **300 seeds each at two and three hops**; the checks do not establish equality for every timed seed or for four hops.

<details>
  <summary>
    Context benchmark methodology
  </summary>

  The October 21 trial used Engine revision `392c25ed` and DuckDB 2.0.0.
  Kumo used 16 processes with eight threads each, batches of 512, 256 and 128, and 1,000,000, 300,000 and 200,000 seed evaluations at two, three and four hops.
  The harness repeated a 200,000-seed map where necessary.
  DuckDB used eight processes with 16 threads each and 800,000, 400,000 and 160,000 seed evaluations.
  Both used temporal-most-recent sampling with the corresponding prefix of fanout `24,8,6,8,6,8` and fetched raw node rows.

  The earlier comparison used DuckDB 1.5.6 and DiskGraph revision `cf37f8b8`.
  Rounded normalized timings of 5, 19 and 39 seconds for Kumo versus 4.0, 5.3 and 6.5 minutes for prepared DuckDB produced the reported 10 to 48 times range.
</details>

Download Kumo scripts, a synthetic data generator, run instructions and measured reference records.

Download context benchmark

Both downloads on this page generate synthetic data with the benchmark schema.
The original dataset is not included, so new runs will have different timings.

### One-Time Graph Preparation

These retrieval timings exclude the initial preparation step:

| Preparation                                     | Time         |
| ----------------------------------------------- | ------------ |
| DiskGraph index build, October 21               | 49.1 minutes |
| DuckDB native load and sort, October 21         | 38.6 minutes |
| DuckDB on Parquet                               | None         |
| Polars sorted Parquet preparation, prior report | 44.3 minutes |

DiskGraph took longer to prepare than the tested DuckDB and Polars representations, then retrieved neighborhoods faster. Repeated sampling can amortize that preparation cost.

## Graph Database Comparison

This experiment compares Kumo Engine with DuckDB and two other graph databases, called Graph Database A (on disk) and Graph Database B (in memory), on temporal neighborhood sampling at 1 billion, 10 billion, and 50 billion nodes. It uses a regenerated synthetic commerce graph in which the timestamp issues of the October 21 dataset are fixed, so these results supersede the earlier timings for the engines they cover.

### Setup

Each seed is a customer at a point in time. For every seed, the engine samples the customer's related rows, their related rows, and so on, using only rows that existed at the anchor time, and returns every column of every sampled node. All engines used the same temporal most-recent rule with fanout `24,8,6,8,6,8` for hops one to six.

| Graph Size | Nodes        | Foreign Key Edges |
| ---------- | ------------ | ----------------- |
| 1B         | 1.01 billion | 1.77 billion      |
| 10B        | 9.99 billion | 17.53 billion     |
| 50B        | 50.0 billion | 87.8 billion      |

The graph has seven tables: two entity tables (customers and merchants) and five timestamped event tables (purchases, merchant views, searches, favorites, and reviews). Seeds are distinct customers anchored at December 18, 2024, 23:59:59. Each hop depth used 1,000,000, 300,000, 200,000, 60,000, and 60,000 seeds at two, three, four, five, and six hops.

| Engine                           | Representation                                                                                    |
| -------------------------------- | ------------------------------------------------------------------------------------------------- |
| Kumo Engine                      | DiskGraph index built by `Graph.snapshot()`, with a column store                                  |
| DuckDB 2.0.0 and 1.5.6, prepared | Native database with the seven tables and nine adjacency tables sorted by key and time            |
| DuckDB 2.0.0 and 1.5.6, Parquet  | Source Parquet files, with no preparation                                                         |
| Graph Database A                 | On-disk property graph with one node per row, foreign key relationships, and key-and-time indexes |
| Graph Database B                 | In-memory property graph with one node per row and key-and-time indexes                           |

Two AWS machines ran one engine at a time: an i4i.32xlarge (128 vCPUs, 992 GiB RAM, 28 TB local NVMe) and an i7ie.48xlarge (192 vCPUs, 1,488 GiB RAM, 109 TB local NVMe). Each cell ran a cold pass first, after dropping the page cache and starting fresh processes, then a warm pass over the same seeds.

The metric is **seeds per second**: complete neighborhoods, sampled and with every column delivered, per second. Higher is faster. It excludes graph preparation, tensor encoding, and model training.

### Throughput Results

The charts and tables below show the i4i.32xlarge results. Every reported cell matched a hop by hop check of 300 seeds against the source Parquet data.

#### Warm Neighborhood Retrieval Time

The charts show **normalized seconds per million seed evaluations**, calculated as one million divided by measured warm seeds per second, for two to four hops. They exclude graph preparation and process setup. Lower is faster.

![Warm neighborhood retrieval at two, three, and four hops on a 1 billion node graph, comparing Kumo Engine with prepared DuckDB, DuckDB on Parquet, and two other graph databases. All bars use the same zero-based seconds axis.](/sdgm/_fern-files/nvidia-sdgm.docs.buildwithfern.com/e6bf352ed7a580f703fc8c7d8efb34ace8cabd0cb8066f70c1fdbb3c4c0cc820/_dot_dot_/images/diagrams/context-retrieval-graph-databases-1b.svg)

![Warm neighborhood retrieval at two, three, and four hops on a 10 billion node graph, comparing Kumo Engine with prepared DuckDB, DuckDB on Parquet, and Graph Database A. All bars use the same zero-based seconds axis.](/sdgm/_fern-files/nvidia-sdgm.docs.buildwithfern.com/86d32f2956d0d5e14c0601076e19e3fbeac0e179a5ac81e89187e727ee801631/_dot_dot_/images/diagrams/context-retrieval-graph-databases-10b.svg)

Graph Database B appears only at 1B because it does not fit in memory at larger sizes. Neither graph database ran at 50B (see Scale Limits). The tables below add five and six hops and the cold cache results.

#### Throughput Tables

Each cell is **warm / cold** seeds per second.

##### 1B Nodes

| Engine                 | 2 Hops            | 3 Hops          | 4 Hops          | 5 Hops        | 6 Hops        |
| ---------------------- | ----------------- | --------------- | --------------- | ------------- | ------------- |
| Kumo Engine            | 239,190 / 63,376  | 86,735 / 38,709 | 36,680 / 22,193 | 5,291 / 4,000 | 3,104 / 2,640 |
| DuckDB 2.0.0, prepared | 168,631 / 113,810 | 55,711 / 47,078 | 21,037 / 18,931 | 4,929 / 4,466 | 3,544 / 3,230 |
| DuckDB 2.0.0, Parquet  | 52,918 / 51,497   | 26,158 / 25,303 | 9,048 / 8,747   | 2,040 / 2,028 | 1,471 / 1,446 |
| Graph Database A       | 58,109 / 15,704   | 50,651 / 9,671  | 32,440 / 8,517  | 5,820 / 2,709 | 3,058 / 1,991 |
| Graph Database B       | 23,543 / 23,349   | 20,544 / 19,550 | 15,584 / 15,232 | 3,237 / 3,278 | 1,790 / 1,644 |

##### 10B Nodes

| Engine                 | 2 Hops           | 3 Hops          | 4 Hops          | 5 Hops        | 6 Hops        |
| ---------------------- | ---------------- | --------------- | --------------- | ------------- | ------------- |
| Kumo Engine            | 238,300 / 21,007 | 80,380 / 15,676 | 35,337 / 10,109 | 5,166 / 3,210 | 3,139 / 2,295 |
| DuckDB 2.0.0, prepared | 75,106 / 17,881  | 39,094 / 12,111 | 16,761 / 8,842  | 4,262 / 3,697 | 3,154 / 2,742 |
| DuckDB 2.0.0, Parquet  | 24,272 / 22,974  | 12,148 / 12,151 | 6,184 / 6,022   | 1,723 / 1,727 | 1,227 / 1,211 |
| Graph Database A       | 42,660 / 4,277   | 28,113 / 3,884  | 28,966 / 4,529  | 5,158 / 1,924 | 2,717 / 1,388 |

##### 50B Nodes

| Engine                 | 2 Hops           | 3 Hops         | 4 Hops         | 5 Hops        | 6 Hops        |
| ---------------------- | ---------------- | -------------- | -------------- | ------------- | ------------- |
| Kumo Engine            | 227,955 / 13,314 | 75,436 / 8,552 | 34,104 / 5,038 | 4,918 / 1,750 | 2,906 / 1,485 |
| DuckDB 2.0.0, prepared | 6,575 / 2,831    | 14,965 / 2,829 | 8,940 / 2,505  | 2,940 / 1,846 | 1,957 / 1,430 |
| DuckDB 2.0.0, Parquet  | 7,368 / 7,018    | 3,963 / 3,847  | 2,803 / 2,695  | 127 / 138     | 130 / 127     |

The prepared DuckDB database at 50B (1.24 TB) is larger than the i4i.32xlarge RAM, which is why its two hop warm result is below its three hop result.

<details>
  <summary>
    i7ie.48xlarge results
  </summary>

  Each cell is **warm / cold** seeds per second.

  ##### 1B Nodes

  | Engine                 | 2 Hops            | 3 Hops           | 4 Hops          | 5 Hops        | 6 Hops        |
  | ---------------------- | ----------------- | ---------------- | --------------- | ------------- | ------------- |
  | Kumo Engine            | 413,625 / 132,484 | 138,792 / 68,914 | 58,606 / 37,624 | 8,208 / 6,547 | 4,869 / 4,199 |
  | DuckDB 2.0.0, prepared | 257,991 / 152,354 | 70,923 / 48,444  | 34,169 / 28,786 | 7,119 / 6,970 | 5,117 / 5,234 |
  | DuckDB 2.0.0, Parquet  | 99,695 / 102,399  | 30,776 / 28,930  | 15,071 / 15,390 | 3,482 / 3,603 | 2,534 / 2,622 |
  | Graph Database A       | 71,017 / 15,563   | 79,613 / 11,171  | 51,293 / 8,565  | 8,640 / 3,257 | 4,666 / 2,488 |
  | Graph Database B       | 26,420 / 25,424   | 25,297 / 23,808  | 19,188 / 18,830 | 3,937 / 3,697 | 1,810 / 1,789 |

  ##### 10B Nodes

  | Engine                 | 2 Hops           | 3 Hops           | 4 Hops          | 5 Hops        | 6 Hops        |
  | ---------------------- | ---------------- | ---------------- | --------------- | ------------- | ------------- |
  | Kumo Engine            | 401,246 / 44,468 | 131,638 / 31,797 | 55,917 / 19,406 | 7,958 / 5,279 | 4,744 / 3,718 |
  | DuckDB 2.0.0, prepared | 127,707 / 23,284 | 53,746 / 15,954  | 27,566 / 12,928 | 6,890 / 5,008 | 5,095 / 4,101 |
  | DuckDB 2.0.0, Parquet  | 45,837 / 43,281  | 17,584 / 18,003  | 11,148 / 11,514 | 2,879 / 3,121 | 2,092 / 2,238 |
  | Graph Database A       | 36,288 / 5,167   | 64,105 / 4,650   | 40,129 / 4,358  | 6,938 / 2,128 | 4,613 / 1,736 |

  ##### 50B Nodes

  | Engine                 | 2 Hops           | 3 Hops           | 4 Hops          | 5 Hops        | 6 Hops        |
  | ---------------------- | ---------------- | ---------------- | --------------- | ------------- | ------------- |
  | Kumo Engine            | 382,489 / 29,326 | 121,573 / 17,679 | 54,492 / 10,465 | 7,625 / 3,447 | 4,653 / 2,755 |
  | DuckDB 2.0.0, prepared | 38,491 / 3,941   | 22,776 / 4,080   | 14,991 / 3,616  | 4,720 / 2,371 | 3,430 / 1,993 |
  | DuckDB 2.0.0, Parquet  | 13,270 / 13,504  | 6,598 / 6,792    | 5,397 / 5,458   | 172 / 192     | 172 / 173     |
</details>

### What the Results Show

* **Two to four hops, warm:** Kumo Engine was fastest at every size, and its throughput stayed nearly flat as the graph grew. On the i7ie.48xlarge at two hops, it sampled 414,000, 401,000, and 382,000 seeds per second at 1B, 10B, and 50B. Prepared DuckDB 2.0.0 slowed as the graph grew, so the Kumo Engine lead widened from about 1.6 times at 1B to about 3 times at 10B and about 10 times at 50B.
* **Five and six hops:** The engines converge, because each seed expands to hundreds of thousands of rows and producing the output dominates. Prepared DuckDB 2.0.0 was a few percent ahead at 1B and 10B. Kumo Engine was about 1.4 times ahead at 50B.
* **Cold cache:** Every engine slows by 10 times or more once the data outgrows RAM. Kumo Engine stayed fastest at large sizes: about 1.5 to 2 times prepared DuckDB 2.0.0 at 10B for two to four hops, and about 3 to 7 times at 50B. At 1B, where the data nearly fits in RAM, DuckDB was level or slightly faster.
* **DuckDB versions:** DuckDB 2.0.0 was 2 to 8 times faster than 1.5.6. Querying Parquet directly was 2 to 4 times slower than the prepared database up to four hops, and dropped to 127 to 192 seeds per second at five and six hops at 50B.
* **Graph Database A:** Close to Kumo Engine only at six hops on 1B. At 10B it was up to about 11 times slower warm and about 4 to 9 times slower cold.
* **Graph Database B:** Because it keeps everything in RAM, it has no cold penalty, but it was about 16 times slower than Kumo Engine at two hops.

### Preparation and Storage

Preparation is the one-time cost from source Parquet to a graph ready to query, measured on the i4i.32xlarge.

| Graph Size | Engine                 | Preparation Time | Disk Use                   |
| ---------- | ---------------------- | ---------------- | -------------------------- |
| 1B         | Kumo Engine            | 3.4 minutes      | 49.8 GiB                   |
| 1B         | DuckDB 2.0.0, prepared | 0.5 minutes      | 25.0 GiB                   |
| 1B         | DuckDB 2.0.0, Parquet  | None             | 11.3 GiB (source Parquet)  |
| 1B         | Graph Database A       | 21.3 minutes     | 233.4 GiB                  |
| 1B         | Graph Database B       | 75.2 minutes     | 183.7 GiB (snapshot)       |
| 10B        | Kumo Engine            | 13.1 minutes     | 513.6 GiB                  |
| 10B        | DuckDB 2.0.0, prepared | 4.5 minutes      | 247.0 GiB                  |
| 10B        | DuckDB 2.0.0, Parquet  | None             | 110.7 GiB (source Parquet) |
| 10B        | Graph Database A       | 309.3 minutes    | 2,293.2 GiB                |
| 50B        | Kumo Engine            | 60.7 minutes     | 2,635.1 GiB                |
| 50B        | DuckDB 2.0.0, prepared | 38.0 minutes     | 1,236.2 GiB                |
| 50B        | DuckDB 2.0.0, Parquet  | None             | 553.8 GiB (source Parquet) |

Prepared DuckDB builds faster and stores about half as much as Kumo Engine. Graph Database A used about 4.5 times the disk of Kumo Engine at 10B, and loading took 3.6 to 5.2 hours across the two machines, compared with about 11 to 13 minutes for Kumo Engine.

### Scale Limits

* **Graph Database A at 50B:** The tested edition could not store the 50B graph. Its store format is capped at about 34 billion nodes and 34 billion relationships, and the 50B graph has 50.0 billion nodes and 87.8 billion relationships.
* **Graph Database B at 10B and 50B:** It stores everything in RAM and used about 372 GiB at 1B. Extrapolating, 10B needs about 3.6 TiB and 50B about 18 TiB, against 0.97 and 1.45 TiB of RAM on these machines. It ran only at 1B.

<details>
  <summary>
    Graph database methodology and caveats
  </summary>

  Kumo Engine used 8 threads per process with batches of 512, 256, 128, 64, and 64 at two to six hops. DuckDB used 16 threads per process. Both ran at the harness defaults, with processes equal to vCPUs divided by threads. The two graph databases used the best concurrency from a search per machine and graph size, so they received tuning that Kumo Engine and DuckDB did not.

  Graph Database A loaded through its bulk import tool, then built one composite index per foreign key on key and time, with the page cache sized from the vendor's memory recommendation. Graph Database B loaded from Parquet in its bulk load mode, built descending key-and-time indexes, then wrote one snapshot. Both setups were reviewed for fairness before any timed run.

  * Seeds per second measures sampling plus delivery of every column of every sampled node. It is not training throughput. For Kumo Engine, the columns come from the index column store rather than the source rows.
  * Cold means the page cache was dropped and processes were fresh. For Graph Database A, the server restarted with an empty page cache, which includes runtime warm-up. Graph Database B is in memory, so its later cold passes query the resident store.
  * Neighborhood correctness accepts any tie break at the same timestamp.
  * Differences between runs on the same machine are about 10 percent.
  * The graph databases ran faster with more seeds per cell, so the concurrency search cells, which used 10 percent of the seeds, differ from the timed cells by up to about 2 times in either direction.
  * DuckDB 2.0.0 hit two transient internal errors at 50B. Both passed on a rerun on the same data. The default storage timeout of Graph Database B breaks index builds at 1B, so it was raised.

  Versions: Kumo Engine from the main branch at revision `86dc74de` (November 2, 2026), and DuckDB 1.5.6 and 2.0.0. Both graph databases were current releases at the time of the run, driven from Python clients.
</details>

## Commerce Training and Prediction Workflow

This October 10, 2026 experiment measured Kumo Engine training and batch prediction on the **50-billion-node synthetic commerce graph**, using one AWS **g6e.48xlarge** with 192 vCPUs, 1.5 TiB RAM, eight available L40S GPUs and local NVMe scratch.

### Training Pipeline

Kumo Engine trained a six-hop model in approximately **5.2 hours**, including graph ingestion and training-table generation:

| Stage                          | Elapsed Time                |
| ------------------------------ | --------------------------- |
| Graph ingestion into DiskGraph | 61 minutes                  |
| Training-table generation      | 1.7 hours                   |
| Training                       | 2.4 hours                   |
| **Reported total**             | **Approximately 5.2 hours** |

Training completed **one epoch of 7,000 steps at batch size 64**, consuming 448,000 training seeds.
The fitting duration includes validation, test evaluation and fit setup/shutdown.
The 61-minute ingestion measurement belongs to this training experiment; the 49.1-minute index build above belongs to the separate context-generation experiment.
The recorded validation and test MAP\@10 were 0.513 and 0.511, respectively.

### Reuse Across Tasks

The reported run covers one recommendation task.
Other tasks can reuse the same snapshot of unchanged data, with their own training tables and model configurations.

### Batch Prediction

The commerce graph included **1,392,680,000 unique customers** among its 50 billion nodes. Batch prediction ran on a subset of **5 million customers** using one **g6e.48xlarge**.

| Finding                                               | Result                                                                       |
| ----------------------------------------------------- | ---------------------------------------------------------------------------- |
| Prediction execution                                  | **78.4 minutes** for **5 million customers**                                 |
| Including snapshot/model setup and subset preparation | **86.7 minutes**                                                             |
| Worker configuration                                  | Four scorer processes, one GPU each, with four dataloader workers per scorer |

<details>
  <summary>
    Training and prediction methodology
  </summary>

  The trial used runtime build `20261009+9a0321c` and Torch 2.9.1.
  The six-hop fanout was `24,8,6,8,6,8`, with seed 1, eight loader workers, 700 validation steps, 700 test steps and explanations disabled.
  Prediction used anchor `2024-12-25 23:59:59`.
  The source was 338.1 GiB of Parquet; the context trial used the same generated rows re-encoded as 497.9 GiB of Snappy Parquet.
</details>

Download the graph definition, synthetic generator and training/prediction runner.

Download training and prediction benchmark

## Graph ML Framework Comparison

These experiments used a citation graph with **111 million nodes**, **1.616 billion citation edges** (3.23 billion including reverse edges), and **128-dimensional node features**. The prediction task had **172 classes** and **1.55 million labeled nodes** across the official training, validation, and test splits.

### PyG on Matched Hardware

Kumo Engine and an in-memory PyG implementation used the same model modules and matched training settings. Both ran for **15 epochs** on one **g5.16xlarge with one A10G GPU, 256 GiB RAM, and local NVMe**.

Kumo Engine completed training and validation in **41 minutes 14 seconds**, compared with **64 minutes 13 seconds** for PyG, a **36% reduction**. Its observed training-container memory was also lower:

| Measurement                        | Kumo Engine               | PyG, Matched Model           |
| ---------------------------------- | ------------------------- | ---------------------------- |
| Graph construction                 | **3 minutes 26 seconds**  | 4 minutes 1 second           |
| Training and validation, 15 epochs | **41 minutes 14 seconds** | 64 minutes 13 seconds        |
| Full workflow                      | **55 minutes 18 seconds** | 69 minutes 20 seconds        |
| Observed training-container memory | **17 to 37 GiB**          | Approximately 166 to 167 GiB |
| Test accuracy                      | 63.26%                    | 63.93%                       |

Kumo Engine's full workflow included ingestion, training, evaluation, and model publication. Its test accuracy was **0.67 percentage points lower** in this run, alongside the lower training time and observed memory use.

### GraphStorm on Larger Hardware

[GraphStorm](https://aws.amazon.com/blogs/machine-learning/faster-distributed-graph-neural-network-training-with-graphstorm-v0-4/) is an AWS open-source framework for graph neural network training and deployment. The configurations below stored graph data in RAM and used the same 111-million-node citation graph.

Graph construction ran on a separate **r5.24xlarge with 768 GiB RAM**. Distributed training used **four g5.48xlarge instances**; the single-node training configuration used **one g5.16xlarge**.

| Configuration          | Graph Construction            | Peak Construction RAM | Training, 15 Epochs           |
| ---------------------- | ----------------------------- | --------------------- | ----------------------------- |
| Distributed GraphStorm | 3 hours 42 minutes 33 seconds | 679 GB                | 14 minutes                    |
| Single-node GraphStorm | 51 minutes 16 seconds         | 415 GB                | Failed before the first epoch |

Distributed GraphStorm completed training faster than Kumo Engine, using more training hardware. Its graph-construction stage took longer than Kumo Engine's full 55-minute workflow. The single-node GraphStorm run failed while loading the graph and features into RAM.

### Additional Storage Examples

Separate workload examples illustrate the storage configurations used for different datasets:

| Metric                | Kumo Engine              | GraphStorm                                      |
| --------------------- | ------------------------ | ----------------------------------------------- |
| Dataset size          | **10 billion rows**      | 230 million rows                                |
| Storage model         | NVMe and RAM             | In-memory graph                                 |
| Machine configuration | **128 GB RAM, 4 TB SSD** | 768 GiB or more RAM (r5.24xlarge or equivalent) |

These examples use different datasets and do not establish a relative capacity limit. They are separate from the commerce and citation-graph experiments above.

## Comparison with a DuckDB Feature-Engineering Pipeline

This experiment compares two complete modeling workflows: Kumo Engine learning from connected records, and a model trained on features engineered with DuckDB. Both pipelines ran from raw Parquet to a trained model on the same **50-billion-node synthetic commerce dataset**, using one AWS **g6e.48xlarge** per pipeline.

The DuckDB pipeline constructed model inputs with hand-written aggregates and multi-table joins. Features included column means, standard deviations, modes, and multi-hop signals such as co-purchase, co-view, and similar-customer features. Kumo Engine retrieved connected records and raw features for its graph model.

The DuckDB approach required task-specific labels, temporal windows, candidate sets, and feature logic.

| Measurement                  | Kumo Engine   | DuckDB Pipeline |
| ---------------------------- | ------------- | --------------- |
| Raw Parquet to trained model | **5.2 hours** | 9.9 hours       |

The DuckDB trial used version 1.5.5 and completed on October 11, 2026.
Its 9.9-hour total sums source loading through model fitting, excluding later batch scoring.
The workflows use different model families and training budgets, so this is a complete-workflow comparison rather than a matched-model training test.
The downloadable commerce folder runs the Kumo workflow; external DuckDB comparison software is not included.

### Instance Compute Cost

Because both pipelines used the same instance type, their elapsed times imply approximately **1.9 times the instance compute cost for the DuckDB pipeline**, at the same hourly rate. This comparison covers instance compute only.

## Plan Your Evaluation

Use a representative task and dataset, then:

1. Measure source ingestion and index preparation separately from repeated sampling, training, and prediction.
2. Record hardware, software versions, sampling settings, model configuration, and the full training budget.
3. Compare runtime and memory alongside held-out prediction quality, using the same evaluation population and metrics.

See the [Model Plan Guide](/sdgm/kumo-engine/user-code-guide/train-a-model/model-plan-guide) and the [Kumo Engine Overview](/sdgm/kumo-engine/get-started-with-kumo-engine/overview).