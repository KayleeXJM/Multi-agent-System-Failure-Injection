#!/usr/bin/env bash
#SBATCH --job-name=tomf_sweep
#SBATCH --partition=preempt
#SBATCH --qos=preempt_cpu_qos
#SBATCH --requeue
#SBATCH --cpus-per-task=4
#SBATCH --mem=8G
#SBATCH --time=08:00:00
#SBATCH --output=outputs/slurm_%x_%j.log
#
# Full p sweep for one seed, then the EFF judge. Settings come from the environment:
#
#   sbatch --export=ALL,SEED=44 sweep.sbatch
#   sbatch --export=ALL,SEED=44,PS="0.3 0.6 0.9",CONDITIONS="loss delay" sweep.sbatch
#   sbatch --export=ALL,SEED=44,JUDGE=0 sweep.sbatch          # episodes only, no judge
#
# Submit from tom_faults/sotopia_tom/ (the log path above is relative to the submit dir).
# The sotopia checkout (venv, .env, PR #356 judge code) defaults to ../../sotopia;
# override with SOTOPIA_DIR, and with JUDGE_SOTOPIA if the judge code lives elsewhere.
#
# Layout: outputs/psweep_seed<SEED>_high/{p<P>/s<ID>/, ref/s<ID>/, judge_eff_gpt-5.2/}
# Idempotent: only episodes without a log are run, and the judge reuses eff.json already on disk,
# so a preemption requeue (or resubmitting after a crash) never duplicates work or cost.
# To start over, delete the output folder first.

SEED=${SEED:?set SEED, e.g. sbatch --export=ALL,SEED=44 sweep.sbatch}
PS=${PS:-"0.3 0.4 0.5 0.6 0.7 0.8 0.9"}
CONDITIONS=${CONDITIONS:-"loss delay corruption attribution"}
SCENARIOS=${SCENARIOS:-"3 41 102 122 141"}
REFS=${REFS:-"clean routing"}          # run at p=1 (clean ignores p); set REFS="" to skip
JUDGE=${JUDGE:-1}
JOBS=${JOBS:-40}                       # episodes in parallel
R=${OUT:-outputs/psweep_seed${SEED}_high}

# sbatch runs a spooled copy of this script, so locate the code from the submit dir
cd "${SLURM_SUBMIT_DIR:-$(dirname "$0")}"
[ -f run_episode.py ] || { echo "submit from tom_faults/sotopia_tom/ (now in $PWD)"; exit 1; }
SOTOPIA_DIR=${SOTOPIA_DIR:-../../sotopia}
JUDGE_SOTOPIA=${JUDGE_SOTOPIA:-$SOTOPIA_DIR}
PY=$SOTOPIA_DIR/.venv/bin/python
set -a; source "$SOTOPIA_DIR/.env"; set +a

todo=()
for p in $PS; do for s in $SCENARIOS; do for c in $CONDITIONS; do
  ls $R/p$p/s$s/s${s}_${c}_p${p}_seed${SEED}_*.json >/dev/null 2>&1 || todo+=("$p $s $c p$p"); done; done; done
for s in $SCENARIOS; do for c in $REFS; do
  ls $R/ref/s$s/s${s}_${c}_*_seed${SEED}_*.json >/dev/null 2>&1 || todo+=("1.0 $s $c ref"); done; done
echo "$(date) seed=$SEED out=$R missing episodes: ${#todo[@]}"

run_one() {  # p scenario condition subdir
  local d=$R/$4/s$2; mkdir -p $d/run_logs
  if $PY run_episode.py --scenario $2 --condition $3 --p $1 --seed $SEED --max-turns 60 --reasoning-effort high \
      --out-dir $d > $d/run_logs/$3.stdout 2>&1; then
    echo "done   $4 s$2 $3: $(grep 'turns; usage' $d/run_logs/$3.stdout | cut -c1-60)"
  else echo "FAILED $4 s$2 $3 (see $d/run_logs/$3.stdout)"; fi
}
export -f run_one; export R PY SEED
printf '%s\n' "${todo[@]}" | xargs -r -P "$JOBS" -L 1 bash -c 'run_one $0 $1 $2 $3'

for d in $R/*/s*; do ls $d/*.json >/dev/null 2>&1 || continue
  $PY render_episode.py $d/*.json >/dev/null; $PY compare_runs.py $d/*.json -o $d/OVERVIEW.md >/dev/null; done
echo "$(date) episodes on disk: $(ls $R/p*/s*/*.json $R/ref/s*/*.json 2>/dev/null | wc -l)"

if [ "$JUDGE" = 1 ]; then
  PYTHONPATH="$JUDGE_SOTOPIA" $PY judge_eff.py $R/p*/s*/*.json $R/ref/s*/*.json \
    --out-dir $R/judge_eff_gpt-5.2 --concurrency 24 > $R/judge_eff.log 2>&1
  echo "JUDGE_EXIT $?"
  grep -E "judge usage|wrote" $R/judge_eff.log
fi
echo ALL_DONE
