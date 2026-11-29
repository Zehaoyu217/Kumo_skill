# Install, cost, closed networks, licences

## Install

- `pip install structured-data-models scikit-learn "kumo-relational-client[relational]"` installs on Linux and on macOS arm64 (Python 3.13 here); the pinned versions are in `.specs/kumo/harness/requirements-tested.txt`. [claim: ops-macos-install]
- Kumo Relational in process also needs `pyg-lib`, which the `sdm` package does not declare; `RelationalSampler` raises `ImportError` without it. Its error message names a PyG wheel index, but no pyg-lib wheel exists for torch 2.15 on macOS arm64; build it from source against the installed torch (needs cmake and a C++ compiler): `git clone --depth 1 --branch 0.9.0 --recurse-submodules https://github.com/pyg-team/pyg-lib.git`, then in it `pip wheel . --no-build-isolation --no-deps -w dist` and `pip install dist/pyg_lib-*.whl`. [claim: ops-pyg-lib]
- Weights download from Hugging Face on first use; the reference quickstart then reproduced Nvidia's published accuracy (0.974) and MAE (41.23). [claim: ops-macos-install]

## Devices

- Apple silicon: pass `device="mps"`; Kumo Tabular gave the same RMSE as CPU and ran several times faster. [claim: ops-mps]
- On MPS, cast float64 columns to float32 before `from_pandas`: a categorical column with float values (sklearn's diabetes `sex`, for one) raises `TypeError` in `sdm`, also through `.to("mps")`; after the cast the diabetes quickstart MAE matched CPU. [claim: ops-mps-float64]
- Kumo Relational on MPS: start Python with `PYTORCH_ENABLE_MPS_FALLBACK=1` (one op of its forward is missing on MPS and falls back to CPU); the sampler itself always runs on CPU. [claim: rel-mps-fallback, rel-sampler-cpu]
- CPU only is enough for panels of a few thousand rows: minutes and under 3 GB on one core. [claim: cost-one-core]

## Cost

- Predict time is linear in `num_estimators`, and large costs 3 to 7 times small. [claim: cost-linear-estimators]
- Peak memory on macOS differed from the Linux figures by more than 25 percent on some rows, in both directions; measure on your own machine. [claim: cost-rss-platform]

## Closed network

- After one online run has filled the Hugging Face cache, every model here loaded with `HF_HUB_OFFLINE=1`; copy the cache across for a closed network. [claim: ops-airgap]

## Outbound data

- Never set `KUMO_RELATIONAL_EXPLAIN_LLM_API_KEY` to an external service, and pass `explain=dict(skip_summary=True)`; the `explain_egress` guard refuses the risky combination. [claim: guards-tested]

## Licences

- `sdm.models.TimesFM3` requires `accept_license=True` at construction. [claim: ops-timesfm-licence]

## Upstream documentation, untested

- Weights: Kumo Tabular and Kumo Relational under OpenMDW-1.1, Kumo Forecast under Apache-2.0, code under Apache-2.0; the NIM container has separate Nvidia terms. [doc: docs.nvidia.com/sdgm]
- A plain `pip install torch` on Linux pulled 5.7 GB of GPU libraries in the exploration chat; use the CPU-only wheel where there is no GPU. [doc: brief, chat sandbox]
- NIM runs on A10G, L4, L40S and H100 GPUs under Linux; no published VRAM minimum was found. Measured Tabular capacity on a 24 GB L4: about 37.6 million context cells for large at 128 columns. [doc: docs.nvidia.com/sdgm]
- Kumo Engine fine-tuning needs at least 8 vCPUs and 12 GiB RAM, with scratch four times the source data on local SSD. [doc: docs.nvidia.com/sdgm]
