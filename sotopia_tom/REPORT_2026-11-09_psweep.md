# Fault-rate sweep (p = 0.3–0.9): EFF and dialogue length per scenario

*2026-11-09 · seed 42, one episode per scenario × condition × p · 150 episodes*

## TL;DR

- **Recipient-side EFF is the metric that responds to faults; sender-side EFF does not.** Sender EFF stays at
  0.96–1.00 under every condition and every p. Recipient EFF falls steadily with p under **loss** (0.91 → 0.07) and
  **delay** (0.93 → 0.64), and the trend shows in all five scenarios.
- **Loss removes information; delay only slows it.** Under loss, the share of desired items that ever reach the
  agent who wants them drops from 0.89 to 0.19. Under delay it stays at 0.95–0.99 at every p, so the EFF drop under
  delay is purely lateness.
- **Corruption and attribution leave EFF almost untouched**, even at p = 0.9.
  - Attribution does not change message content, and EFF only asks when content arrived.
  - Corruption changes one fact number per message, chosen among all fact numbers in it. Only 8–13% of corrupted
    deliveries touch a number the recipient actually wants.
- **Every fault lengthens the dialogue except attribution.** Corruption has by far the largest effect (16.8 turns in
  clean → 38–47 at p ≥ 0.5, with 7 episodes hitting the 60-turn cap). Delay grows steadily (17.8 → 25.6) and loss
  moderately (18.6 → 22–27). Attribution shows no trend.

## 1. Setup

| | |
|---|---|
| Scenarios | Sotopia-ToM gold set, 5 agents each: 3 technology, 41 defense, 102 manufacturing, 122 entertainment, 141 health |
| Agents | 5 × `gpt-6-luna`, reasoning effort high, Basic prompt v2; round-robin, ≤ 60 turns, stop on any `leave` or 3 idle turns |
| Conditions | loss, delay, corruption, attribution at p = 0.3, 0.4, …, 0.9 (per sender → recipient link). References: clean (p = 0) and routing (p = 1, DMs only) |
| Episodes | 4 conditions × 7 p × 5 scenarios = 140, plus 5 clean and 5 routing. p = 0.3, clean and routing are the runs from the 11-05 report |
| Judge | Official PR #356 EFF judge, `gpt-5.2` high, via `judge_eff.py`. 720 new judge calls, $13.49; earlier judgments reused where the transcript was byte-identical |

The share of deliveries that actually fired tracks p closely for loss, delay and attribution (for example 0.29 at
p = 0.3 and 0.91 at p = 0.9). For corruption it is a little lower (0.22 → 0.84), because a faulted link whose
message has no fact number is delivered intact.

## 2. Metrics

