"""Relational client wrappers: graph builder with the leak guard, PQL syntax check, guarded predict.

    import relational as R
    graph = R.graph({"vendors": (df, {"primary_key": "vendor_id"}),
                     "incidents": (inc, {"primary_key": "incident_id", "time_column": "opened_at"})},
                    links=[("incidents", "vendor_id", "vendors")],
                    allow_columns={"vendors.tier": "set at onboarding, never updated"})
    R.check_pql("PREDICT COUNT(incidents.*, 0, 90, days) > 0 FOR EACH vendors.vendor_id")
    frame = R.predict(url, graph, query, indices=[...], anchor_time=..., run_mode="fast", random_seed=7)

predict() needs a reachable NIM server; the client calls /v1/health before anything else.
"""
from __future__ import annotations

import guards as G


def graph(tables: dict, links: list[tuple[str, str, str]], allow_columns: dict | None = None, allow=None):
    """tables: {name: (DataFrame, {"primary_key", "time_column", "end_time_column"})};
    links: (child, foreign key, parent). Non-key columns of undated tables must be allowed by
    "table.column" with a reason, or the undated_table_columns guard raises."""
    from kumo_relational_client import relational
    fks = {}
    for child, fk, _parent in links:
        fks.setdefault(child, []).append(fk)
    features, meta = {}, {}
    for name, (df, m) in tables.items():
        meta[name] = {"time_column": m.get("time_column"), "primary_key": m.get("primary_key"),
                      "keys": fks.get(name, [])}
        for col in df.columns:
            if col not in (m.get("time_column"), m.get("end_time_column")):
                features[f"{name}.{col}"] = name
    G.enforce(G.undated_table_columns(features, meta, allow_columns), allow)
    g = relational.Graph(tables=[relational.LocalTable(df, name=n, **{k: v for k, v in m.items() if v})
                                 for n, (df, m) in tables.items()])
    for child, fk, parent in links:
        g.link(child, fk, parent)
    g.validate()
    return g


def check_pql(query: str, allow=None) -> dict:
    return G.enforce(G.pql_syntax(query), allow)


def predict(url: str, graph, query: str, *, explain=None, allow=None, **kwargs):
    """Guarded RelationalClient(url).relational(graph).predict(query, ...). explain defaults to off;
    pass explain=dict(skip_summary=True) to keep subgraph values from leaving the machine."""
    from kumo_relational_client import RelationalClient
    check_pql(query, allow)
    G.enforce(G.explain_egress(explain), allow)
    if explain is not None:
        kwargs["explain"] = explain
    return RelationalClient(url=url).relational(graph).predict(query, **kwargs)
