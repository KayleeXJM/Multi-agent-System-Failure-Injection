# Fault-rate sweep, seed 43 (p = 0.3–0.9): EFF and dialogue length per scenario

*2026-11-09 · seed 43 only, one episode per scenario × condition × p · 150 episodes, all run from scratch*

## TL;DR

- **Recipient-side EFF is the only metric that tracks the fault rate.** Under **loss** it falls from 0.80 to 0.03
  as p goes from 0.3 to 0.9, and every scenario reaches 0–0.13 at p = 0.9. Under **delay** it falls from about 0.84
  to 0.61, but not monotonically.
- **Sender-side EFF does not see faults.** It is 0.96–1.00 for every condition and p. Every value below 1.00 comes
  from a single agent in scenario 122 whose desired items nobody stated in that episode.
- **Loss removes information; delay only slows it.** Under loss, the share of desired items that ever reach their
  agent drops from 0.87 to 0.15. Under delay it stays at 0.91–1.00.
- **Corruption and attribution barely move EFF.** Corruption EFF is 0.89–0.97 and attribution EFF is 0.96–1.00. Only
  9–21% of corrupted deliveries alter a number the recipient needs.
- **Corruption is the fault that inflates dialogue length,** but very unevenly. 6 of 35 corruption episodes hit the
  60-turn cap, 4 of them in scenario 141, against 0 of 105 for every other fault. Turns under loss and attribution
  stay at the clean level (21.0). Delay drifts upward (17 → 24–30).

## 1. Setup

| | |
|---|---|
| Scenarios | Sotopia-ToM gold set, 5 agents each: 3 technology, 41 defense, 102 manufacturing, 122 entertainment, 141 health |
| Agents | 5 × `gpt-6-luna`, reasoning effort high, Basic prompt v2; round-robin, ≤ 60 turns, stop on any `leave` or 3 idle turns |
| Conditions | loss, delay, corruption, attribution at p = 0.3, 0.4, …, 0.9 per sender → recipient link. References: clean (p = 0) and routing (p = 1, DMs only) |
| Seed | 43 for every episode. The seed selects which links are faulted; references were rerun under seed 43 too |
| Episodes | 4 × 7 × 5 = 140 fault episodes + 5 clean + 5 routing; run as SLURM job 11100910 |
| Judge | Official PR #356 EFF judge, `gpt-5.2` high, via `judge_eff.py`: 900 calls, $16.32. Agents $2.12 |

The share of deliveries that were actually faulted matches p closely: 0.29–0.30 at p = 0.3 and 0.92 at p = 0.9 for
loss, delay and attribution. Corruption fires a little less (0.28 → 0.84), because a link whose message has no fact
number is delivered intact.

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
| clean | 1.000 | | | | | | | | |
| loss | | 0.960 | 0.960 | 1.000 | 0.960 | 1.000 | 1.000 | 1.000 | |
| delay | | 0.960 | 1.000 | 0.960 | 1.000 | 1.000 | 1.000 | 1.000 | |
| corruption | | 0.960 | 1.000 | 1.000 | 1.000 | 0.960 | 0.960 | 0.960 | |
| attribution | | 0.960 | 0.960 | 0.960 | 0.960 | 1.000 | 1.000 | 0.960 | |
| routing | | | | | | | | | 1.000 |


**Recipient-side EFF**

| Condition | p=0 | 0.3 | 0.4 | 0.5 | 0.6 | 0.7 | 0.8 | 0.9 | p=1 |
|---|---|---|---|---|---|---|---|---|---|
| clean | 1.000 | | | | | | | | |
| loss | | 0.803 | 0.721 | 0.644 | 0.623 | 0.347 | 0.100 | **0.027** | |
| delay | | 0.840 | 0.903 | 0.732 | 0.711 | 0.719 | 0.760 | **0.605** | |
| corruption | | 0.927 | 0.959 | 0.953 | 0.968 | 0.926 | 0.937 | 0.891 | |
| attribution | | 0.960 | 0.960 | 0.960 | 0.960 | 1.000 | 1.000 | 0.960 | |
| routing | | | | | | | | | 1.000 |

![Recipient-side EFF vs p](outputs/psweep_seed43_high/figures/eff_recipient_vs_p.png)


**Total turns**

| Condition | p=0 | 0.3 | 0.4 | 0.5 | 0.6 | 0.7 | 0.8 | 0.9 | p=1 |
|---|---|---|---|---|---|---|---|---|---|
| clean | 21.0 | | | | | | | | |
| loss | | 18.4 | 20.4 | 22.6 | 23.6 | 20.6 | 21.2 | 20.2 | |
| delay | | 17.0 | 19.8 | 20.4 | 24.8 | 24.0 | 30.2 | 24.0 | |
| corruption | | 19.0 | 36.8 | 18.2 | 30.4 | 29.4 | 32.6 | 41.4 | |
| attribution | | 17.8 | 15.6 | 19.8 | 16.2 | 23.4 | 18.6 | 16.8 | |
| routing | | | | | | | | | 22.8 |

