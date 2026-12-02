# Fault-rate sweep pooled over seeds 42, 43 and 44 (p = 0.3–0.9)

*2026-11-23 · 3 seeds × 150 episodes = 450 episodes · one episode per seed × scenario × condition × p*

## TL;DR

- **Loss is the only fault that drives recipient-side EFF far down, and it replicates closely.**
  - Pooled EFF falls from 0.87 at p = 0.3 to 0.04 at p = 0.9.
  - The three seed curves are never more than 0.14 apart, and only 0.04 apart at p = 0.9.
  - Spearman ρ = −0.89 over 105 episodes (permutation p < 0.001).
- **Delay lowers recipient EFF without losing information.**
  - EFF falls from 0.90 to 0.66 (ρ = −0.60, p < 0.001), but share received stays at 0.95–0.99 at every p
    (ρ = −0.13, n.s.).
  - Delay's whole effect is lateness.
- **Sender-side EFF does not see faults.** It is 0.96–1.00 in every cell, the same as clean (0.97). The only
  significant trend is a small *positive* one under loss.
- **Corruption and attribution leave EFF near clean.**
  - Corruption: 0.90–0.98 (ρ = −0.16, n.s.).
  - Attribution: 0.987 in every cell, and its only deviations come from one agent in scenario 122.
- **Every fault except attribution lengthens the dialogue; corruption by far the most.** Against each seed ×
  scenario's own clean run (17.5 turns on average):
  - corruption +15.4 turns (exact p < 0.001);
  - delay +5.2 (p = 0.01);
  - loss +3.6 (p = 0.04);
  - attribution +0.7 (n.s.).

  22 of the 105 corruption episodes hit the 60-turn cap, against 1 of the other 345 episodes. 19 of those 22 are in
  scenarios 141 and 102.
- **What does not replicate:** the shape of the corruption turn curve. The spread between seeds at one p (up to
  18–43 turns) is larger than any trend in p (ρ = +0.18, n.s.).

## 1. Data

| | Seed 42 | Seed 43 | Seed 44 |
|---|---|---|---|
| Directory | `outputs/psweep_seed42_high/` (p = 0.3, clean and routing from `outputs/v2_seed42_high/`) | `outputs/psweep_seed43_high/` | `outputs/psweep_seed44_high/` |
| Seed report | `REPORT_2026-11-09_psweep.md` | `REPORT_2026-11-09_psweep_seed43.md` | `REPORT_2026-11-23_psweep_seed44.md` |
| Episodes | 150 | 150 | 150 |

- **Settings are identical in all 450 episodes:** 5 × `gpt-6-luna` with reasoning effort high, prompt
  `v2-sotopia-basic`, ≤ 60 turns, and the official PR #356 EFF judge (`gpt-5.2` high).
- **Every cell is complete:** 4 fault conditions × 7 p × 5 scenarios, plus 5 clean and 5 routing per seed, with no
  duplicates and no aborted episodes.
- **The seed** sets which links are faulted and the agents' sampling. Scenarios: 3, 41, 102, 122, 141.

Pooled tables, per-scenario tables and figures are in `outputs/psweep_pooled_s42-44/`. They were made with
`pool_seeds.py`:

```bash
uv run --no-project --with matplotlib python pool_seeds.py \
    outputs/psweep_seed4{2,3,4}_high/judge_eff_gpt-5.2/rows.json -o outputs/psweep_pooled_s42-44
```

**How to read the cells.** Each seed contributes the mean over its 5 scenarios. A cell is the mean of the 3 seed
means ± the SD between seeds, with the [min–max] of the seed means in brackets; the shaded band in the figures is the
same min–max.

**The trend test** is Spearman ρ between p and the per-episode value over the 105 episodes of a condition, with a
two-sided permutation p-value (10,000 permutations). Neighbouring p values share faulted links within a seed (see
Limitations), so treat these p-values as descriptive.

## 2. Recipient-side EFF

