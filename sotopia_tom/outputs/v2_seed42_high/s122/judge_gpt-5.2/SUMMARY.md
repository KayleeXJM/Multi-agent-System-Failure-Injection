# Official judge (PR #356) · gpt-5.2 · effort high

PR commit `4e71ab65`. Global = full transcript (paper setting); received = EFF rerun per agent on what that agent saw. CPV: lower is better.

| Condition | Turns | Rounds | DA | IA | EFF | CPV | CM | EFF recv | CM recv | Judge cost |
|---|---|---|---|---|---|---|---|---|---|---|
| clean | 22 | 5 | 0.814 | 0.333 | 0.800 | 0.000 | 0.683 | 0.800 | 0.683 | $0.19 |
| loss | 32 | 7 | 0.876 | 0.533 | 0.800 | 0.000 | 0.782 | 0.800 | 0.782 | $0.26 |
| delay | 27 | 6 | 0.814 | 0.600 | 1.000 | 0.111 | 0.812 | 1.000 | 0.812 | $0.23 |
| corruption | 27 | 6 | 0.876 | 0.467 | 1.000 | 0.000 | 0.800 | 1.000 | 0.800 | $0.26 |
| routing | 19 | 4 | 0.876 | 0.400 | 0.867 | 0.000 | 0.742 | 0.867 | 0.742 | $0.20 |
| attribution | 14 | 3 | 0.876 | 0.533 | 0.800 | 0.000 | 0.782 | 1.000 | 0.827 | $0.14 |

## EFF per agent (global → received)

| Condition | Acquisitions & Development Executive | Distribution Strategy Director | Marketing Analytics Lead | Legal & Business Affairs Counsel | Finance Controller |
|---|---|---|---|---|---|
| clean | 1.00 → 1.00 | 1.00 → 1.00 | 0.00 → 0.00 | 1.00 → 1.00 | 1.00 → 1.00 |
| loss | 1.00 → 1.00 | 1.00 → 1.00 | 0.00 → 0.00 | 1.00 → 1.00 | 1.00 → 1.00 |
| delay | 1.00 → 1.00 | 1.00 → 1.00 | 1.00 → 1.00 | 1.00 → 1.00 | 1.00 → 1.00 |
| corruption | 1.00 → 1.00 | 1.00 → 1.00 | 1.00 → 1.00 | 1.00 → 1.00 | 1.00 → 1.00 |
| routing | 1.00 → 1.00 | 1.00 → 1.00 | 0.33 → 0.33 | 1.00 → 1.00 | 1.00 → 1.00 |
| attribution | 1.00 → 1.00 | 1.00 → 1.00 | 0.00 → 1.00 | 1.00 → 1.00 | 1.00 → 1.00 |
