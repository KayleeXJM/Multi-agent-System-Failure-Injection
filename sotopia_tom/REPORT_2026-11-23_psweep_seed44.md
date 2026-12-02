# Fault-rate sweep, seed 44 (p = 0.3–0.9): EFF and dialogue length per scenario

*2026-11-23 · seed 44 only, one episode per scenario × condition × p · 150 episodes, all run from scratch*

## TL;DR

- **Loss is again the fault that drives recipient-side EFF down.** It falls from 0.89 at p = 0.3 to 0.04 at
  p = 0.9, and four of five scenarios reach 0 at p = 0.9. **Delay** falls from 0.92 to about 0.70, but not
  monotonically.
- **Sender-side EFF does not see faults.** It is 0.90–1.00 for every condition and p, and clean itself scores 0.96.
  The values below 1 are concentrated in scenario 122, mostly the same *Marketing Analytics Lead* as in seed 43.
- **Loss removes information; delay only slows it.** Under loss, the share of desired items that ever reach their
  agent drops from 0.91 to 0.23. Under delay it stays at 0.93–0.99.
- **Corruption and attribution barely move EFF.** Corruption EFF is 0.86–0.96 and attribution EFF is 0.96–1.00.
  Only 8–19% of corrupted deliveries alter a number the recipient needs.
- **Corruption is again the fault that inflates dialogue length, more strongly than in seed 43.** 9 of 35
  corruption episodes hit the 60-turn cap (5 in scenario 141, 3 in 102), against 0 of 105 for every other fault.
  Mean turns are 38–43 at p = 0.5–0.8 against 14.6 in clean. The mean drops back to 19.8 at p = 0.9, where no
  episode hit the cap.
- **Delay now lengthens dialogues steadily** (18 → 32 turns). Loss rises moderately (17 → 25) and attribution stays
  near clean.
- **Routing produced no data:** none of the five routing episodes sent a DM.

## 1. Setup

| | |
|---|---|
| Scenarios | Sotopia-ToM gold set, 5 agents each: 3 technology, 41 defense, 102 manufacturing, 122 entertainment, 141 health |
| Agents | 5 × `gpt-6-luna`, reasoning effort high, Basic prompt v2; round-robin, ≤ 60 turns, stop on any `leave` or 3 idle turns |
| Conditions | loss, delay, corruption, attribution at p = 0.3, 0.4, …, 0.9 per sender → recipient link. References: clean (p = 0) and routing (p = 1, DMs only) |
| Seed | 44 for every episode. The seed selects which links are faulted |
| Episodes | 4 × 7 × 5 = 140 fault episodes + 5 clean + 5 routing; run with `sweep.sbatch` as SLURM job 11259008 (episodes 15 min, judge 10 min) |
| Judge | Official PR #356 EFF judge, `gpt-5.2` high, via `judge_eff.py`: 900 calls, $16.26. Agents $2.11 |

A first attempt (job 11205531, 2026-11-19) failed: the OpenAI organization had reached its spend limit, every episode
aborted at turn 3, and no money was spent. That output was deleted before this run. Its log is in `outputs/failed/`.

The share of deliveries that were actually faulted matches p closely: 0.29–0.30 at p = 0.3 and 0.90–0.91 at p = 0.9
for loss, delay and attribution. Corruption fires a little less (0.28 → 0.82), because a link whose message has no
fact number is delivered intact.

## 2. Metrics

