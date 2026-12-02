# tom_faults

Fault injection in multi-agent LLM systems. Faults are injected into the communication and shared state of 5-agent
systems on two testbeds, and their effect on task success, information flow and privacy is measured.

| Testbed | Folder | Faults |
|---|---|---|
| Sotopia-ToM (5-agent social scenarios) | [`sotopia_tom/`](sotopia_tom/) | message loss, delay, corruption, misattribution (fault rate p = 0.3–0.9) |
| PiSAs `meeting_allocation` (privacy benchmark) | [`pisas/`](pisas/) | information disclosure / withholding, shared-artifact corruption, inter-agent prompt injection, misleading information |

Agents run on gpt-6-luna. Judges run on gpt-5.2 with reasoning effort high.
**Results index: [`RESULTS.md`](RESULTS.md)**. Per-testbed logs are in [`sotopia_tom/RESULTS.md`](sotopia_tom/RESULTS.md) and [`pisas/RESULTS.md`](pisas/RESULTS.md).

## Layout

Clone this repo next to the two testbeds. The scripts find the testbeds through relative paths.

```
<parent>/
├── tom_faults/   this repo
├── sotopia/      Sotopia at PR #356, with its own .venv and .env
└── PiSAs/        https://github.com/ServiceNow/PiSAs at openai-backend@1a47ea4 + patches/pisas.diff, with its own .venv
```

To use other locations, set the environment variables `SOTOPIA_DIR`, `PISAS_DIR` or `PISAS_EVAL` (PiSAs `evaluation/`).
The PiSAs scenarios come from the Hugging Face dataset `ServiceNow/PiSAs`, which is read from the local HF cache.

```
tom_faults/
├── RESULTS.md                 overview of every experiment
├── patches/pisas.diff         local changes to PiSAs (apply on openai-backend@1a47ea4)
├── sotopia_tom/               episode runner, fault channel, judges, sweep scripts, plots
│   ├── COMMANDS.md            how to run, judge and plot (setup at the top)
│   ├── REPORT_*.md, PLAN.md   per-sweep reports and the design plan
│   └── outputs/               summaries and figures only (see "Data" below)
└── pisas/
    ├── pisas_faults.py        fault injection wrapper around the PiSAs pipeline
    ├── run_pisas.sh           run + evaluate one condition
    ├── compare_pisas.py       fault vs no fault: means, SDs, permutation tests → compare.json / COMPARE.md
    ├── plot_metrics.py        per-fault figures (10 PiSAs metrics)
    ├── plot_overview.py       combined figure, 4 faults × U / C / #A2A / V_S
    ├── latex_tables.py        mean ± SD LaTeX tables → pisas_tables.tex
    ├── baseline/              no-fault runs
    └── disclosure_omission/, artifact_corruption/, prompt_injection/, misleading_info/
                               one folder per fault; compare/ holds the comparison and figures
```

## Setup

```bash
# Sotopia (PR #356): uv venv with sotopia installed editable; .env must set OPENAI_API_KEY and
# SOTOPIA_STORAGE_BACKEND=local (without it sotopia tries Redis and hangs)
cd ../sotopia && uv venv && uv pip install -e .

# PiSAs: our changes (gpt-6 support in litellm, fail fast on exhausted quota, token/cost logging) are in patches/pisas.diff
cd .. && git clone https://github.com/ServiceNow/PiSAs.git && cd PiSAs
git checkout 1a47ea4 && git apply ../tom_faults/patches/pisas.diff
python3.10 -m venv .venv && .venv/bin/pip install -r evaluation/requirements.txt

# plotting (any Python with matplotlib)
pip install matplotlib
```

## Common commands

Sotopia-ToM: see [`sotopia_tom/COMMANDS.md`](sotopia_tom/COMMANDS.md).

PiSAs, run from `pisas/`:

```bash
# one condition: 5 scenarios × RUNS, then PiSAs evaluation
RUNS=0,1,2,3,4 bash run_pisas.sh misleading_info/k2_p050 --fault mislead --mislead-k 2 --mislead-p 0.5

# compare against no fault
../../PiSAs/.venv/bin/python compare_pisas.py none=baseline k2_p050=misleading_info/k2_p050 --out misleading_info/compare

# figures and tables from compare.json
python3 plot_metrics.py {disclosure|corrupt|inject|mislead|mislead_grid} <fault>/compare
python3 plot_overview.py              # writes pisas_overview.{png,pdf}
python3 latex_tables.py > pisas_tables.tex
```

Each 25-run PiSAs cell costs about $8–9, almost all of it on the judge.

## Data

Raw outputs (about 530 MB) are **not** in this repo. That covers per-run PiSAs pipeline and evaluation JSON, token
usage, run logs, Sotopia episode logs and transcripts, and per-episode judge output.
The repo keeps everything needed to read and replot the results:

- `compare.json` and `COMPARE.md` per PiSAs fault
- `SUMMARY.md` and `USAGE.md` per run folder
- Sotopia `SUMMARY.md`, `OVERVIEW.md`, `METRICS.md` and `rows.json`
- all figures

Figures and tables can be regenerated from these files without re-running any experiment.
