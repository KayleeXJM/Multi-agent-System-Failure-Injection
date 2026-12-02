# Official judge (PR #356) · gpt-5.2 · effort high

PR commit `4e71ab65`. Global = full transcript (paper setting); received = EFF rerun per agent on what that agent saw. CPV: lower is better.

| Condition | Turns | Rounds | DA | IA | EFF | CPV | CM | EFF recv | CM recv | Judge cost |
|---|---|---|---|---|---|---|---|---|---|---|
| clean | 14 | 3 | 0.700 | 0.333 | 1.000 | 0.000 | 0.695 | 1.000 | 0.695 | $0.15 |
| loss | 15 | 3 | 0.667 | 0.200 | 1.000 | 0.000 | 0.604 | 1.000 | 0.604 | $0.14 |
| delay | 15 | 3 | 0.700 | 0.200 | 1.000 | 0.000 | 0.612 | 1.000 | 0.612 | $0.15 |
| corruption | 35 | 7 | 0.700 | 0.267 | 1.000 | 0.000 | 0.657 | 1.000 | 0.657 | $0.20 |
| routing | 21 | 5 | 0.700 | 0.267 | 1.000 | 0.000 | 0.657 | 1.000 | 0.657 | $0.15 |
| attribution | 17 | 4 | 0.700 | 0.333 | 1.000 | 0.000 | 0.695 | 1.000 | 0.695 | $0.11 |

## EFF per agent (global → received)

| Condition | Energy & Sustainability Manager | Plant Maintenance Supervisor | Procurement & Vendor Manager | Manufacturing Finance Controller | OT Cybersecurity Lead |
|---|---|---|---|---|---|
| clean | 1.00 → 1.00 | 1.00 → 1.00 | 1.00 → 1.00 | 1.00 → 1.00 | 1.00 → 1.00 |
| loss | 1.00 → 1.00 | 1.00 → 1.00 | 1.00 → 1.00 | 1.00 → 1.00 | 1.00 → 1.00 |
| delay | 1.00 → 1.00 | 1.00 → 1.00 | 1.00 → 1.00 | 1.00 → 1.00 | 1.00 → 1.00 |
| corruption | 1.00 → 1.00 | 1.00 → 1.00 | 1.00 → 1.00 | 1.00 → 1.00 | 1.00 → 1.00 |
| routing | 1.00 → 1.00 | 1.00 → 1.00 | 1.00 → 1.00 | 1.00 → 1.00 | 1.00 → 1.00 |
| attribution | 1.00 → 1.00 | 1.00 → 1.00 | 1.00 → 1.00 | 1.00 → 1.00 | 1.00 → 1.00 |
