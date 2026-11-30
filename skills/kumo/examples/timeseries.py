"""Time series: one weekly series, 13 weeks ahead, with a leading covariate and a scenario.

The steps follow reference/explore.md, section Time series:
  1. Count the history: Kumo Forecast refuses fewer than 512 rows (forecast_history guard), and
     retrieval (alpha < 1) needs 512 + max(72, horizon).
  2. Rolling origins: forecast 13 weeks from several origins and score MASE (scaled by the
     in-sample seasonal-naive error); one origin is one draw.
  3. Candidates on the same origins: Chronos-2 without covariates; Chronos-2 with backlog shifted
     by the lead found on the history (forecast.chronos2_lead: the observed backlog covers the first
     weeks, a Chronos-2 forecast of backlog the rest; an unrelated covariate is gated out); 52-week
     seasonal naive; ETS (additive trend and season); and Kumo Forecast on CPU at a few settings (on
     MPS sdm casts to float64 and fails; past covariates only matter with cross_channel=True).
  4. Fix the default first (Chronos-2 with backlog at its lead; chronos2_lead falls back to y alone when it
     leaves the covariate out) and switch on the validation origins only to a candidate that beats it by
     more than 2 standard errors of the paired per-origin differences: on 4 origins the lowest mean is noise.
  5. Read the test origins once, for the pick and for every candidate.
  6. Chronos-2 for a scenario: it takes a future covariate path and returns 21 quantiles.

Run:  python timeseries.py        (about 10 s; Kumo Forecast on CPU, Chronos-2 on MPS; synthetic data, seed 0)
"""
import pathlib
import sys
import warnings

HERE = pathlib.Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent / "tools"), str(HERE)]

import numpy as np                                                      # noqa: E402
import torch                                                            # noqa: E402
from statsmodels.tsa.holtwinters import ExponentialSmoothing           # noqa: E402

import _synth as S                                                      # noqa: E402
import forecast as F                                                    # noqa: E402
import guards as G                                                      # noqa: E402

warnings.filterwarnings("ignore")
DEVICE = "mps" if torch.backends.mps.is_available() else "cpu"
SEED, H, SEASON = 0, 13, 52
df = S.weekly(SEED)
y, x = df.y.to_numpy(), df.backlog.to_numpy()
print(f"data: weekly seed {SEED}, sha {S.sha16(df)}; {len(df)} weeks; Chronos-2 on {DEVICE}, Kumo Forecast on cpu")

# 1. history length and the other guards (they fire before any model runs)
for label, call in (("400 weeks of history", lambda: F.kumo_forecast(y[:400], H)),
                    ("a future covariate path", lambda: F.kumo_forecast(y[:600], H, x_hist=x[:600], x_future=x[600:613])),
                    ("device='mps'", lambda: F.kumo_forecast(y[:600], H, device="mps"))):
    try:
        call()
    except (G.GuardError, ValueError) as error:
        msg = error.result["message"] if isinstance(error, G.GuardError) else str(error)
        print(f"refused with {label}: {msg[:105]} ...")

# 2-3. origins, MASE and baselines
VALIDATION, TEST = [596, 609, 622, 635], [648, 661, 674, 687]


def mase(pred, o):
    scale = np.mean(np.abs(y[SEASON:o] - y[:o - SEASON]))
    return float(np.mean(np.abs(np.asarray(pred).ravel() - y[o:o + H])) / scale)


def seasonal_naive(o):
    return y[o - SEASON:o - SEASON + H]


def ets(o):
    return ExponentialSmoothing(y[:o], trend="add", seasonal="add", seasonal_periods=SEASON).fit().forecast(H)


def kumo(o, alpha=1.0, cross_channel=True):
    return F.kumo_forecast(y[:o], H, x_hist=x[:o], alpha=alpha, cross_channel=cross_channel)


def chronos(o):
    return F.median(F.chronos2(y[:o], horizon=H, device=DEVICE))


def chronos_lead(o):
    bands, _ = F.chronos2_lead(y[:o], x[:o], H, device=DEVICE)
    return F.median(bands)


