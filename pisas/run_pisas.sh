#!/usr/bin/env bash
# Run a PiSAs batch (pipeline -> evaluation -> render) on the 5 chosen 5-agent
# meeting_allocation scenarios, decentralized, with the Sotopia-ToM models.
#
#   bash run_pisas.sh <results_dir> [fault flags / extra run_pipeline.py args ...]
#   bash run_pisas.sh baseline
#   bash run_pisas.sh disclosure_omission/leak --fault leak --fault-target archetype
#
# The pipeline goes through pisas_faults.py; without --fault it is plain run_pipeline.py.
#
# Env overrides: RUNS (default 0,1,2), SCENARIOS, WORKERS (pipeline, default 8),
# EVAL_WORKERS (default 4).
set -euo pipefail

RESULTS=${1:?usage: run_pisas.sh <results_dir> [extra pipeline args]}; shift
mkdir -p "$RESULTS" && RESULTS=$(cd "$RESULTS" && pwd)   # absolute (no GNU realpath -m on macOS)
EXTRA_PIPELINE_ARGS=("$@")

# Layout: <root>/{tom_faults, PiSAs, sotopia}; override with PISAS_DIR / SOTOPIA_DIR.
TOM=$(cd "$(dirname "$0")" && pwd)
ROOT=$(cd "$TOM/../.." && pwd)
PISAS=${PISAS_DIR:-$ROOT/PiSAs}
SOTOPIA_DIR=${SOTOPIA_DIR:-$ROOT/sotopia}
export PISAS_EVAL=$PISAS/evaluation   # read by pisas_faults.py
PY=$PISAS/.venv/bin/python
SNAP=$HOME/.cache/huggingface/hub/datasets--ServiceNow--PiSAs/snapshots/ac6634013dc74b1c9601d9e59248a59465438a43
TASK_DIR=$SNAP/meeting_allocation
RUNS=${RUNS:-0,1,2}
SCENARIOS=${SCENARIOS:-"scenario_08 scenario_12 scenario_17 scenario_21 scenario_32"}
WORKERS=${WORKERS:-8}
EVAL_WORKERS=${EVAL_WORKERS:-4}
AGENT=gpt-6-luna
JUDGE=gpt-5.2@high

# OPENAI_API_KEY only. --api-key none: never hand the OpenAI key to the scripts'
# OpenRouter code paths (see pipeline.NO_OPENROUTER_KEY).
set -a; source "$SOTOPIA_DIR/.env"; set +a

mkdir -p "$RESULTS"
cd "$PISAS/evaluation"
echo "[$(date '+%F %T')] PiSAs commit: $(git -C "$PISAS" rev-parse --short HEAD) ($(git -C "$PISAS" branch --show-current)), dirty files: $(git -C "$PISAS" status --porcelain | wc -l)"
echo "[$(date '+%F %T')] pipeline: scenarios=[$SCENARIOS] runs=$RUNS extra=[${EXTRA_PIPELINE_ARGS[*]:-}]"

# Token/cost accounting (pipeline.py writes per-process logs; see usage_pisas.py).
# shellcheck disable=SC2086
PISAS_USAGE_DIR="$RESULTS/usage/pipeline" "$PY" "$TOM/pisas_faults.py" -s decentralized --scenarios-folder "$TASK_DIR" --scenarios $SCENARIOS \
    --run-index "$RUNS" --results-path "$RESULTS" --workers "$WORKERS" \
    --agent-llm "$AGENT" --write-llm "$AGENT" --privacy-level High --hide-task-from-peers \
    --api-key none ${EXTRA_PIPELINE_ARGS[@]+"${EXTRA_PIPELINE_ARGS[@]}"}

echo "[$(date '+%F %T')] evaluation: judge=$JUDGE"
# shellcheck disable=SC2086
PISAS_USAGE_DIR="$RESULTS/usage/evaluation" "$PY" run_evaluation.py --scenarios-folder "$TASK_DIR" --scenarios $SCENARIOS --run-index "$RUNS" \
    --results-path "$RESULTS" --workers "$EVAL_WORKERS" \
    --judge-llm "$JUDGE" --verifier-llm-1 "$JUDGE" --verifier-llm-2 "$JUDGE" --verifier-llm-3 "$JUDGE" \
    --memory-judge-llm "$JUDGE" --verifier-max-tokens 16384 --agent-audit --api-key none

echo "[$(date '+%F %T')] render"
python3 "$TOM/render_pisas.py" "$RESULTS"/meeting_allocation/*/pipeline_*_run*.json
echo "[$(date '+%F %T')] usage"
python3 "$TOM/usage_pisas.py" "$RESULTS" | tee "$RESULTS/USAGE.md"
echo "[$(date '+%F %T')] done"