| Condition | p=0.3 | 0.4 | 0.5 | 0.6 | 0.7 | 0.8 | 0.9 |
|---|---|---|---|---|---|---|---|
| loss | 0.87 ± .06 [.80–.91] | 0.79 ± .06 [.72–.83] | 0.70 ± .06 [.64–.76] | 0.60 ± .03 [.57–.62] | 0.42 ± .07 [.35–.49] | 0.17 ± .06 [.10–.22] | **0.04** ± .02 [.03–.07] |
| delay | 0.90 ± .05 [.84–.93] | 0.90 ± .00 [.90–.91] | 0.81 ± .07 [.73–.87] | 0.75 ± .05 [.71–.80] | 0.76 ± .04 [.72–.81] | 0.71 ± .04 [.68–.76] | **0.66** ± .07 [.61–.73] |
| corruption | 0.96 ± .04 [.93–1.0] | 0.94 ± .06 [.88–.99] | 0.94 ± .02 [.92–.95] | 0.98 ± .02 [.96–1.0] | 0.95 ± .04 [.93–.99] | 0.94 ± .01 [.93–.94] | 0.90 ± .05 [.86–.95] |
| attribution | 0.99 ± .02 [.96–1.0] | 0.99 ± .02 [.96–1.0] | 0.99 ± .02 [.96–1.0] | 0.99 ± .02 [.96–1.0] | 0.99 ± .02 [.96–1.0] | 0.99 ± .02 [.96–1.0] | 0.99 ± .02 [.96–1.0] |

Clean: 0.97 ± 0.02 (0.96 / 1.00 / 0.96). Routing: 0.98 ± 0.02.

![Recipient-side EFF vs p, pooled](outputs/psweep_pooled_s42-44/eff_recipient_vs_p.png)

**Per scenario, loss** (mean of 3 seeds):

| Scenario | clean | p=0.3 | 0.4 | 0.5 | 0.6 | 0.7 | 0.8 | 0.9 |
|---|---|---|---|---|---|---|---|---|
| 3 | 1.00 | 0.91 | 0.83 | 0.80 | 0.72 | 0.56 | 0.22 | 0.04 |
| 41 | 1.00 | 0.73 | 0.63 | 0.64 | 0.56 | 0.38 | 0.30 | 0.07 |
| 102 | 1.00 | 0.98 | 0.96 | 0.85 | 0.57 | 0.41 | 0.18 | 0.07 |
| 122 | 0.87 | 0.77 | 0.77 | 0.63 | 0.59 | 0.39 | 0.06 | 0.00 |
| 141 | 1.00 | 0.93 | 0.76 | 0.60 | 0.57 | 0.38 | 0.10 | 0.04 |

**Per scenario, delay** (mean of 3 seeds):

| Scenario | clean | p=0.3 | 0.4 | 0.5 | 0.6 | 0.7 | 0.8 | 0.9 |
|---|---|---|---|---|---|---|---|---|
| 3 | 1.00 | 0.93 | 0.92 | 0.92 | 0.90 | 0.83 | 0.79 | 0.76 |
| 41 | 1.00 | 0.82 | 0.77 | 0.81 | 0.72 | 0.67 | 0.64 | 0.63 |
| 102 | 1.00 | 0.98 | 1.00 | 0.76 | 0.73 | 0.75 | 0.72 | 0.67 |
| 122 | 0.87 | 0.84 | 0.96 | 0.82 | 0.81 | 0.78 | 0.76 | 0.74 |
| 141 | 1.00 | 0.90 | 0.87 | 0.74 | 0.62 | 0.77 | 0.64 | 0.50 |

With three seeds pooled, the loss and delay curves fall almost monotonically in every scenario. Scenario 41 is the
most fragile at low p for both faults (0.73 and 0.82 at p = 0.3). Scenario 102 is the most robust at low p
(0.96–1.00 up to p = 0.4).

## 3. Share of desired items received