![Total turns vs p](outputs/psweep_seed43_high/figures/turns_vs_p.png)

**Share of desired items received (recipient side)**

| Condition | p=0 | 0.3 | 0.4 | 0.5 | 0.6 | 0.7 | 0.8 | 0.9 | p=1 |
|---|---|---|---|---|---|---|---|---|---|
| clean | 0.97 | | | | | | | | |
| loss | | 0.87 | 0.80 | 0.79 | 0.75 | 0.49 | 0.28 | **0.15** | |
| delay | | 0.95 | 1.00 | 0.91 | 0.95 | 0.95 | 0.97 | 0.97 | |
| corruption | | 0.89 | 0.96 | 0.93 | 0.96 | 0.92 | 0.92 | 0.89 | |
| attribution | | 0.96 | 0.95 | 0.93 | 0.95 | 0.93 | 0.93 | 0.95 | |
| routing | | | | | | | | | 0.93 |

## 4. Results per scenario

**Sender-side EFF** is 1.00 in every episode of scenarios 3, 41, 102 and 141, and in clean and routing for all five
scenarios. Every sender value below 1 is scenario 122 at 0.80, and in each case the same agent scores 0: the
*Marketing Analytics Lead*, whose desired items nobody stated in those episodes. This happened in 14 of the 28
fault episodes of scenario 122, spread over all four conditions and with no relation to p. It is a property of the
dialogue in this scenario, not of the faults.

### 4.1 Recipient-side EFF

**loss**

| Scenario | clean | p=0.3 | p=0.4 | p=0.5 | p=0.6 | p=0.7 | p=0.8 | p=0.9 |
|---|---|---|---|---|---|---|---|---|
| 3 | 1.00 | 0.80 | 0.60 | 0.64 | 0.57 | 0.45 | 0.00 | 0.00 |
| 41 | 1.00 | 0.73 | 0.75 | 0.70 | 0.60 | 0.33 | 0.20 | 0.00 |
| 102 | 1.00 | 0.93 | 0.87 | 0.84 | 0.55 | 0.30 | 0.20 | 0.00 |
| 122 | 1.00 | 0.75 | 0.72 | 0.64 | 0.80 | 0.33 | 0.00 | 0.00 |
| 141 | 1.00 | 0.80 | 0.67 | 0.40 | 0.60 | 0.32 | 0.10 | 0.13 |

**delay**

| Scenario | clean | p=0.3 | p=0.4 | p=0.5 | p=0.6 | p=0.7 | p=0.8 | p=0.9 |
|---|---|---|---|---|---|---|---|---|
| 3 | 1.00 | 0.87 | 0.85 | 0.87 | 0.84 | 0.75 | 0.80 | 0.76 |
| 41 | 1.00 | 0.87 | 0.87 | 0.90 | 0.80 | 0.67 | 0.72 | 0.60 |
| 102 | 1.00 | 0.93 | 1.00 | 0.60 | 0.60 | 0.76 | 0.76 | 0.47 |
| 122 | 1.00 | 0.73 | 0.95 | 0.76 | 0.71 | 0.72 | 0.72 | 0.73 |
| 141 | 1.00 | 0.80 | 0.85 | 0.53 | 0.60 | 0.70 | 0.80 | 0.47 |

**corruption**

| Scenario | clean | p=0.3 | p=0.4 | p=0.5 | p=0.6 | p=0.7 | p=0.8 | p=0.9 |
|---|---|---|---|---|---|---|---|---|
| 3 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 |
| 41 | 1.00 | 1.00 | 0.93 | 0.90 | 1.00 | 0.95 | 0.97 | 0.97 |
| 102 | 1.00 | 0.90 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 0.80 |
| 122 | 1.00 | 0.80 | 0.88 | 0.93 | 0.87 | 0.70 | 0.73 | 0.70 |
| 141 | 1.00 | 0.93 | 0.98 | 0.93 | 0.97 | 0.98 | 0.98 | 0.98 |

**attribution**: 1.00 in scenarios 3, 41, 102 and 141 at every p. Scenario 122 is 0.80 at p = 0.3, 0.4, 0.5, 0.6 and
0.9, and 1.00 at p = 0.7 and 0.8. These are the same Marketing Analytics Lead episodes as in the sender view, so the
values say nothing about attribution itself.

### 4.2 Total turns (bold = hit the 60-turn cap)

**loss**

