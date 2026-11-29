"""Regenerate the API cards and the limits table from the installed wheels (K0-05).

    python skills/kumo/tools/capabilities.py            # writes reference/capabilities.json + reference/limits.md
    python skills/kumo/tools/capabilities.py --check    # exit 1 if the files on disk differ from the wheel

Nothing here is typed by hand: every signature, metadata entry and limit is read from the
installed packages, and every row of limits.md names the module attribute it came from.
"""
from __future__ import annotations

import argparse
import importlib
import importlib.metadata as md
import inspect
import json
import sys
from pathlib import Path

REF = Path(__file__).resolve().parent.parent / "reference"
PACKAGES = ["structured-data-models", "kumo-relational-client", "kumo-relational-engine", "torch"]


def sig(obj, name):
    fn = getattr(obj, name, None)
    if fn is None:
        return None
    try:
        return str(inspect.signature(fn))
    except (TypeError, ValueError):
        return None


def jsonable(v):
    try:
        json.dumps(v)
        return v
    except TypeError:
        if isinstance(v, dict):
            return {str(k): jsonable(x) for k, x in v.items()}
        if isinstance(v, (list, tuple, set)):
            return [jsonable(x) for x in v]
        return repr(v)


def model_cards():
    import sdm
    cards = {}
    for name in sorted(dir(sdm.models)):
        obj = getattr(sdm.models, name)
        if not inspect.isclass(obj) or name.startswith("_"):
            continue
        doc = (inspect.getdoc(obj) or "").strip().splitlines()
        cards[name] = {
            "module": obj.__module__,
            "summary": doc[0] if doc else "",
            "init": sig(obj, "__init__"),
            "forward": sig(obj, "forward"),
            "fit": sig(obj, "fit"),
            "predict": sig(obj, "predict"),
            "metadata": jsonable(getattr(obj, "metadata", None)),
        }
    return cards


def explainer_cards():
    try:
        explain = importlib.import_module("sdm.explain")
    except ImportError:
        return {}
    out = {}
    for name in sorted(dir(explain)):
        obj = getattr(explain, name)
        if inspect.isclass(obj) and not name.startswith("_"):
            out[name] = {"init": sig(obj, "__init__"), "explain": sig(obj, "explain")}
    return out


def relational_engine():
    from kumo_relational_engine.runmode import RunMode
    rfm = importlib.import_module("kumo_relational_engine.rfm.rfm")
    out = {"RunMode": [m.value for m in RunMode]}
    for attr in ("_MAX_CONTEXT_SIZE", "_DEFAULT_NUM_NEIGHBORS", "_MAX_PRED_SIZE", "_MAX_TEST_SIZE",
                 "_MAX_SIZE", "_MAX_HOPS", "_MAX_SUBGRAPH_TABLES", "_RANDOM_SEED", "_MAX_INVALID_PARAMS"):
        v = getattr(rfm, attr, None)
        if hasattr(v, "default_factory") and v.default_factory is not None:   # defaultdict
            v = {"default": v.default_factory(), **{str(k): x for k, x in v.items()}}
        elif isinstance(v, dict):
            v = {getattr(k, "value", str(k)): x for k, x in v.items()}
        out[attr] = jsonable(v)
    inf = importlib.import_module("kumo_relational_engine.api.rfm.inference")
    configs = {}
    for name in ("InferenceConfig", "ClassificationInferenceConfig", "RegressionInferenceConfig"):
        cls = getattr(inf, name, None)
        fields = getattr(cls, "__pydantic_fields__", {}) if cls else {}
        configs[name] = {f: {"annotation": repr(fi.annotation), "default": jsonable(fi.default),
                             "constraints": [repr(m) for m in fi.metadata]} for f, fi in fields.items()}
    out["inference_configs"] = configs
    lexer = importlib.import_module("kumo_relational_engine.pql.grammar.PQLGrammarLexer").PQLGrammarLexer
    out["pql_literals"] = [t.strip("'") for t in lexer.literalNames if t and t != "<INVALID>"]
    out["pql_symbols"] = [t for t in lexer.symbolicNames if t and t != "<INVALID>"]
    return out


def relational_client():
    out = {}
    for mod, names in [("kumo_relational_client", ["RelationalClient"]),
                       ("kumo_relational_client.relational", ["Graph", "LocalTable"])]:
        try:
            m = importlib.import_module(mod)
        except ImportError as error:
            out[mod] = f"import failed: {error}"
            continue
        for n in names:
            cls = getattr(m, n, None)
            if cls is None:
                continue
            methods = {k: sig(cls, k) for k, v in vars(cls).items()
                       if callable(v) and not k.startswith("_")}
            out[f"{mod}.{n}"] = {"init": sig(cls, "__init__"), "methods": methods}
    return out


