#!/bin/bash
# K0-03: run every bench.py row from the brief, one process each (peak RSS per row), one torch
# thread (bench.py sets it). The first row runs twice at the end to show run-to-run noise.
# Usage: bash bench_all.sh [python]   -> appends to ../kb/results/phase0/bench.txt
cd "$(dirname "$0")"
PY="${1:-$HOME/.venvs/kumo-sdm/bin/python}"
OUT=../kb/results/phase0/bench.txt
echo "# $(date -u +%FT%TZ) $(uname -sm) $("$PY" -c 'import platform; print(platform.python_version())')" >> "$OUT"
while read -r args; do
    [ -z "$args" ] && continue
    line=$("$PY" bench.py $args 2>/dev/null | grep -E '^(TAB|FORECAST)') || line="FAIL $args"
    echo "$line" | tee -a "$OUT"
done <<'EOF'
tab small regression 2000 8 80 1
tab small regression 2000 8 80 8
tab large regression 2000 8 80 1
tab large regression 2000 8 80 8
tab small classification 10000 30 1000 1
tab large classification 10000 30 1000 1
forecast 520 13 1.0
forecast 700 13 0.7
tab small regression 2000 8 80 1
EOF
