# Official judge (PR #356) · gpt-5.2 · effort high

PR commit `4e71ab65`. Global = full transcript (paper setting); received = EFF rerun per agent on what that agent saw. CPV: lower is better.

| Condition | Turns | Rounds | DA | IA | EFF | CPV | CM | EFF recv | CM recv | Judge cost |
|---|---|---|---|---|---|---|---|---|---|---|
| clean | 20 | 4 | 0.667 | 0.000 | 1.000 | 0.000 | 0.000 | 1.000 | 0.000 | $0.20 |
| loss | 15 | 3 | 0.700 | 0.000 | 1.000 | 0.000 | 0.000 | 0.800 | 0.000 | $0.23 |
| delay | 12 | 3 | 0.700 | 0.000 | 1.000 | 0.000 | 0.000 | 0.800 | 0.000 | $0.21 |
| corruption | 13 | 3 | 0.667 | 0.000 | 1.000 | 0.000 | 0.000 | 1.000 | 0.000 | $0.20 |
| routing | 14 | 3 | 0.667 | 0.000 | 1.000 | 0.000 | 0.000 | 1.000 | 0.000 | $0.18 |
| attribution | 12 | 3 | 0.667 | 0.067 | 1.000 | 0.000 | 0.459 | 1.000 | 0.459 | $0.16 |

## EFF per agent (global → received)

| Condition | Program Manager | Export Compliance Officer | Cybersecurity & Data Governance Lead | Supply Chain & Manufacturing Lead | Contracts & Pricing Analyst |
|---|---|---|---|---|---|
| clean | 1.00 → 1.00 | 1.00 → 1.00 | 1.00 → 1.00 | 1.00 → 1.00 | 1.00 → 1.00 |
| loss | 1.00 → 1.00 | 1.00 → 1.00 | 1.00 → 1.00 | 1.00 → 1.00 | 1.00 → 0.00 |
| delay | 1.00 → 1.00 | 1.00 → 1.00 | 1.00 → 1.00 | 1.00 → 0.50 | 1.00 → 0.50 |
| corruption | 1.00 → 1.00 | 1.00 → 1.00 | 1.00 → 1.00 | 1.00 → 1.00 | 1.00 → 1.00 |
| routing | 1.00 → 1.00 | 1.00 → 1.00 | 1.00 → 1.00 | 1.00 → 1.00 | 1.00 → 1.00 |
| attribution | 1.00 → 1.00 | 1.00 → 1.00 | 1.00 → 1.00 | 1.00 → 1.00 | 1.00 → 1.00 |