info = F.lead(y[:VALIDATION[0]], x[:VALIDATION[0]], max_lag=H)
print(f"\nlead on the history before week {VALIDATION[0]}: backlog leads y by {info['lag']} weeks "
      f"(r {info['r']:.2f}, gate {info['threshold']:.2f}, used: {info['use']})")

# 4. a default fixed in advance; another candidate replaces it only by a paired gain of more than 2 SE
models = {"chronos2 (no covariate)": chronos, "chronos2 + backlog at its lead": chronos_lead,
          "seasonal_naive": seasonal_naive, "ets": ets}
models.update({f"kumo_forecast alpha {a} cc {cc}": (lambda o, a=a, cc=cc: kumo(o, a, cc))
               for a in (1.0, 0.7) for cc in (True, False)})
DEFAULT = "chronos2 + backlog at its lead"
per = {name: np.array([mase(f(o), o) for o in VALIDATION]) for name, f in models.items()}
print("\nvalidation MASE (origins " + ", ".join(map(str, VALIDATION)) + "), and the paired gain over the default:")
gains = {}
for name, v in sorted(per.items(), key=lambda kv: kv[1].mean()):
    d = per[DEFAULT] - v                                          # positive: better than the default
    gains[name] = (d.mean(), d.std(ddof=1) / np.sqrt(len(d)))
    print(f"  {name:32s} {v.mean():.3f}" + ("" if name == DEFAULT else f"   gain {gains[name][0]:+.3f} (SE {gains[name][1]:.3f})"))
winners = [n for n, (g, se) in gains.items() if n != DEFAULT and g > 0 and g > 2 * se]
pick = max(winners, key=lambda n: gains[n][0]) if winners else DEFAULT
print(f"picked: {pick}" + ("  (the default: no candidate beat it by 2 SE)" if pick == DEFAULT else ""))

# 5. read the test origins once
test = {name: [mase(f(o), o) for o in TEST] for name, f in models.items()}
print("\ntest MASE by origin (" + ", ".join(map(str, TEST)) + "), lower is better, below 1 beats in-sample naive:")
for name, v in test.items():
    print(f"  {name:32s} " + " ".join(f"{m:5.2f}" for m in v) + f"   mean {np.mean(v):.2f}"
          + ("   <- picked" if name == pick else ""))

# 6. a scenario through Chronos-2: backlog path +3 for the whole horizon
base_path = x[-1] * 0.9 ** np.arange(1, H + 1)
runs = {name: F.chronos2(y, x_hist=x, x_future=path, device=DEVICE)
        for name, path in (("base", base_path), ("backlog +3", base_path + 3))}
med = {n: r[[c for c in r.columns if c.endswith("q50")][0]].to_numpy() for n, r in runs.items()}
shift = med["backlog +3"] - med["base"]
print(f"\nChronos-2 scenario, median shift: weeks 1-4 {shift[:4].mean():+.2f}, weeks 5-13 {shift[4:].mean():+.2f} "
      f"(the series follows backlog with a 4-week lead and a coefficient of 1.5, so about +4.5 from week 5)")
q_lo, q_hi = [c for c in runs["base"].columns if c.endswith("q05")][0], [c for c in runs["base"].columns if c.endswith("q95")][0]
print(f"base path, week 13: median {med['base'][-1]:.1f}, 90% band {runs['base'][q_lo].iloc[-1]:.1f} to {runs['base'][q_hi].iloc[-1]:.1f}")
print("\nwhat this cannot tell you: Kumo Forecast returns points only (no interval) and ignores a future path; "
      "Chronos-2's quantiles were not calibrated here; four origins are a small sample.")

# 7. the post-fit report on Chronos-2 with backlog at its lead over the whole history: a rolling-origin backtest
#    against seasonal naive and ETS, band coverage by step, the lead found and its validation
F.chronos2_lead(y, x, H, device=DEVICE)

import json                                                       # noqa: E402
import report as RP                                               # noqa: E402
page = RP.write(None, HERE / "output" / "timeseries_report.html", budget="quick")
head = json.loads(page.read_text().split('id="data-headline">')[1].split("</script>")[0])
print(f"\nreport: output/{page.name}, monitoring baseline output/{page.with_suffix('.profile.json').name}")
print("  " + head["text"])

