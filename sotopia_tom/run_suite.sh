#!/usr/bin/env bash
# Run scenarios × conditions for one seed, then write readable logs and OVERVIEW.md per scenario.
# Scoring is separate: judge_eff.py / judge_official.py (official PR #356 judge).
#
#   bash run_suite.sh                      # defaults below
#   SEED=0 EFFORT=medium JOBS=4 bash run_suite.sh
#
# Layout: $OUT/s<ID>/{*.json, *.md, OVERVIEW.md, run_logs/*.stdout}
set -euo pipefail
cd "$(dirname "$0")"

SEED=${SEED:-42}
EFFORT=${EFFORT:-high}
P_FAULT=${P_FAULT:-0.3}
MAX_TURNS=${MAX_TURNS:-60}
JOBS=${JOBS:-5}                       # episodes in parallel
SCENARIOS=${SCENARIOS:-"3 41 102 122 141"}
CONDITIONS=${CONDITIONS-"clean loss delay corruption"}   # set but empty = run nothing
OUT=${OUT:-outputs/v2_seed${SEED}_${EFFORT}}
# sotopia checkout (venv + .env) next to tom_faults/; override with SOTOPIA_DIR
SOTOPIA_DIR=${SOTOPIA_DIR:-../../sotopia}
PY=${PY:-$SOTOPIA_DIR/.venv/bin/python}

set -a; source "$SOTOPIA_DIR/.env"; set +a

echo "seed=$SEED effort=$EFFORT p=$P_FAULT max_turns=$MAX_TURNS jobs=$JOBS out=$OUT"
for s in $SCENARIOS; do mkdir -p "$OUT/s$s/run_logs"; done

run_one() {
    local s=$1 c=$2
    local log="$OUT/s$s/run_logs/$c.stdout"
    if "$PY" run_episode.py --scenario "$s" --condition "$c" --p "$P_FAULT" --seed "$SEED" \
        --max-turns "$MAX_TURNS" --reasoning-effort "$EFFORT" --out-dir "$OUT/s$s" >"$log" 2>&1; then
        echo "done   s$s $c: $(grep -E 'turns; usage' "$log" | cut -c1-90)"
    else
        echo "FAILED s$s $c (see $log)"
    fi
}
export -f run_one
export OUT P_FAULT SEED MAX_TURNS EFFORT PY

for s in $SCENARIOS; do for c in $CONDITIONS; do echo "$s $c"; done; done \
    | xargs -r -P "$JOBS" -L 1 bash -c 'run_one "$0" "$1"'

for s in $SCENARIOS; do
    d="$OUT/s$s"
    ls "$d"/*.json >/dev/null 2>&1 || { echo "no logs for s$s"; continue; }
    "$PY" render_episode.py "$d"/*.json >/dev/null
    "$PY" compare_runs.py "$d"/*.json -o "$d/OVERVIEW.md" >/dev/null
    echo "wrote $d/OVERVIEW.md and one .md per log"
done

grep -h "aborted" "$OUT"/s*/run_logs/*.stdout && echo "WARNING: some episodes aborted, see above" || true
