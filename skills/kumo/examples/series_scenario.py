"""One short series with given drivers: a quarterly series, 12 quarters ahead under a driver scenario.

The steps follow reference/series.md:
  1. One call, tools/series.py: backtest(y, X, horizon, season). X holds the drivers for every quarter of the
     history and then the 12 given quarters. It forecasts from rolling origins inside the history with each
     model (Chronos-2 with the driver paths, Kumo Tabular on the level, Kumo Tabular on the change since the
     origin) and each simple forecast (last value, last season, mean of the last 4 and 8 quarters, each
     quarter's mean over 3 years), all on the same origins and all from values known at the origin.
  2. Read the summary: MASE and MAPE by horizon block for every forecast, and the verdict. A Kumo model
     ships alone only if it beats the best simple forecast by more than 2 standard errors over the origins;
     one that loses by as much is dropped; in between, the average of the two ships.
  3. Take forecast(): the forecast to ship, the best Kumo model's, the simple one's, and an 80% band made from
     the shipped forecast's own backtest errors at each horizon block.
  4. Ask what drives it: drivers() raises each driver's path by one SD and compares the response with the
     same shock when the driver's history is shifted in time (its link to the series cut).
  5. The same series with a driver that does nothing: the bar a model has to clear there, and what the
     hidden quarters said about the choice.

Run:  python series_scenario.py   (about 2 minutes on Apple MPS; synthetic data, seed 0)
"""
import pathlib
import sys
import warnings

HERE = pathlib.Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent / "tools"), str(HERE)]

import numpy as np                                                      # noqa: E402
import torch                                                            # noqa: E402

import _synth as SY                                                     # noqa: E402
import series as S                                                      # noqa: E402

warnings.filterwarnings("ignore")
DEVICE = "mps" if torch.backends.mps.is_available() else "cpu"
SEED, H, SEASON = 0, 12, 4
df = SY.quarterly(SEED)
n = len(df) - H                                                         # 96 quarters of history, then 12 given
y, X = df["y"].to_numpy()[:n], df[["activity", "rate"]]
print(f"data: quarterly seed {SEED}, sha {SY.sha16(df)}; {n} quarters of history, {H} given quarters; models on {DEVICE}")

# 1. the backtest: every model and simple forecast on the same rolling origins
bt = S.backtest(y, X, horizon=H, season=SEASON, period=df["q"].to_numpy(), labels=df["quarter"].iloc[:n], device=DEVICE, seed=SEED)

# 2. the scores by horizon and the verdict
print("\n" + bt.summary())

# 3. the forecast to ship, with the hidden outcome beside it (known here because the data are synthetic)
out = bt.forecast().assign(actual=df["y"].to_numpy()[n:])
print("\n" + out[["step", "forecast", "shipped", "kumo", "baseline", "lo80", "hi80", "actual"]].round(1).to_string(index=False))
scale = S.mase_scale(y, SEASON)
for col in ("forecast", "kumo", "baseline"):
    e = np.abs(out[col] - out["actual"])
    print(f"hidden 12 quarters, {col:8s}: MASE {e.mean() / scale:.2f}, MAPE {S.mape(out['actual'], out[col]):.1f}%")
print(f"80% band held {np.mean((out['actual'] >= out['lo80']) & (out['actual'] <= out['hi80'])):.0%} of the 12 outcomes")

# 4. what drives the model's forecast (activity has an effect of 4 per unit by construction, rate has none)
d = bt.drivers(placebo=19)
print(f"\ndrivers of {d.attrs['model']} (+{d.attrs['shock_sd']:g} SD on the given path, {d.attrs['placebo']} time-shift placebos):")
print(d.round(3).to_string(index=False))

# 5. the same noise and season with a driver that does nothing
flat = SY.quarterly(SEED, effect=0.0)
bt0 = S.backtest(flat["y"].to_numpy()[:n], flat[["activity", "rate"]], horizon=H, season=SEASON, period=flat["q"].to_numpy(),
                 models=["chronos2_cov", "tabular_level"], device=DEVICE, seed=SEED)
v = bt0.verdict()
print(f"\nno real driver: {v['why']}.")
out0 = bt0.forecast().assign(actual=flat["y"].to_numpy()[n:])
s0 = S.mase_scale(flat["y"].to_numpy()[:n], SEASON)
print("hidden 12 quarters: shipped MASE {:.2f}; the best Kumo model's {:.2f}, the best simple forecast's {:.2f}".format(
    *(np.abs(out0[c] - out0["actual"]).mean() / s0 for c in ("forecast", "kumo", "baseline"))))