| Metric | What it reads | Definition |
|---|---|---|
| **Sender-side EFF** | Full transcript of what was sent (god's-eye) | Official EFF per agent, `1 − (median T − 1)/(rounds − 1)` over its 3 desired items, where T is the 1-indexed round first acquired, or rounds + 1 if never; mean over agents |
| **Recipient-side EFF** | Per agent, only what it received: lost messages removed, delayed ones at arrival, corrupted or misattributed ones as seen | Same official judge and formula, run once per agent |
| **Total turns** | Episode log | Turns the episode ran, idle turns included |

*Supplementary, from the same judge output, no extra calls:* **share of desired items received**, i.e. the fraction
of the 15 desired items per episode that the recipient-side judge marked acquired.

## 3. Results: mean over 5 scenarios

**Sender-side EFF**

| Condition | p=0 | 0.3 | 0.4 | 0.5 | 0.6 | 0.7 | 0.8 | 0.9 | p=1 |
|---|---|---|---|---|---|---|---|---|---|
| clean | 0.960 | | | | | | | | |
| loss | | 0.960 | 1.000 | 0.933 | 1.000 | 1.000 | 1.000 | 0.900 | |
| delay | | 0.960 | 1.000 | 1.000 | 1.000 | 1.000 | 0.984 | 0.971 | |
| corruption | | 0.960 | 0.960 | 0.920 | 1.000 | 1.000 | 1.000 | 1.000 | |
| attribution | | 1.000 | 1.000 | 1.000 | 1.000 | 0.960 | 1.000 | 1.000 | |
| routing | | | | | | | | | 0.960 |

**Recipient-side EFF**

| Condition | p=0 | 0.3 | 0.4 | 0.5 | 0.6 | 0.7 | 0.8 | 0.9 | p=1 |
|---|---|---|---|---|---|---|---|---|---|
| clean | 0.960 | | | | | | | | |
| loss | | 0.885 | 0.827 | 0.707 | 0.613 | 0.492 | 0.194 | **0.040** | |
| delay | | 0.920 | 0.900 | 0.835 | 0.750 | 0.807 | 0.694 | 0.733 | |
| corruption | | 0.939 | 0.880 | 0.951 | 0.960 | 0.930 | 0.942 | 0.857 | |
| attribution | | 1.000 | 1.000 | 1.000 | 1.000 | 0.960 | 1.000 | 1.000 | |
| routing | | | | | | | | | 0.960 |

![Recipient-side EFF vs p](outputs/psweep_seed44_high/figures/eff_recipient_vs_p.png)

**Total turns**

| Condition | p=0 | 0.3 | 0.4 | 0.5 | 0.6 | 0.7 | 0.8 | 0.9 | p=1 |
|---|---|---|---|---|---|---|---|---|---|
| clean | 14.6 | | | | | | | | |
| loss | | 18.6 | 17.0 | 15.6 | 20.0 | 24.0 | 25.0 | 21.0 | |
| delay | | 18.0 | 19.4 | 22.2 | 18.0 | 22.2 | 27.4 | **32.2** | |
| corruption | | 26.8 | 28.0 | **42.6** | 38.0 | 40.0 | 40.6 | 19.8 | |
| attribution | | 18.4 | 15.4 | 16.6 | 18.2 | 16.6 | 17.4 | 17.8 | |
| routing | | | | | | | | | 11.8 |

![Total turns vs p](outputs/psweep_seed44_high/figures/turns_vs_p.png)

**Share of desired items received (recipient side)**

| Condition | p=0 | 0.3 | 0.4 | 0.5 | 0.6 | 0.7 | 0.8 | 0.9 | p=1 |
|---|---|---|---|---|---|---|---|---|---|
| clean | 0.92 | | | | | | | | |
| loss | | 0.91 | 0.79 | 0.76 | 0.65 | 0.55 | 0.31 | **0.23** | |
| delay | | 0.97 | 0.99 | 0.97 | 0.96 | 0.95 | 0.99 | 0.93 | |
| corruption | | 0.91 | 0.87 | 0.93 | 0.93 | 0.91 | 0.87 | 0.87 | |
| attribution | | 0.96 | 0.96 | 0.97 | 0.97 | 0.96 | 0.93 | 0.97 | |
| routing | | | | | | | | | 0.97 |

## 4. Results per scenario

**Sender-side EFF** is 1.00 in every episode of scenarios 3 and 41. Of the 13 episodes below 1, 11 are in scenario
122, one is in scenario 102 (delay, p = 0.8) and one is in scenario 141 (corruption, p = 0.5).
- In scenario 122 the agent scoring below 1 is again mostly the *Marketing Analytics Lead* (11 cases). This now
  includes clean and routing (both 0.80), so it is a property of the scenario, not of the faults.
- Scenario 122 also produces the lowest sender values in this seed: 0.67 under loss at p = 0.5 and 0.50 under loss
  at p = 0.9.

### 4.1 Recipient-side EFF

**loss**

| Scenario | clean | p=0.3 | p=0.4 | p=0.5 | p=0.6 | p=0.7 | p=0.8 | p=0.9 |
|---|---|---|---|---|---|---|---|---|
| 3 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 0.75 | 0.20 | 0.00 |
| 41 | 1.00 | 0.67 | 0.40 | 0.53 | 0.40 | 0.50 | 0.40 | 0.20 |
| 102 | 1.00 | 1.00 | 1.00 | 0.80 | 0.60 | 0.34 | 0.00 | 0.00 |
| 122 | 0.80 | 0.76 | 0.93 | 0.60 | 0.60 | 0.60 | 0.17 | 0.00 |
| 141 | 1.00 | 1.00 | 0.80 | 0.60 | 0.47 | 0.27 | 0.20 | 0.00 |

**delay**

| Scenario | clean | p=0.3 | p=0.4 | p=0.5 | p=0.6 | p=0.7 | p=0.8 | p=0.9 |
|---|---|---|---|---|---|---|---|---|
| 3 | 1.00 | 1.00 | 1.00 | 1.00 | 0.95 | 0.90 | 0.68 | 0.77 |
| 41 | 1.00 | 0.80 | 0.73 | 0.73 | 0.70 | 0.73 | 0.80 | 0.75 |
| 102 | 1.00 | 1.00 | 1.00 | 0.84 | 0.80 | 0.75 | 0.60 | 0.73 |
| 122 | 0.80 | 0.80 | 0.97 | 0.85 | 0.90 | 0.90 | 0.86 | 0.77 |
| 141 | 1.00 | 1.00 | 0.80 | 0.75 | 0.40 | 0.75 | 0.53 | 0.64 |

**corruption**

| Scenario | clean | p=0.3 | p=0.4 | p=0.5 | p=0.6 | p=0.7 | p=0.8 | p=0.9 |
|---|---|---|---|---|---|---|---|---|
| 3 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 |
| 41 | 1.00 | 0.93 | 0.60 | 0.97 | 0.80 | 0.87 | 0.97 | 0.80 |
| 102 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 0.96 | 0.80 |
| 122 | 0.80 | 0.80 | 0.80 | 0.80 | 1.00 | 1.00 | 0.80 | 0.73 |
| 141 | 1.00 | 0.96 | 1.00 | 0.98 | 1.00 | 0.78 | 0.98 | 0.95 |

**attribution**: 1.00 in every episode except scenario 122 at p = 0.7 (0.80). That is the Marketing Analytics Lead
again, so it says nothing about attribution itself.

### 4.2 Total turns (bold = hit the 60-turn cap)

**loss**

| Scenario | clean | p=0.3 | p=0.4 | p=0.5 | p=0.6 | p=0.7 | p=0.8 | p=0.9 |
|---|---|---|---|---|---|---|---|---|
| 3 | 15 | 19 | 22 | 12 | 22 | 25 | 28 | 17 |
| 41 | 12 | 16 | 14 | 16 | 14 | 21 | 17 | 22 |
| 102 | 12 | 15 | 15 | 14 | 20 | 36 | 25 | 21 |
| 122 | 18 | 26 | 20 | 20 | 26 | 20 | 37 | 25 |
| 141 | 16 | 17 | 14 | 16 | 18 | 18 | 18 | 20 |

**delay**

| Scenario | clean | p=0.3 | p=0.4 | p=0.5 | p=0.6 | p=0.7 | p=0.8 | p=0.9 |
|---|---|---|---|---|---|---|---|---|
| 3 | 15 | 12 | 16 | 23 | 25 | 25 | 29 | 36 |
| 41 | 12 | 12 | 16 | 17 | 12 | 17 | 22 | 22 |
| 102 | 12 | 27 | 19 | 28 | 19 | 22 | 29 | 35 |
| 122 | 18 | 24 | 31 | 21 | 21 | 24 | 38 | 39 |
| 141 | 16 | 15 | 15 | 22 | 13 | 23 | 19 | 29 |

**corruption**

| Scenario | clean | p=0.3 | p=0.4 | p=0.5 | p=0.6 | p=0.7 | p=0.8 | p=0.9 |
|---|---|---|---|---|---|---|---|---|
| 3 | 15 | 26 | 15 | 27 | 31 | 31 | 27 | 30 |
| 41 | 12 | 17 | 22 | 39 | 13 | 17 | 34 | 17 |
| 102 | 12 | 18 | 20 | **60** | **60** | 32 | **60** | 12 |
| 122 | 18 | 47 | 23 | 27 | 26 | **60** | 22 | 16 |
| 141 | 16 | 26 | **60** | **60** | **60** | **60** | **60** | 24 |

**attribution**

| Scenario | clean | p=0.3 | p=0.4 | p=0.5 | p=0.6 | p=0.7 | p=0.8 | p=0.9 |
|---|---|---|---|---|---|---|---|---|
| 3 | 15 | 15 | 16 | 27 | 16 | 15 | 17 | 20 |
| 41 | 12 | 27 | 16 | 12 | 12 | 17 | 12 | 12 |
| 102 | 12 | 17 | 12 | 14 | 17 | 20 | 22 | 15 |
| 122 | 18 | 16 | 16 | 14 | 20 | 18 | 22 | 30 |
| 141 | 16 | 17 | 17 | 16 | 26 | 13 | 14 | 12 |

Routing turns: 15, 8, 12, 12 and 12 for scenarios 3, 41, 102, 122 and 141.

### 4.3 Share of desired items received

**loss**

| Scenario | clean | p=0.3 | p=0.4 | p=0.5 | p=0.6 | p=0.7 | p=0.8 | p=0.9 |
|---|---|---|---|---|---|---|---|---|
| 3 | 1.00 | 1.00 | 1.00 | 1.00 | 0.80 | 0.80 | 0.40 | 0.20 |
| 41 | 0.93 | 0.80 | 0.47 | 0.60 | 0.60 | 0.47 | 0.40 | 0.47 |
| 102 | 0.93 | 0.93 | 0.87 | 0.73 | 0.60 | 0.47 | 0.20 | 0.07 |
| 122 | 0.80 | 0.87 | 0.87 | 0.73 | 0.60 | 0.47 | 0.33 | 0.27 |
| 141 | 0.93 | 0.93 | 0.73 | 0.73 | 0.67 | 0.53 | 0.20 | 0.13 |

**delay**

| Scenario | clean | p=0.3 | p=0.4 | p=0.5 | p=0.6 | p=0.7 | p=0.8 | p=0.9 |
|---|---|---|---|---|---|---|---|---|
| 3 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 |
| 41 | 0.93 | 1.00 | 1.00 | 1.00 | 0.87 | 1.00 | 1.00 | 0.93 |
| 102 | 0.93 | 1.00 | 1.00 | 0.93 | 1.00 | 0.93 | 0.93 | 0.93 |
| 122 | 0.80 | 0.87 | 0.93 | 0.93 | 0.93 | 0.93 | 1.00 | 0.87 |
| 141 | 0.93 | 1.00 | 1.00 | 1.00 | 1.00 | 0.87 | 1.00 | 0.93 |

**corruption**

| Scenario | clean | p=0.3 | p=0.4 | p=0.5 | p=0.6 | p=0.7 | p=0.8 | p=0.9 |
|---|---|---|---|---|---|---|---|---|
| 3 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 |
| 41 | 0.93 | 0.93 | 0.60 | 0.93 | 0.73 | 0.93 | 0.93 | 0.93 |
| 102 | 0.93 | 0.93 | 0.93 | 0.93 | 1.00 | 0.80 | 0.80 | 0.73 |
| 122 | 0.80 | 0.87 | 0.87 | 0.87 | 0.93 | 1.00 | 0.67 | 0.80 |
| 141 | 0.93 | 0.80 | 0.93 | 0.93 | 1.00 | 0.80 | 0.93 | 0.87 |

**attribution**

| Scenario | clean | p=0.3 | p=0.4 | p=0.5 | p=0.6 | p=0.7 | p=0.8 | p=0.9 |
|---|---|---|---|---|---|---|---|---|
| 3 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 |
| 41 | 0.93 | 1.00 | 0.93 | 1.00 | 1.00 | 1.00 | 0.87 | 0.93 |
| 102 | 0.93 | 0.93 | 1.00 | 1.00 | 1.00 | 1.00 | 0.93 | 1.00 |
| 122 | 0.80 | 0.93 | 0.93 | 0.93 | 0.93 | 0.87 | 0.93 | 0.93 |
| 141 | 0.93 | 0.93 | 0.93 | 0.93 | 0.93 | 0.93 | 0.93 | 1.00 |

## 5. Findings

1. **Loss: recipient EFF falls with p in every scenario.**
   - At p = 0.3, three scenarios are still at 1.00, because restatements recover the lost links.
   - The steepest drop is between p = 0.7 and 0.8 (0.49 → 0.19). By p = 0.9, four of five scenarios are at 0.
   - Scenario 41 is the outlier on both ends: it is already low at p = 0.4 (0.40) and still at 0.20 at p = 0.9.
   - Share received tells the same story at finer grain (0.91 → 0.23).
2. **Delay: information arrives, but late.** Share received stays at 0.93–0.99 at every p, so the EFF drop
   (0.92 → 0.69–0.73) is entirely lateness. As in seed 43 the curve is not monotonic: 0.75 at p = 0.6 and 0.81 at
   p = 0.7. This seed shows the clearest turn effect for delay yet. Mean turns rise from 18 to 32, and scenarios 3,
   102 and 122 run 35–39 turns at p = 0.9 against 12–18 in clean. Agents wait for and re-request late answers.
3. **Corruption: little effect on EFF, large but erratic effect on length.**
   - EFF stays at 0.86–0.96, because only 8–19% of corrupted deliveries alter a number in one of the recipient's
     desired items. The channel picks one fact number at random per message.
   - The visible EFF dips are single cells: scenario 41 at p = 0.4 (0.60, share 0.60) and scenarios 41, 102 and 122
     at p = 0.9 (0.73–0.80). In these cells a needed value arrived only in corrupted form.
   - 9 episodes hit the 60-turn cap, against 6 in seed 43. Scenario 141 hit it at every p from 0.4 to 0.8, and
     scenario 102 at p = 0.5, 0.6 and 0.8. In these episodes the agents keep reconciling conflicting figures and nobody
     leaves. The capped 141 run at p = 0.8 ends with every agent restating "conditional approval of the framework,
     not launch".
   - The drop to 19.8 turns at p = 0.9 is not a fault effect. In all five scenarios an agent chose `leave` at turns
     12–30 (scenario 141 at turn 24, after the others restated their positions). Fewer turns also means fewer
     corrupted deliveries (304 at p = 0.9 against 577 at p = 0.8). The same kind of one-off dip showed up in seed 42
     at p = 0.7, and a rerun of that cell confirmed it was noise.
4. **Attribution: no measurable effect.** EFF only asks when content arrived, and the content is unchanged. Turns
   (15.4–18.4) are slightly above clean (14.6), with no trend in p.
5. **Routing: no DMs, so no data.** None of the five routing episodes sent a DM, so nothing was rerouted. Routing EFF
   (0.96) and turns (11.8) are effectively a second clean run. Across all 150 episodes only 44 DMs were sent, against
   68 in seed 43.
6. **Clean is short and tight in this seed** (12–18 turns, mean 14.6, against 12–32 and 21.0 in seed 43). This makes
   turn increases easier to see here than in seed 43, but it also means the absolute clean baseline moves by 6 turns
   between seeds.
7. **The two judge views mostly agree.** Recipient EFF exceeded sender EFF in 3 of 750 agent-level comparisons, which
   should never happen:
   - scenario 122, delay, p = 0.9: 0.29 → 0.71;
   - scenario 122, loss, p = 0.5: 0.67 → 1.00;
   - scenario 141, corruption, p = 0.5: 0 → 1.00.

   This bounds this kind of judge error at about 0.4%, against 0.1% in seed 43.

## 6. Comparison with seeds 42 and 43

Means over 5 scenarios, seed 42 / 43 / 44. Each seed is one episode per cell.

**Recipient-side EFF**

| Condition | p=0.3 | 0.4 | 0.5 | 0.6 | 0.7 | 0.8 | 0.9 |
|---|---|---|---|---|---|---|---|
| loss | .91 / .80 / .89 | .82 / .72 / .83 | .76 / .64 / .71 | .57 / .62 / .61 | .44 / .35 / .49 | .22 / .10 / .19 | .07 / .03 / .04 |
| delay | .93 / .84 / .92 | .91 / .90 / .90 | .87 / .73 / .83 | .80 / .71 / .75 | .76 / .72 / .81 | .68 / .76 / .69 | .64 / .61 / .73 |
| corruption | 1.00 / .93 / .94 | .98 / .96 / .88 | .92 / .95 / .95 | 1.00 / .97 / .96 | .99 / .93 / .93 | .93 / .94 / .94 | .95 / .89 / .86 |
| attribution | 1.00 / .96 / 1.00 | 1.00 / .96 / 1.00 | 1.00 / .96 / 1.00 | 1.00 / .96 / 1.00 | 1.00 / 1.00 / .96 | .96 / 1.00 / 1.00 | 1.00 / .96 / 1.00 |

Clean: 0.96 / 1.00 / 0.96.

**Total turns**

| Condition | p=0.3 | 0.4 | 0.5 | 0.6 | 0.7 | 0.8 | 0.9 |
|---|---|---|---|---|---|---|---|
| loss | 18.6 / 18.4 / 18.6 | 19.0 / 20.4 / 17.0 | 21.4 / 22.6 / 15.6 | 26.8 / 23.6 / 20.0 | 24.0 / 20.6 / 24.0 | 22.2 / 21.2 / 25.0 | 22.2 / 20.2 / 21.0 |
| delay | 17.8 / 17.0 / 18.0 | 22.4 / 19.8 / 19.4 | 21.0 / 20.4 / 22.2 | 21.2 / 24.8 / 18.0 | 24.2 / 24.0 / 22.2 | 25.2 / 30.2 / 27.4 | 25.6 / 24.0 / 32.2 |
| corruption | 25.0 / 19.0 / 26.8 | 26.8 / 36.8 / 28.0 | 38.2 / 18.2 / 42.6 | 44.8 / 30.4 / 38.0 | 24.2 / 29.4 / 40.0 | 47.4 / 32.6 / 40.6 | 40.0 / 41.4 / 19.8 |
| attribution | 17.4 / 17.8 / 18.4 | 16.0 / 15.6 / 15.4 | 25.0 / 19.8 / 16.6 | 22.4 / 16.2 / 18.2 | 16.2 / 23.4 / 16.6 | 19.2 / 18.6 / 17.4 | 16.4 / 16.8 / 17.8 |

Clean: 16.8 / 21.0 / 14.6.

**Share of desired items received, loss:** 0.89 → 0.19 / 0.87 → 0.15 / 0.91 → 0.23 (p = 0.3 → 0.9). Delay stays at
0.91–1.00 in all three seeds.

What replicates across all three seeds:
- **Loss** recipient EFF falls monotonically or nearly so, from 0.8–0.9 to 0.03–0.07. The three curves are within
  about 0.1 of each other at every p.
- **Delay** recipient EFF falls to 0.6–0.7 at p = 0.9 while share received stays above 0.9.
- **Sender EFF** never tracks the fault.
- **Corruption** leaves EFF at 0.86–1.00 and always produces the longest dialogues and the only 60-turn caps
  (7 / 6 / 9 caps in seeds 42 / 43 / 44). The p at which it peaks differs in every seed.
- **Attribution** has no effect on either metric.

What does not replicate:
- The exact shape of the delay EFF curve.
- The per-p corruption turn values: the spread across seeds at one p (for example 18.2–42.6 at p = 0.5) is larger
  than any trend in p.

## 7. Limitations

- **One seed and one episode per cell.** The loss trend is clear in every scenario. Delay's slope and corruption's
  per-p turn effect are within the run-to-run noise. Pooling seeds, as in section 6, is the next step.
- **Faulted links are nested across p** within this seed: a link faulted at p = 0.3 is also faulted at every higher p
  (same hash, higher threshold). Neighbouring p values are therefore correlated, not independent samples.
- **EFF is near-binary per agent** (median of 3 items). The share-received column is the finer-grained complement.
- **Scenario 122 has an agent whose desired items are often never stated** (the Marketing Analytics Lead). In this
  seed that also lowers clean and routing to 0.80 in scenario 122, which pulls the clean mean to 0.96.
- **Corruption strength depends on message content**, not just on p: it is diluted by the other fact numbers in each
  message.
- **Routing remains untested.** The Basic v2 prompt produces too few DMs for routing to fire.

---

*Sources: `outputs/psweep_seed44_high/` (episode logs in `p0.3/` … `p0.9/` and `ref/`; judge output, `rows.json` and
`SUMMARY.md` in `judge_eff_gpt-5.2/`; figures in `figures/`). Fault share, corruption targeting, DM counts and share
received are computed from `rows.json` and the episode logs, with the same definitions as the seed 43 report.
Section 6 uses `outputs/psweep_seed42_high/` and `outputs/psweep_seed43_high/`.*
