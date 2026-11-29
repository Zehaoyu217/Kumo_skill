# Install, cost, closed networks, licences

## Install

- `pip install structured-data-models scikit-learn "kumo-relational-client[relational]"` installs on Linux and on macOS arm64 (Python 3.13 here); the pinned versions are in `.specs/kumo/harness/requirements-tested.txt`. [claim: ops-macos-install]
- Kumo Relational in process also needs `pyg-lib`, which the `sdm` package does not declare; `RelationalSampler` raises `ImportError` without it. Its error message names a PyG wheel index, but no pyg-lib wheel exists for torch 2.15 on macOS arm64; build it from source against the installed torch (needs cmake and a C++ compiler): `git clone --depth 1 --branch 0.9.0 --recurse-submodules https://github.com/pyg-team/pyg-lib.git`, then in it `pip wheel . --no-build-isolation --no-deps -w dist` and `pip install dist/pyg_lib-*.whl`. [claim: ops-pyg-lib]
- Weights download from Hugging Face on first use; the reference quickstart then reproduced Nvidia's published accuracy (0.974) and MAE (41.23). [claim: ops-macos-install]

## Devices

- Apple silicon: pass `device="mps"`; Kumo Tabular gave the same RMSE as CPU and ran several times faster. [claim: ops-mps]
- On MPS, cast float64 columns to float32 before `from_pandas`: a categorical column with float values (sklearn's diabetes `sex`, for one) raises `TypeError` in `sdm`, also through `.to("mps")`; after the cast the diabetes quickstart MAE matched CPU. [claim: ops-mps-float64]
- Kumo Forecast runs on CPU only (on MPS `sdm` casts to float64 inside its forward and raises `TypeError`); Chronos-2 runs on MPS and matched CPU. [claim: fc-mps]
- Kumo Relational on MPS: start Python with `PYTORCH_ENABLE_MPS_FALLBACK=1` (one op of its forward is missing on MPS and falls back to CPU); the sampler itself always runs on CPU. [claim: rel-mps-fallback, rel-sampler-cpu]

## Cost

- Peak memory on macOS differed from the Linux figures by more than 25 percent on 4 of 8 bench rows, in both directions (from -38 to +35 percent); a large classification call with 10,000 context rows by 30 columns peaked at 7.2 GB. Measure on your own machine. [claim: cost-rss-platform]

## Closed network

- After one online run has filled the Hugging Face cache, every model here loaded with `HF_HUB_OFFLINE=1`; copy the cache across for a closed network. [claim: ops-airgap]

## Outbound data

- Never set `KUMO_RELATIONAL_EXPLAIN_LLM_API_KEY` to an external service, and pass `explain=dict(skip_summary=True)`; the `explain_egress` guard refuses the risky combination. [claim: guards-tested]

## Licences

- `sdm.models.TimesFM3` requires `accept_license=True` at construction. [claim: ops-timesfm-licence]

## Upstream documentation, untested


## Upstream documentation, untested

Not verified here: stated by Nvidia, a paper or the brief, or measured without a clear verdict. Use only where it changes what you do. [claim: ops-macos-install]

- One-core timings, measured with the machine oversubscribed by other jobs (load 63 then 34 on 15 cores), so K0-03 left them untested: a 2,000-row panel predict took 13 s small and 52 s large (8 estimators) under 1.8 GB; 8 estimators cost 7.3 to 8.0 times 1, and large 4.1 to 4.4 times small. Rerun K0-03 on a quiet machine. [doc: K0-03 r2 under load]
- Weights: Kumo Tabular and Kumo Relational under OpenMDW-1.1, Kumo Forecast under Apache-2.0, code under Apache-2.0; the NIM container has separate Nvidia terms. [doc: docs.nvidia.com/sdgm]
- A plain `pip install torch` on Linux pulled 5.7 GB of GPU libraries in the exploration chat; use the CPU-only wheel where there is no GPU. [doc: brief, chat sandbox]
- NIM runs on A10G, L4, L40S and H100 GPUs under Linux; no published VRAM minimum was found. Measured Tabular capacity on a 24 GB L4: about 37.6 million context cells for large at 128 columns. [doc: docs.nvidia.com/sdgm]
- Kumo Engine fine-tuning needs at least 8 vCPUs and 12 GiB RAM, with scratch four times the source data on local SSD. [doc: docs.nvidia.com/sdgm]
