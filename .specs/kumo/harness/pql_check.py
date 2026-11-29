"""Offline PQL syntax check using the parser inside kumo-relational-engine.

Needs no server. It checks grammar only: table and column names are not resolved
against a graph, and the foundation-model validator (which rejects FIRST, LAST,
COUNT_DISTINCT and friends) runs later, at predict time.

Usage:  python pql_check.py                 runs the reference queries below
        python pql_check.py "PREDICT ..."   checks one query
"""
from __future__ import annotations

import sys

from kumo_relational_engine.pql.parser import PQLParser

REFERENCE = {
    # expected to parse
    "vendor_binary": ("PREDICT COUNT(incidents.*, 0, 90, days) > 0 FOR EACH vendors.vendor_id "
                      "WHERE SUM(spend.amount, -180, 0, days) > 0", True),
    "vendor_count": ("PREDICT COUNT(incidents.*, 0, 90, days) FOR EACH vendors.vendor_id", True),
    "vendor_high_severity": ("PREDICT COUNT(incidents.* WHERE incidents.severity = 'high', 0, 90, days) > 0 "
                             "FOR EACH vendors.vendor_id", True),
    "vendor_forecast": ("PREDICT COUNT(incidents.*, 0, 30, days) FORECAST 3 TIMEFRAMES "
                        "FOR EACH vendors.vendor_id", True),
    "revenue_forecast": ("PREDICT SUM(revenue.amount, 0, 1, weeks) FORECAST 13 TIMEFRAMES "
                         "FOR EACH lines.line_id", True),
    "single_entity": ("PREDICT COUNT(incidents.*, 0, 90, days) > 0 FOR vendors.vendor_id='V00412'", True),
    "months_unit": ("PREDICT COUNT(incidents.*, 0, 3, months) > 0 FOR EACH vendors.vendor_id", True),
    "static_filter": ("PREDICT COUNT(incidents.*, 0, 90, days) > 0 FOR EACH vendors.vendor_id "
                      "WHERE vendors.tier = 'critical'", True),
    # expected to be refused
    "forecast_clause_after_entity": ("PREDICT COUNT(incidents.*, 0, 30, days) FOR EACH vendors.vendor_id "
                                     "FORECAST 3 TIMEFRAMES", False),
    "missing_comma": ("PREDICT COUNT(incidents.*, 0, 90 days) > 0 FOR EACH vendors.vendor_id", False),
}


def parses(query: str) -> tuple[bool, str]:
    try:
        PQLParser().to_parsed_predictive_query(query)
        return True, ""
    except Exception as e:  # any refusal counts
        return False, f"{type(e).__name__}: {str(e).splitlines()[0][:160]}"


if __name__ == "__main__":
    if len(sys.argv) > 1:
        ok, msg = parses(sys.argv[1])
        print("OK" if ok else f"REFUSED  {msg}")
        sys.exit(0 if ok else 1)
    bad = 0
    for name, (q, want) in REFERENCE.items():
        ok, msg = parses(q)
        agree = ok == want
        bad += not agree
        print(f"{'as expected' if agree else 'UNEXPECTED '}  {name}: {'parses' if ok else 'refused'} {msg}")
    print(f"== {len(REFERENCE) - bad} as expected, {bad} unexpected ==")
    sys.exit(1 if bad else 0)