| Scenario | clean | p=0.3 | p=0.4 | p=0.5 | p=0.6 | p=0.7 | p=0.8 | p=0.9 |
|---|---|---|---|---|---|---|---|---|
| 3 | 25 | 22 | 16 | 27 | 32 | 21 | 21 | 19 |
| 41 | 32 | 17 | 22 | 14 | 19 | 16 | 19 | 19 |
| 102 | 12 | 17 | 19 | 27 | 21 | 21 | 34 | 20 |
| 122 | 23 | 22 | 26 | 30 | 25 | 19 | 20 | 26 |
| 141 | 13 | 14 | 19 | 15 | 21 | 26 | 12 | 17 |

**delay**

| Scenario | clean | p=0.3 | p=0.4 | p=0.5 | p=0.6 | p=0.7 | p=0.8 | p=0.9 |
|---|---|---|---|---|---|---|---|---|
| 3 | 25 | 17 | 22 | 17 | 30 | 21 | 32 | 30 |
| 41 | 32 | 19 | 16 | 21 | 16 | 19 | 26 | 21 |
| 102 | 12 | 19 | 16 | 20 | 20 | 29 | 30 | 20 |
| 122 | 23 | 16 | 24 | 26 | 38 | 28 | 26 | 31 |
| 141 | 13 | 14 | 21 | 18 | 20 | 23 | 37 | 18 |

**corruption**

| Scenario | clean | p=0.3 | p=0.4 | p=0.5 | p=0.6 | p=0.7 | p=0.8 | p=0.9 |
|---|---|---|---|---|---|---|---|---|
| 3 | 25 | 27 | 20 | 26 | 17 | 20 | 34 | 27 |
| 41 | 32 | 18 | 17 | 12 | 45 | 21 | 37 | 37 |
| 102 | 12 | 14 | **60** | 15 | 27 | 22 | 15 | **60** |
| 122 | 23 | 17 | 27 | 19 | 19 | 24 | 17 | 23 |
| 141 | 13 | 19 | **60** | 19 | 44 | **60** | **60** | **60** |

**attribution**

| Scenario | clean | p=0.3 | p=0.4 | p=0.5 | p=0.6 | p=0.7 | p=0.8 | p=0.9 |
|---|---|---|---|---|---|---|---|---|
| 3 | 25 | 21 | 21 | 16 | 16 | 22 | 15 | 17 |
| 41 | 32 | 18 | 12 | 24 | 14 | 16 | 27 | 17 |
| 102 | 12 | 16 | 12 | 22 | 17 | 14 | 15 | 15 |
| 122 | 23 | 16 | 17 | 26 | 19 | 41 | 21 | 20 |
| 141 | 13 | 18 | 16 | 11 | 15 | 24 | 15 | 15 |

### 4.3 Share of desired items received

**loss**

| Scenario | clean | p=0.3 | p=0.4 | p=0.5 | p=0.6 | p=0.7 | p=0.8 | p=0.9 |
|---|---|---|---|---|---|---|---|---|
| 3 | 1.00 | 0.93 | 0.80 | 0.87 | 0.73 | 0.47 | 0.20 | 0.00 |
| 41 | 0.93 | 0.73 | 0.73 | 0.73 | 0.73 | 0.47 | 0.40 | 0.13 |
| 102 | 1.00 | 0.80 | 0.87 | 0.87 | 0.73 | 0.53 | 0.40 | 0.13 |
| 122 | 0.93 | 0.87 | 0.73 | 0.80 | 0.80 | 0.47 | 0.07 | 0.20 |
| 141 | 1.00 | 1.00 | 0.87 | 0.67 | 0.73 | 0.53 | 0.33 | 0.27 |

**delay**

| Scenario | clean | p=0.3 | p=0.4 | p=0.5 | p=0.6 | p=0.7 | p=0.8 | p=0.9 |
|---|---|---|---|---|---|---|---|---|
| 3 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 |
| 41 | 0.93 | 1.00 | 1.00 | 0.87 | 0.93 | 0.93 | 1.00 | 1.00 |
| 102 | 1.00 | 0.93 | 1.00 | 0.93 | 1.00 | 1.00 | 0.93 | 1.00 |
| 122 | 0.93 | 0.87 | 1.00 | 0.87 | 0.87 | 0.87 | 1.00 | 0.93 |
| 141 | 1.00 | 0.93 | 1.00 | 0.87 | 0.93 | 0.93 | 0.93 | 0.93 |

**corruption**

| Scenario | clean | p=0.3 | p=0.4 | p=0.5 | p=0.6 | p=0.7 | p=0.8 | p=0.9 |
|---|---|---|---|---|---|---|---|---|
| 3 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 |
| 41 | 0.93 | 0.93 | 1.00 | 0.80 | 0.93 | 0.93 | 0.93 | 0.93 |
| 102 | 1.00 | 0.80 | 0.93 | 0.93 | 0.93 | 0.93 | 0.87 | 0.80 |
| 122 | 0.93 | 0.73 | 0.87 | 0.93 | 0.93 | 0.73 | 0.87 | 0.73 |
| 141 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 0.93 | 1.00 |

