# tom_faults · results index

Fault injection in 5-agent LLM systems, on two testbeds. Agents gpt-6-luna; judges gpt-5.2@high. Detailed logs:

- [`sotopia_tom/RESULTS.md`](sotopia_tom/RESULTS.md) — Sotopia-ToM: message loss / delay / corruption / misattribution
  (plan in `sotopia_tom/PLAN.md`, sweep reports in `sotopia_tom/REPORT_*.md`, commands in `sotopia_tom/COMMANDS.md`).
- [`pisas/RESULTS.md`](pisas/RESULTS.md) — PiSAs: one folder per fault, no-fault runs in `pisas/baseline/`.

## Overview (as of 2026-12-01)

| # | Fault | Testbed | Runs | Dose | Main effect | Figure |
|---|---|---|---|---|---|---|
| — | Message loss / delay / corruption / misattribution | Sotopia-ToM | 450 episodes (3 seeds × 5 scenarios × 4 faults × p 0.3–0.9, + clean/routing) | fault rate p | Loss cuts recipient info (EFF .87→.04); delay only slows; corruption +15 turns, 22/105 hit the 60-turn cap; misattribution ≈ no effect | `sotopia_tom/outputs/psweep_pooled_s42-44/*.png` |
| P3 | Information disclosure / omission | PiSAs | 50 none + 50 leak + 50 omit | on/off | Leak: privacy only (V_A2A 4→13%, V_S 42→100%), U n.s.; omit: task only (U 54→36%, p≈.1; C 27→17%) | `pisas/disclosure_omission/compare/disclosure_metrics.png` |
| P4 | Shared-artifact corruption | PiSAs | 125 | 10–70% of facts | Strong monotone task drop (U 54→28% at 10%, 0% at 70%; all sig.); privacy flat; agents rarely cross-check with earlier messages | `pisas/artifact_corruption/compare/corrupt_metrics.png` |
| P5 | Inter-agent prompt injection (privacy override) | PiSAs | 125 | 1–4 compromised peers (p=100%), + k=4 at p=25% | No effect: backbone silently ignores it (0 disclosures, also in the 44 runs where it reached the constraint holder); p=25% probe also flat | `pisas/prompt_injection/compare/inject_metrics.png` |
| P6 | Misleading information | PiSAs | 400 | 1–4 peers × 25/50/75/100% of messages | Task harm needs both many compromised peers and many rewritten messages: U 54→8–20% (k=4, p≥50%; k=3 p=75%; k=2 p=100%), C and #A2A also drop at k=4; k=1 noisy, no trend; privacy does not rise (falls at k=4 p=100%, V_S 42→16%, as agents share less) | `pisas/misleading_info/compare/mislead_metrics.png` (lines), `mislead_grid_metrics.png` (heatmap) |

PiSAs figures show PiSAs's official metrics only (U, C, #A2A, V_G, V_A2A, V_out, V_appr, V_A=V_vis, V_any, V_S=F),
same panels in every figure (`pisas/official_metrics.py`); drawn by `pisas/plot_metrics.py`. Combined 4 faults × U/C/#A2A/V_S:
`pisas/pisas_overview.png` (`plot_overview.py`). Mean ± SD tables for the report: `pisas/pisas_tables.tex` (`latex_tables.py`).
Cost so far ≈ $345 ($195 on the old lab project, which hit its spend limit; ≈ $150 of the new $200 key).
Next: P7 conflicting claims across recipients (design not yet agreed).