def build():
    versions = {p: md.version(p) for p in PACKAGES}
    return {"generated_by": "skills/kumo/tools/capabilities.py", "versions": versions,
            "python": sys.version.split()[0], "models": model_cards(),
            "explainers": explainer_cards(), "relational_engine": relational_engine(),
            "relational_client": relational_client()}


def limits_md(c):
    e, v = c["relational_engine"], c["versions"]
    src = "kumo_relational_engine.rfm.rfm"
    rows = [
        ("Relational", "Run modes", ", ".join(e["RunMode"]), "kumo_relational_engine.runmode.RunMode"),
        ("Relational", "Context examples by run mode",
         ", ".join(f"{k} {x:,}" for k, x in e["_MAX_CONTEXT_SIZE"].items()), f"{src}._MAX_CONTEXT_SIZE"),
        ("Relational", "Default fan-out per hop",
         "; ".join(f"{k} {x}" for k, x in e["_DEFAULT_NUM_NEIGHBORS"].items()), f"{src}._DEFAULT_NUM_NEIGHBORS"),
        ("Relational", "Max hops", e["_MAX_HOPS"], f"{src}._MAX_HOPS"),
        ("Relational", "Max tables in a subgraph", e["_MAX_SUBGRAPH_TABLES"], f"{src}._MAX_SUBGRAPH_TABLES"),
        ("Relational", "Max prediction rows per call",
         ", ".join(f"{k} {x:,}" for k, x in e["_MAX_PRED_SIZE"].items()), f"{src}._MAX_PRED_SIZE"),
        ("Relational", "Max evaluation rows per call",
         ", ".join(f"{k} {x:,}" for k, x in e["_MAX_TEST_SIZE"].items()), f"{src}._MAX_TEST_SIZE"),
        ("Relational", "Request context size", f"{e['_MAX_SIZE']:,} bytes ({e['_MAX_SIZE'] / 2**20:g} MiB)",
         f"{src}._MAX_SIZE"),
        ("Relational", "Default random seed", e["_RANDOM_SEED"], f"{src}._RANDOM_SEED"),
    ]
    for name, fields in e["inference_configs"].items():
        for f, info in fields.items():
            if info["constraints"]:
                rows.append(("Relational", f"{name}.{f}", f"default {info['default']}; {', '.join(info['constraints'])}",
                             "kumo_relational_engine.api.rfm.inference"))
    for name, card in c["models"].items():
        for k, x in (card["metadata"] or {}).items():
            rows.append((name, k, str(x).replace("|", "/"), f"sdm.models.{name}.metadata"))
    head = ("<!-- generated by skills/kumo/tools/capabilities.py; do not edit. Regenerate after any "
            "package upgrade. -->\n# Limits read from the installed wheels\n\n"
            f"Versions: {', '.join(f'{k} {x}' for k, x in v.items())}; Python {c['python']}.\n"
            "Every row is read from the module attribute in the last column, not typed by hand; "
            "`python tools/capabilities.py --check` confirms the installed wheels still match, so there is "
            "no need to read those attributes again.\n\n"
            "| Model | Limit | Value | Source |\n| --- | --- | --- | --- |\n")
    return head + "\n".join(f"| {a} | {b} | {x} | `{s}` |" for a, b, x, s in rows) + "\n"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true", help="exit 1 if the files on disk are stale")
    a = ap.parse_args()
    c = build()
    cj = json.dumps(c, indent=1, sort_keys=False) + "\n"
    lm = limits_md(c)
    targets = {REF / "capabilities.json": cj, REF / "limits.md": lm}
    if a.check:
        import torch
        stale = [str(p) for p, text in targets.items() if not p.exists() or p.read_text() != text]
        print("stale: " + ", ".join(stale) if stale else "capability cards match the installed wheels")
        print("versions: " + ", ".join(f"{k} {x}" for k, x in c["versions"].items()))
        print(f"devices: cuda {torch.cuda.is_available()}, mps {torch.backends.mps.is_available()} "
              "(Kumo Tabular and Chronos-2 take device='mps'; Kumo Forecast runs on cpu)")
        sys.exit(1 if stale else 0)
    REF.mkdir(parents=True, exist_ok=True)
    for p, text in targets.items():
        p.write_text(text)
    print(f"wrote {REF / 'capabilities.json'} ({len(c['models'])} model cards) and {REF / 'limits.md'}")


if __name__ == "__main__":
    main()