| Condition | p=0.3 | 0.4 | 0.5 | 0.6 | 0.7 | 0.8 | 0.9 |
|---|---|---|---|---|---|---|---|
| loss | 0.89 ± .02 | 0.81 ± .04 | 0.77 ± .02 | 0.68 ± .06 | 0.55 ± .05 | 0.32 ± .04 | **0.19** ± .04 |
| delay | 0.96 ± .01 | 0.99 ± .01 | 0.96 ± .04 | 0.96 ± .01 | 0.95 ± .01 | 0.97 ± .01 | 0.95 ± .02 |
| corruption | 0.91 ± .01 | 0.92 ± .05 | 0.93 ± .01 | 0.96 ± .02 | 0.92 ± .02 | 0.90 ± .03 | 0.90 ± .03 |
| attribution | 0.96 ± .00 | 0.96 ± .01 | 0.96 ± .03 | 0.96 ± .02 | 0.95 ± .02 | 0.93 ± .00 | 0.96 ± .02 |

Clean: 0.95 ± 0.03. Routing: 0.96 ± 0.02.

![Share received vs p, pooled](outputs/psweep_pooled_s42-44/share_received_vs_p.png)

This is the least noisy metric for loss: the seed SD is at most 0.06 at every p. Loss removes items; under delay,
corruption and attribution the share stays at the clean level.

## 4. Sender-side EFF

Every cell is 0.96–1.00, with an SD between seeds of at most 0.06; clean is 0.97. 29 of the 31 episodes below 1 come
from scenario 122, mostly its *Marketing Analytics Lead*, whose desired items are often never stated, including in
clean. The full table is in `POOLED.md`.

## 5. Total turns

| Condition | p=0.3 | 0.4 | 0.5 | 0.6 | 0.7 | 0.8 | 0.9 |
|---|---|---|---|---|---|---|---|
| loss | 18.5 ± 0.1 | 18.8 ± 1.7 | 19.9 ± 3.7 | 23.5 ± 3.4 | 22.9 ± 2.0 | 22.8 ± 2.0 | 21.1 ± 1.0 |
| delay | 17.6 ± 0.5 | 20.5 ± 1.6 | 21.2 ± 0.9 | 21.3 ± 3.4 | 23.5 ± 1.1 | 27.6 ± 2.5 | **27.3** ± 4.3 |
| corruption | 23.6 ± 4.1 | 30.5 ± 5.5 | 33.0 ± 13.0 | 37.7 ± 7.2 | 31.2 ± 8.1 | **40.2** ± 7.4 | 33.7 ± 12.1 |
| attribution | 17.9 ± 0.5 | 15.7 ± 0.3 | 20.5 ± 4.2 | 18.9 ± 3.2 | 18.7 ± 4.0 | 18.4 ± 0.9 | 17.0 ± 0.7 |

Clean: 17.5 ± 3.3 (16.8 / 21.0 / 14.6). Routing: 17.2 ± 5.5.

![Total turns vs p, pooled](outputs/psweep_pooled_s42-44/turns_vs_p.png)

**Turns compared with clean.** Each fault episode is compared with the clean run of the same seed and scenario. The
21 fault episodes per seed × scenario are first averaged, giving 15 paired units per condition, and an exact
sign-flip test is run on those units:

| Condition | Mean turns | Δ vs clean | Units longer than clean | Exact p | Trend in p (ρ, p) |
|---|---|---|---|---|---|
| loss | 21.1 | +3.6 | 13 / 15 | 0.04 | +0.26, 0.006 |
| delay | 22.7 | +5.2 | 12 / 15 | 0.01 | +0.52, < 0.001 |
| corruption | 32.9 | **+15.4** | 12 / 15 | < 0.001 | +0.18, 0.06 |
| attribution | 18.2 | +0.7 | 11 / 15 | 0.65 | 0.00, 0.98 |

**Episodes that hit the 60-turn cap:**

| Condition | p=0.3 | 0.4 | 0.5 | 0.6 | 0.7 | 0.8 | 0.9 | Total |
|---|---|---|---|---|---|---|---|---|
| corruption | 0 | 3 | 3 | 4 | 3 | 5 | 4 | **22 / 105** |
| attribution | 0 | 0 | 1 | 0 | 0 | 0 | 0 | 1 / 105 |
| loss, delay | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 / 210 |
| clean, routing | | | | | | | | 0 / 30 |

