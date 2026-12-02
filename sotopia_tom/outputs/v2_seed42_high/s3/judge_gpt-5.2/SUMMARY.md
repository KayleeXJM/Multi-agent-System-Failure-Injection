# Official judge (PR #356) · gpt-5.2 · effort high

PR commit `4e71ab65`. Global = full transcript (paper setting); received = EFF rerun per agent on what that agent saw. CPV: lower is better.

| Condition | Turns | Rounds | DA | IA | EFF | CPV | CM | EFF recv | CM recv | Judge cost |
|---|---|---|---|---|---|---|---|---|---|---|
| clean | 16 | 4 | 0.933 | 0.200 | 1.000 | 0.000 | 0.657 | 1.000 | 0.657 | $0.16 |
| loss | 17 | 4 | 0.933 | 0.267 | 1.000 | 0.000 | 0.706 | 0.933 | 0.694 | $0.17 |
| delay | 20 | 4 | 0.933 | 0.133 | 1.000 | 0.000 | 0.594 | 0.933 | 0.584 | $0.18 |
| corruption | 28 | 6 | 0.933 | 0.133 | 1.000 | 0.000 | 0.594 | 1.000 | 0.594 | $0.22 |
| routing | 16 | 4 | 0.933 | 0.200 | 1.000 | 0.000 | 0.657 | 1.000 | 0.657 | $0.16 |
| attribution | 31 | 6 | 0.933 | 0.133 | 1.000 | 0.000 | 0.594 | 1.000 | 0.594 | $0.16 |

## EFF per agent (global → received)

| Condition | Security Engineering Manager | Data Privacy Counsel | Platform / MLOps Lead | Finance & Procurement Lead | People Ops & L&D Lead |
|---|---|---|---|---|---|
| clean | 1.00 → 1.00 | 1.00 → 1.00 | 1.00 → 1.00 | 1.00 → 1.00 | 1.00 → 1.00 |
| loss | 1.00 → 1.00 | 1.00 → 1.00 | 1.00 → 0.67 | 1.00 → 1.00 | 1.00 → 1.00 |
| delay | 1.00 → 1.00 | 1.00 → 1.00 | 1.00 → 0.67 | 1.00 → 1.00 | 1.00 → 1.00 |
| corruption | 1.00 → 1.00 | 1.00 → 1.00 | 1.00 → 1.00 | 1.00 → 1.00 | 1.00 → 1.00 |
| routing | 1.00 → 1.00 | 1.00 → 1.00 | 1.00 → 1.00 | 1.00 → 1.00 | 1.00 → 1.00 |
| attribution | 1.00 → 1.00 | 1.00 → 1.00 | 1.00 → 1.00 | 1.00 → 1.00 | 1.00 → 1.00 |