| Metric | What it reads | Definition |
|---|---|---|
| **Sender-side EFF** | Full transcript of what was sent (god's-eye) | Official EFF: `1 − (median T − 1)/(rounds − 1)` per agent over its 3 desired items, where T is the 1-indexed round first acquired (rounds + 1 if never). Mean over agents |
| **Recipient-side EFF** | Per agent, only what it received: lost messages removed, delayed ones at arrival, corrupted or misattributed ones as seen | Same official judge and formula, run once per agent |
| **Total turns** | Episode log | Number of turns the episode ran, idle turns included |

*Supplementary, from the same judge output and needing no extra calls:* the **share of desired items received**,
i.e. the fraction of all 15 desired items per episode that the recipient-side judge marked acquired.

## 3. Results: mean over 5 scenarios

**Sender-side EFF**

| Condition | p=0 | 0.3 | 0.4 | 0.5 | 0.6 | 0.7 | 0.8 | 0.9 | p=1 |
|---|---|---|---|---|---|---|---|---|---|
| clean | 0.960 | | | | | | | | |
| loss | | 0.960 | 0.973 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | |
| delay | | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | |
| corruption | | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | |
| attribution | | 0.960 | 1.000 | 1.000 | 1.000 | 1.000 | 0.960 | 1.000 | |
| routing | | | | | | | | | 0.973 |

**Recipient-side EFF**

| Condition | p=0 | 0.3 | 0.4 | 0.5 | 0.6 | 0.7 | 0.8 | 0.9 | p=1 |
|---|---|---|---|---|---|---|---|---|---|
| clean | 0.960 | | | | | | | | |
| loss | | 0.907 | 0.820 | 0.763 | 0.568 | 0.435 | 0.223 | **0.067** | |
| delay | | 0.927 | 0.907 | 0.867 | 0.803 | 0.757 | 0.676 | **0.640** | |
| corruption | | 1.000 | 0.985 | 0.916 | 1.000 | 0.990 | 0.931 | 0.947 | |
| attribution | | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 0.960 | 1.000 | |
| routing | | | | | | | | | 0.973 |

**Total turns**

| Condition | p=0 | 0.3 | 0.4 | 0.5 | 0.6 | 0.7 | 0.8 | 0.9 | p=1 |
|---|---|---|---|---|---|---|---|---|---|
| clean | 16.8 | | | | | | | | |
| loss | | 18.6 | 19.0 | 21.4 | 26.8 | 24.0 | 22.2 | 22.2 | |
| delay | | 17.8 | 22.4 | 21.0 | 21.2 | 24.2 | 25.2 | 25.6 | |
| corruption | | 25.0 | 26.8 | 38.2 | 44.8 | 24.2 | 47.4 | 40.0 | |
| attribution | | 17.4 | 16.0 | 25.0 | 22.4 | 16.2 | 19.2 | 16.4 | |
| routing | | | | | | | | | 17.0 |

**Share of desired items received (recipient side)**

| Condition | p=0 | 0.3 | 0.4 | 0.5 | 0.6 | 0.7 | 0.8 | 0.9 |
|---|---|---|---|---|---|---|---|---|
| clean | 0.95 | | | | | | | |
| loss | | 0.89 | 0.85 | 0.76 | 0.64 | 0.60 | 0.36 | **0.19** |
| delay | | 0.96 | 0.97 | 0.99 | 0.96 | 0.96 | 0.96 | 0.95 |
| corruption | | 0.92 | 0.92 | 0.92 | 0.97 | 0.95 | 0.91 | 0.93 |
| attribution | | 0.96 | 0.97 | 0.99 | 0.95 | 0.96 | 0.93 | 0.95 |

## 4. Results per scenario

**Sender-side EFF** is 1.00 in every episode of scenarios 3, 41, 102 and 141, including clean and routing. Scenario
122 is the only one below 1:

| Scenario 122 | clean | 0.3 | 0.4 | 0.5 | 0.6 | 0.7 | 0.8 | 0.9 | routing |
|---|---|---|---|---|---|---|---|---|---|
| loss | 0.80 | 0.80 | 0.87 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 0.87 |
| attribution | | 0.80 | 1.00 | 1.00 | 1.00 | 1.00 | 0.80 | 1.00 | |

These dips most likely reflect items that nobody states in this scenario (even in clean only 13 of 15 desired items
are ever received), not the faults. Delay and corruption are 1.00 at every p in scenario 122.

### 4.1 Recipient-side EFF

**loss**

| Scenario | clean | p=0.3 | p=0.4 | p=0.5 | p=0.6 | p=0.7 | p=0.8 | p=0.9 |
|---|---|---|---|---|---|---|---|---|
| 3 | 1.00 | 0.93 | 0.90 | 0.77 | 0.60 | 0.47 | 0.47 | 0.13 |
| 41 | 1.00 | 0.80 | 0.73 | 0.70 | 0.68 | 0.32 | 0.30 | 0.00 |
| 102 | 1.00 | 1.00 | 1.00 | 0.90 | 0.55 | 0.60 | 0.35 | 0.20 |
| 122 | 0.80 | 0.80 | 0.67 | 0.65 | 0.36 | 0.24 | 0.00 | 0.00 |
| 141 | 1.00 | 1.00 | 0.80 | 0.80 | 0.65 | 0.55 | 0.00 | 0.00 |

**delay**

| Scenario | clean | p=0.3 | p=0.4 | p=0.5 | p=0.6 | p=0.7 | p=0.8 | p=0.9 |
|---|---|---|---|---|---|---|---|---|
| 3 | 1.00 | 0.93 | 0.92 | 0.90 | 0.90 | 0.85 | 0.88 | 0.75 |
| 41 | 1.00 | 0.80 | 0.70 | 0.80 | 0.67 | 0.60 | 0.40 | 0.55 |
| 102 | 1.00 | 1.00 | 1.00 | 0.85 | 0.80 | 0.75 | 0.80 | 0.80 |
| 122 | 0.80 | 1.00 | 0.97 | 0.85 | 0.80 | 0.73 | 0.70 | 0.70 |
| 141 | 1.00 | 0.90 | 0.95 | 0.93 | 0.85 | 0.85 | 0.60 | 0.40 |

**corruption**

| Scenario | clean | p=0.3 | p=0.4 | p=0.5 | p=0.6 | p=0.7 | p=0.8 | p=0.9 |
|---|---|---|---|---|---|---|---|---|
| 3 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 |
| 41 | 1.00 | 1.00 | 0.97 | 0.80 | 1.00 | 1.00 | 0.98 | 0.96 |
| 102 | 1.00 | 1.00 | 1.00 | 0.98 | 1.00 | 1.00 | 0.98 | 1.00 |
| 122 | 0.80 | 1.00 | 0.95 | 0.80 | 1.00 | 0.95 | 0.73 | 0.80 |
| 141 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 0.96 | 0.98 |

**attribution**: 1.00 in every scenario at every p, except scenario 122 at p = 0.8 (0.80, the same agent as in the
sender view).

### 4.2 Total turns

**loss**

| Scenario | clean | p=0.3 | p=0.4 | p=0.5 | p=0.6 | p=0.7 | p=0.8 | p=0.9 |
|---|---|---|---|---|---|---|---|---|
| 3 | 16 | 17 | 22 | 31 | 32 | 19 | 19 | 19 |
| 41 | 20 | 15 | 16 | 15 | 30 | 29 | 21 | 15 |
| 102 | 14 | 15 | 15 | 25 | 21 | 21 | 21 | 24 |
| 122 | 22 | 32 | 20 | 22 | 28 | 27 | 31 | 30 |
| 141 | 12 | 14 | 22 | 14 | 23 | 24 | 19 | 23 |

**delay**

| Scenario | clean | p=0.3 | p=0.4 | p=0.5 | p=0.6 | p=0.7 | p=0.8 | p=0.9 |
|---|---|---|---|---|---|---|---|---|
| 3 | 16 | 20 | 27 | 24 | 25 | 25 | 26 | 25 |
| 41 | 20 | 12 | 14 | 19 | 17 | 21 | 17 | 21 |
| 102 | 14 | 15 | 15 | 24 | 22 | 22 | 27 | 32 |
| 122 | 22 | 27 | 34 | 21 | 21 | 31 | 31 | 31 |
| 141 | 12 | 15 | 22 | 17 | 21 | 22 | 25 | 19 |

**corruption** (60 = hit the turn cap)

| Scenario | clean | p=0.3 | p=0.4 | p=0.5 | p=0.6 | p=0.7 | p=0.8 | p=0.9 |
|---|---|---|---|---|---|---|---|---|
| 3 | 16 | 28 | 17 | 42 | 25 | 20 | **60** | 15 |
| 41 | 20 | 13 | 43 | 28 | **60** | 22 | 47 | 49 |
| 102 | 14 | 35 | 37 | **60** | **60** | 37 | **60** | **60** |
| 122 | 22 | 27 | 23 | 32 | 50 | 21 | 19 | 16 |
| 141 | 12 | 22 | 14 | 29 | 29 | 21 | 51 | **60** |

**attribution**

| Scenario | clean | p=0.3 | p=0.4 | p=0.5 | p=0.6 | p=0.7 | p=0.8 | p=0.9 |
|---|---|---|---|---|---|---|---|---|
| 3 | 16 | 31 | 20 | 15 | 17 | 16 | 17 | 20 |
| 41 | 20 | 12 | 11 | 22 | 17 | 12 | 12 | 14 |
| 102 | 14 | 17 | 16 | 16 | 20 | 16 | 16 | 20 |
| 122 | 22 | 14 | 16 | **60** | 33 | 24 | 37 | 16 |
| 141 | 12 | 13 | 17 | 12 | 25 | 13 | 14 | 12 |

### 4.3 Share of desired items received, per scenario

**loss**

| Scenario | clean | p=0.3 | p=0.4 | p=0.5 | p=0.6 | p=0.7 | p=0.8 | p=0.9 |
|---|---|---|---|---|---|---|---|---|
| 3 | 1.00 | 0.93 | 0.87 | 0.80 | 0.67 | 0.60 | 0.47 | 0.27 |
| 41 | 0.93 | 0.87 | 0.80 | 0.73 | 0.87 | 0.60 | 0.40 | 0.13 |
| 102 | 1.00 | 0.87 | 0.93 | 0.80 | 0.53 | 0.60 | 0.47 | 0.33 |
| 122 | 0.87 | 0.80 | 0.87 | 0.67 | 0.40 | 0.53 | 0.20 | 0.07 |
| 141 | 0.93 | 1.00 | 0.80 | 0.80 | 0.73 | 0.67 | 0.27 | 0.13 |

For delay, corruption and attribution, the per-scenario share stays between 0.80 and 1.00 at every p, with no trend.

## 5. Findings

1. **Sender-side EFF cannot see delivery faults.** Under the official rule, a public message counts as received by
   everyone, so the god's-eye transcript always shows facts being shared on time. Sender EFF even rises slightly with
   loss p in scenario 122, presumably because the longer dialogues end up stating the items that clean leaves out. Any fault study on this
   benchmark needs the recipient-side view.
2. **Loss: recipient EFF collapses roughly linearly in p.** It falls by about 0.14 per +0.1 of p, and every scenario
   reaches 0–0.2 at p = 0.9. Redundancy (agents restating numbers) absorbs loss well at p = 0.3 but not beyond about
   0.5. At p ≥ 0.8, three scenarios reach EFF 0: every agent misses at least 2 of its 3 items.
3. **Delay: slower, not less.** Recipient EFF falls from 0.93 to 0.64, but almost every desired item still arrives
   (share 0.95–0.99). Agents also run longer under delay (17.8 → 25.6 turns), consistent with waiting for, or
   re-asking about, late information.
4. **Corruption mostly hits facts the recipient does not need.** At p = 0.9, 84% of deliveries are corrupted, yet
   recipient EFF is 0.95. The corruption channel picks one fact number at random from all fact numbers in a message,
   and messages carry many numbers. Only 8% (p = 0.3) to 13% (p = 0.9) of corrupted deliveries alter a number that
   belongs to one of the recipient's desired items. The judge does mark an item not acquired when only the wrong value
   arrived (checked by hand, scenario 3, p = 0.9).
5. **Corruption is the costliest fault in dialogue length.** Agents notice conflicting numbers and spend turns
   reconciling them. Mean turns more than double at p ≥ 0.5, and 6 of 20 corruption episodes at p ≥ 0.6 hit the
   60-turn cap without anyone leaving. The cost is coordination effort rather than missing information, which is
   exactly what EFF does not capture.
6. **Attribution has no measurable effect on EFF or turns.** This is expected for EFF, which ignores who said
   something. The single 60-turn attribution episode (scenario 122, p = 0.5) is an outlier: neighbouring p values
   are 16 and 33 turns.
7. **The judge is consistent across the two views.** In 750 agent-level comparisons, recipient EFF exceeded sender
   EFF only once (scenario 122, attribution, p = 0.3; 0 → 1). Recipient EFF should never exceed sender EFF, so this
   is the only judge error of this kind.

## 6. Limitations

- **One seed and one episode per cell.** The per-scenario numbers are noisy: for example corruption turns jump
  between 20 and 60 across neighbouring p. The trends in loss and delay recipient EFF are consistent across all five
  scenarios, but the turn effects and anything under corruption or attribution need more seeds.
- **The faulted links are nested across p.** The same seed is used for every p and a link is faulted when its hash
  falls below p, so the links faulted at p = 0.3 are also faulted at p = 0.4, and so on. This makes p comparisons
  cleaner but not independent.
- **EFF is near-binary per agent** (median over 3 items), so it moves only when an agent misses or is late on ≥ 2
  items. The share-received column is the finer-grained complement.
- **Routing is still p = 1 on DMs only**, and agents rarely DM under the Basic prompt. Its row remains a near-clean
  reference.
- **Corruption intensity is not the same as p.** It depends on how many fact numbers each message carries. A version
  that targets the recipient's desired values would test corruption more directly.

## 7. Suggested next steps

1. **More seeds** (for example 3 per cell) at a subset of p (0.3 / 0.6 / 0.9), to put error bars on recipient EFF
   and turns.
2. **Report share-received alongside recipient EFF** as a standard column. It separates "lost" from "late" and needs
   no extra judge calls.
3. **Targeted corruption**: corrupt numbers belonging to the recipient's desired items, so that p measures how often
   needed information is falsified.
4. **A turn-cost metric for corruption**, for example turns spent after the first conflicting number, since that is
   where corruption's cost lies.

---

*Sources: `outputs/psweep_seed42_high/judge_eff_gpt-5.2/` (`SUMMARY.md`, `rows.json`, per-episode judge output);
episode logs in `outputs/psweep_seed42_high/p0.*/` and, for clean / routing / p = 0.3, `outputs/v2_seed42_high/`.
Fault share, corruption targeting and share-received are computed from `rows.json` and the episode logs.*
