"""What a wrapper call leaves behind for tools/report.py: the fitted model object, its data and settings.

    import tabular as T, report as R
    fit = T.fit(ctx, feats, "y", task="regression", device="mps")     # a Fit
    q = fit.predict(qry)                                               # the wrapper's usual output
    R.write(fit, "out/report.html", query=qry)                         # truth read from qry["y"]

Every wrapper call (tabular.fit / regress / classify, forecast.chronos2 / chronos2_lead / kumo_forecast)
also leaves its Fit in fitted.LAST, so R.write(None, ...) reports on the most recent call.
"""
from __future__ import annotations

import datetime as dt
import hashlib
import platform
from dataclasses import dataclass, field
from typing import Any, Callable

import numpy as np
import pandas as pd

LAST: "Fit | None" = None


def versions() -> dict:
    out = {"python": platform.python_version()}
    for name in ("sdm", "torch", "numpy", "pandas", "sklearn", "statsmodels"):
        try:
            mod = __import__(name)
            out[name] = str(getattr(mod, "__version__", "?"))
        except Exception:  # noqa: BLE001
            pass
    try:
        from importlib.metadata import version
        out["structured-data-models"] = version("structured-data-models")
    except Exception:  # noqa: BLE001
        pass
    return out


def frame_sha(df: pd.DataFrame | None) -> str | None:
    """One fingerprint for a frame: column names and order, then the values with numbers as float64
    (so a float32 cast keeps it) and everything else as text."""
    if df is None:
        return None
    h = hashlib.sha256("\x1f".join(map(str, df.columns)).encode())
    for c in df.columns:
        s = df[c]
        if pd.api.types.is_bool_dtype(s):
            v = s.astype("float64")
        elif pd.api.types.is_numeric_dtype(s):
            v = pd.to_numeric(s, errors="coerce").astype("float64")
        else:
            v = s.astype(object).where(s.notna(), None).map(lambda x: None if x is None else str(x))
        h.update(pd.util.hash_pandas_object(v, index=False).values.tobytes())
    return h.hexdigest()[:16]


@dataclass
class Fit:
    """One fitted model and everything needed to read it, re-predict and refit it."""
    family: str                         # "tabular" | "forecast"
    task: str                           # "regression" | "classification" | "forecast"
    model: Any                          # the sdm model object (fitted when the model supports fit())
    model_name: str
    settings: dict
    context: pd.DataFrame | None        # tabular: features + target; forecast: "y" + covariate columns
    target: str | None = None
    features: list = field(default_factory=list)
    stypes: dict = field(default_factory=dict)
    query: pd.DataFrame | None = None   # rows predicted by the call that made this Fit
    output: Any = None                  # quantile frame, Probabilities, Chronos-2 bands or a point array
    extra: dict = field(default_factory=dict)
    guards: list = field(default_factory=list)
    seconds: dict = field(default_factory=dict)
    created: str = field(default_factory=lambda: dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"))
    versions: dict = field(default_factory=versions)
    cache: Any = None                   # the model's fitted cache (tabular), kept with this Fit
    call: dict = field(default_factory=dict)   # {"module", "fn", "args", "kwargs"}: the call that rebuilds it
    _predict: Callable | None = None
    _refit: Callable | None = None

    def predict(self, rows=None, **kw):
        """Tabular: predict new rows with the same context. Forecast: re-run with new future inputs."""
        if self._predict is None:
            raise RuntimeError(f"{self.model_name}: this Fit cannot re-predict (no predict path recorded)")
        return self._predict(rows, **kw)

    def refit(self, *args, **kw) -> "Fit":
        """The same call on other context rows (tabular) or another history (forecast)."""
        if self._refit is None:
            raise RuntimeError(f"{self.model_name}: this Fit cannot refit (no refit path recorded)")
        return self._refit(*args, **kw)

    @property
    def context_sha(self) -> str | None:
        return frame_sha(self.context)

    def release(self):
        """Free the fitted cache (device memory); predict() then raises, refit() still works."""
        self.cache = None
        self._predict = None

    def save(self, path) -> str:
        """Write this Fit's data, settings and rebuilding call to a small pickle (no weights, no cache);
        fitted.load(path) runs the call again and returns the rebuilt Fit."""
        return save(self, path)

    def summary(self) -> str:
        n = 0 if self.context is None else len(self.context)
        return (f"{self.model_name} {self.task}: {n:,} context rows, {len(self.features)} features, "
                f"settings {self.settings}")


def keep(fit: Fit) -> Fit:
    global LAST
    LAST = fit
    return fit


_SAVED = ("family", "task", "model_name", "settings", "context", "target", "features", "stypes", "query",
          "output", "extra", "guards", "seconds", "created", "versions", "call")


def save(fit: Fit, path) -> str:
    import pickle
    state = {k: getattr(fit, k) for k in _SAVED}
    if not fit.call:
        raise ValueError(f"{fit.model_name}: no rebuilding call recorded; refit it with a tools/ wrapper")
    with open(path, "wb") as fh:
        pickle.dump({"kind": "kumo-fit", "version": 1, **state}, fh)
    return str(path)


def load(path, *, rebuild: bool = True) -> Fit:
    """A Fit saved with save(). rebuild=True runs its recorded call again (same rows, settings and seed,
    so the same predictions) and returns the new Fit with its model; rebuild=False returns the record
    alone (enough for report.write's data, settings and provenance panels, not for predictions)."""
    import importlib
    import pickle
    with open(path, "rb") as fh:
        state = pickle.load(fh)
    if state.get("kind") != "kumo-fit":
        raise ValueError(f"{path} is not a saved Fit")
    if not rebuild:
        return Fit(model=None, **{k: state[k] for k in _SAVED})
    call = state["call"]
    out = getattr(importlib.import_module(call["module"]), call["fn"])(*call.get("args", ()), **call.get("kwargs", {}))
    return out if isinstance(out, Fit) else LAST


def as_frame(t) -> pd.DataFrame:
    """A TableTensor (or tensor or array) as a pandas frame."""
    if t is None:
        return None
    if hasattr(t, "to_arrow"):
        return t.to_arrow().to_pandas()
    a = t.cpu().numpy() if hasattr(t, "cpu") else np.asarray(t)
    a = a.reshape(len(a), -1)
    return pd.DataFrame(a, columns=[str(i) for i in range(a.shape[1])])