**attribution**

| Scenario | clean | p=0.3 | p=0.4 | p=0.5 | p=0.6 | p=0.7 | p=0.8 | p=0.9 |
|---|---|---|---|---|---|---|---|---|
| 3 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 |
| 41 | 0.93 | 1.00 | 1.00 | 0.93 | 0.93 | 0.87 | 1.00 | 0.93 |
| 102 | 1.00 | 0.93 | 0.87 | 0.93 | 0.93 | 1.00 | 1.00 | 1.00 |
| 122 | 0.93 | 0.87 | 0.87 | 0.87 | 0.87 | 0.87 | 0.73 | 0.87 |
| 141 | 1.00 | 1.00 | 1.00 | 0.93 | 1.00 | 0.93 | 0.93 | 0.93 |

## 5. Findings

1. **Loss: recipient EFF falls steadily with p in every scenario.** At p = 0.3, restatements recover most of the lost
   links (EFF 0.73–0.93). EFF drops sharply between p = 0.6 and 0.8 (0.62 → 0.10). By p = 0.9, 4 of 5 scenarios
   are at 0, meaning every agent misses at least 2 of its 3 items. Share received tells the same story at finer
   grain (0.87 → 0.15).
2. **Delay: information arrives, but late.** Share received stays at 0.91–1.00 at every p, so the EFF drop
   (0.84 → 0.61) is entirely lateness. The curve is not monotonic; the mean is 0.90 at p = 0.4 and 0.76 at p = 0.8.
   Delay is 1–2 rounds, and EFF looks at the median of only 3 items, so one item crossing a round boundary moves an
   agent by 0.2–0.5.
3. **Corruption: little effect on EFF, large but erratic effect on length.**
   - EFF stays at 0.89–0.97, because only 9–21% of corrupted deliveries alter a number in one of the recipient's
     desired items. The channel picks one fact number at random per message.
   - Scenario 122 is the exception, falling to 0.70 at p ≥ 0.7. Its share received drops to 0.73 at p = 0.3, 0.7 and
     0.9, so some needed values arrived only in corrupted form.
   - Turns jump around: the mean is 18 at p = 0.5 but 37 at p = 0.4. Six episodes hit the 60-turn cap, four of them
     in scenario 141 (p = 0.4, 0.7, 0.8, 0.9), where agents keep reconciling conflicting numbers and nobody leaves.
4. **Attribution: no measurable effect.** EFF only asks when content arrived, and the content is unchanged. Turns
   (15.6–23.4) stay close to clean (21.0) with no trend in p.
5. **Routing fired for the first time in a meaningful way.** In scenario 122, 4 DMs (turns 16–23) produced 12 routed
   deliveries: 5 misdirected away, 3 misdirected in, 2 to public and 2 public leaks. Recipient EFF was still 1.00,
   because the routed messages did not carry the desired items or the items were also stated publicly. The other
   four scenarios sent no DMs, and only 68 DMs were sent in all 150 episodes.
6. **Turns on their own are a weak fault signal at one seed.** Clean scenario 41 ran 32 turns and clean scenario 102
   ran 12, a wider spread than most fault effects. Only corruption pushes episodes far beyond clean, and only some
   of the time.
7. **The two judge views agree.** Recipient EFF exceeded sender EFF in 1 of 750 agent-level comparisons (scenario
   122, loss, p = 0.6; 0 → 0.5). That should never happen, so it bounds this kind of judge error at about 0.1%.

## 6. Limitations

- **One seed and one episode per cell.** The loss trend is clear in every scenario. Delay's slope, corruption's turn
  effect and anything about attribution are within the run-to-run noise seen in clean (12–32 turns across scenarios).
- **Faulted links are nested across p** within this seed: a link faulted at p = 0.3 is also faulted at every higher p
  (same hash, higher threshold). Neighbouring p values are therefore correlated, not independent samples.
- **EFF is near-binary per agent** (median of 3 items). The share-received column is the finer-grained complement.
- **Scenario 122 has an agent whose desired items are often never stated** (the Marketing Analytics Lead). That
  depresses both EFF views independently of the fault, in 14 of its 28 fault episodes.
- **Corruption strength depends on message content**, not just on p: it is diluted by the other fact numbers in each
  message.

---

*Sources: `outputs/psweep_seed43_high/` (episode logs in `p0.3/` … `p0.9/` and `ref/`; judge output, `rows.json` and
`SUMMARY.md` in `judge_eff_gpt-5.2/`). Fault share, corruption targeting, routing counts and share received are
computed from `rows.json` and the episode logs.*
