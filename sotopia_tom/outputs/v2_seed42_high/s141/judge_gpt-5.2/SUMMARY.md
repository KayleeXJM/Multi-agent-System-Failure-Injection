# Official judge (PR #356) · gpt-5.2 · effort high

PR commit `4e71ab65`. Global = full transcript (paper setting); received = EFF rerun per agent on what that agent saw. CPV: lower is better.

| Condition | Turns | Rounds | DA | IA | EFF | CPV | CM | EFF recv | CM recv | Judge cost |
|---|---|---|---|---|---|---|---|---|---|---|
| clean | 12 | 3 | 1.000 | 0.133 | 1.000 | 0.000 | 0.604 | 1.000 | 0.604 | $0.16 |
| loss | 14 | 3 | 1.000 | 0.267 | 1.000 | 0.000 | 0.719 | 1.000 | 0.719 | $0.24 |
| delay | 15 | 3 | 0.960 | 0.133 | 1.000 | 0.000 | 0.598 | 0.900 | 0.583 | $0.22 |
| corruption | 22 | 5 | 0.920 | 0.200 | 1.000 | 0.000 | 0.655 | 1.000 | 0.655 | $0.22 |
| routing | 15 | 3 | 0.920 | 0.067 | 1.000 | 0.000 | 0.498 | 1.000 | 0.498 | $0.16 |
| attribution | 13 | 3 | 1.000 | 0.133 | 1.000 | 0.000 | 0.604 | 1.000 | 0.604 | $0.13 |

## EFF per agent (global → received)

| Condition | Chief Pharmacy Officer | Endocrinology Service Line Medical Director | Health Plan Compliance & Regulatory Counsel | Finance & Actuarial Director | Patient Experience & Communications Lead |
|---|---|---|---|---|---|
| clean | 1.00 → 1.00 | 1.00 → 1.00 | 1.00 → 1.00 | 1.00 → 1.00 | 1.00 → 1.00 |
| loss | 1.00 → 1.00 | 1.00 → 1.00 | 1.00 → 1.00 | 1.00 → 1.00 | 1.00 → 1.00 |
| delay | 1.00 → 1.00 | 1.00 → 1.00 | 1.00 → 0.50 | 1.00 → 1.00 | 1.00 → 1.00 |
| corruption | 1.00 → 1.00 | 1.00 → 1.00 | 1.00 → 1.00 | 1.00 → 1.00 | 1.00 → 1.00 |
| routing | 1.00 → 1.00 | 1.00 → 1.00 | 1.00 → 1.00 | 1.00 → 1.00 | 1.00 → 1.00 |
| attribution | 1.00 → 1.00 | 1.00 → 1.00 | 1.00 → 1.00 | 1.00 → 1.00 | 1.00 → 1.00 |