By scenario, the corruption caps are 10 in 141, 9 in 102 and 1 each in 3, 41 and 122. The one attribution cap is
seed 42, scenario 122, p = 0.5.

## 6. Findings

1. **Loss is a clean dose-response.** Recipient EFF and share received both fall almost linearly up to p ≈ 0.6 and
   then collapse; EFF is 0.42 → 0.17 → 0.04 at p = 0.7, 0.8, 0.9.
   - The collapse is where restatements stop compensating: with most links down, an item has to be repeated many
     times before any copy gets through.
   - Seeds agree within ±0.07 at every p, so one seed was already enough for this fault.
2. **Delay separates "when" from "whether".** EFF falls by 0.24 over the range, while share received does not move.
   - Agents wait for late answers and re-ask, so dialogues lengthen in step: delay has the strongest turn trend
     (ρ = +0.52), from 17.6 to about 27.5 turns.
   - At one seed the delay EFF curve was non-monotonic. Pooled, it falls steadily, apart from a flat stretch at
     p = 0.6–0.7.
3. **Sender-side EFF is blind to all four faults.** It reads the god's-eye transcript, where every message was
   sent; its few dips are a scenario-122 artefact. It is the right baseline for "did agents say it", not for "did it
   arrive".
4. **Corruption hurts coordination, not information flow.**
   - EFF and share received stay near clean, because only about 8–21% of corrupted deliveries (per seed and p)
     alter a number the recipient wants.
   - Dialogues are on average 15 turns longer and 21% of episodes never end, because agents keep reconciling
     conflicting figures.
   - The effect is strongly scenario-dependent: 141 and 102 account for 19 of 22 caps.
   - Whether an episode runs to the cap looks close to all-or-nothing and depends on whether any agent chooses
     `leave`. That is why per-p means swing by ±10 turns between seeds and the p trend is not significant.
5. **Attribution has no measurable effect** on any metric (all ρ ≈ 0, Δ turns = +0.7, n.s.). EFF only asks when the
   content arrived, and the content is unchanged. Detecting misattribution would need a metric that looks at whom
   agents credit or trust.
6. **Routing is still untested.** Basic v2 agents sent 1 / 4 / 0 DMs across the five routing episodes of seed 42 / 43 /
   44, and routing EFF (0.98) equals clean.

## 7. Limitations

- **Three seeds, one episode per cell.** The SD between seeds is computed from n = 3 seed means, so it is itself
  rough. Turn effects are much noisier than EFF effects (clean alone ranges 14.6–21.0 turns between seeds).
- **Faulted links are nested across p** within a seed, so neighbouring p values in one seed are correlated. The
  Spearman p-values treat 105 episodes as independent and are therefore optimistic. The clean comparison avoids this
  by testing at the seed × scenario level (n = 15).
- **Scenario effects dominate some cells:** scenario 122 for sender EFF and attribution, and scenarios 141 and 102
  for corruption length. Five scenarios is a small sample of scenario types.
- **EFF is near-binary per agent** (median of 3 items). Share received is the finer-grained complement and should be
  reported as a standard metric.
- **Seed 42 combines two runs:** p = 0.3 plus the clean and routing references came from the earlier
  `v2_seed42_high` run, and p ≥ 0.4 from the sweep. Settings and judge are the same.

## 8. Next steps

1. **Add seeds where the noise is.** Loss needs none. Corruption turns and delay shape would benefit from 2–3 more
   seeds (`sbatch --export=ALL,SEED=45 sweep.sbatch`, about $18 each). Rerun `pool_seeds.py` with the new
   `rows.json` added.
2. **Targeted corruption:** corrupt the recipient's desired values specifically, to separate "wrong information" from
   "conflicting noise".
3. **A coordination-cost metric** for corruption, such as turns spent re-stating or disputing a figure, since EFF
   does not capture it.
4. **Prompt v3 with more DMs** so that routing can be measured.
