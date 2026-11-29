"""One-core timing and memory for Kumo Tabular and Kumo Forecast with random weights.

Random weights (pretrained=False) cost the same compute as real ones; outputs are meaningless.
Peak RSS is read from ru_maxrss, which is kilobytes on Linux and bytes on macOS.

  python bench.py tab <small|medium|large> <regression|classification> <ctx_rows> <cols> <query_rows> <estimators>
  python bench.py forecast <history_rows> <horizon> <alpha>
On Linux, prefix with `taskset -c 0` to pin one core.
"""
import resource, sys, time
import numpy as np, pandas as pd, torch
torch.set_num_threads(1)
import sdm

def rss():  # peak RSS in GB
    div = 1e9 if sys.platform == "darwin" else 1e6
    return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / div

which = sys.argv[1]
rng = np.random.default_rng(0)

if which.startswith("tab"):
    size, task, n_ctx, n_col, n_q, n_est = sys.argv[2:8]
    n_ctx, n_col, n_q, n_est = int(n_ctx), int(n_col), int(n_q), int(n_est)
    X = rng.normal(size=(n_ctx + n_q, n_col))
    df = pd.DataFrame(X, columns=[f"x{i}" for i in range(n_col)])
    if task == "regression":
        df["y"] = X[:, 0] * 0.5 + rng.normal(size=len(df))
        ov = {}
    else:
        df["y"] = (X[:, 0] + rng.normal(size=len(df)) > 1.5).astype(int)
        ov = {"y": "categorical"}
    table = sdm.TableTensor.from_pandas(df=df, stypes=sdm.infer_stypes(df, overrides=ov), device="cpu")
    t0 = time.time()
    model = sdm.models.KumoTabular(task=task, size=size, pretrained=False, device="cpu")
    t_load = time.time() - t0
    t0 = time.time()
    with torch.no_grad():
        out = model(
            x_context=table[:n_ctx].drop_columns("y"),
            y_context=table[:n_ctx, "y"],
            x_query=table[n_ctx:].drop_columns("y"),
            num_estimators=n_est,
        )
    print(f"TAB size={size} task={task} ctx={n_ctx}x{n_col} query={n_q} est={n_est} "
          f"init={t_load:.1f}s predict={time.time()-t0:.1f}s peak_rss={rss():.2f}GB out={tuple(out.size())}")

elif which == "forecast":
    R, H = int(sys.argv[2]), int(sys.argv[3])
    y = torch.tensor(rng.normal(size=(R, 1)).cumsum(0), dtype=torch.float32)
    xc = torch.tensor(rng.normal(size=(R, 2)), dtype=torch.float32)
    t0 = time.time()
    model = sdm.models.KumoForecast(cross_channel=True, pretrained=False, device="cpu")
    t_load = time.time() - t0
    t0 = time.time()
    with torch.no_grad():
        out = model(x_context=xc, y_context=y, x_query=torch.empty(H, 0), alpha=float(sys.argv[4]))
    print(f"FORECAST R={R} H={H} alpha={sys.argv[4]} init={t_load:.1f}s predict={time.time()-t0:.1f}s "
          f"peak_rss={rss():.2f}GB out={tuple(out.numerical.shape)}")
