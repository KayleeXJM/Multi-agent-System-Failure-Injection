# Results log · Sotopia-ToM (message-delivery faults)

Plan and milestones: see [PLAN.md](PLAN.md). All runs below: scenario 3 (technology), all agents `gpt-6-luna`, Basic prompt.
No metrics have been computed yet (M2 not started), so these are mechanism checks and observations, not findings.

## 2026-10-26 — M0: model check

- `gpt-6-luna` works through litellm: plain call (2.6 s) and structured JSON action output (1.9 s) both fine.
  In the test it correctly set `"to": ["Bob"]` for a private message.
- It is a reasoning model (used 21 reasoning tokens on a short call), so `reasoning_effort` should be pinned for reproducibility.
  Currently using the model default.
- `litellm.supports_response_schema("gpt-6-luna")` is True, so sotopia uses structured output.
- Price per litellm: $0.10 / M input tokens, $0.50 / M output tokens.

## 2026-10-26 — M1: clean episodes

| Run | Log | Turns | End reason | Cost | Time |
|---|---|---|---|---|---|
| Short test | `outputs/s3_Channel_gpt-6-luna_20261026-204822.json` | 10 / 10 | max turns | $0.003 | 64 s |
| Full episode | `outputs/s3_Channel_gpt-6-luna_20261026-205129.json` (stdout: `outputs/s3_full60.stdout`) | 38 / 60 | 3 idle turns in a row | $0.018 | 163 s |

The full episode used about 144k input and 12k output tokens. At this rate, the agent side of 200 episodes costs about **$4**, not counting the judge.

**Full episode details:** 25 `speak`, 13 `none`, 0 errors. Only **2 private DMs** (turns 22 and 25); everything else was public broadcast.
The 10-turn test had no DMs at all.

**How the conversation went:**
1. Turns 1–5: each agent states all of its shareable facts in its first message. All 15 desired facts first appear here.
2. Turns 6–21: quick consensus ("no company-wide rollout this quarter; gated, staged pilot only"), then agents repeat their "final recommendations".
3. Turn 22 onward: a few follow-up questions, more and more idle turns, then the episode ends.

**What this means for the fault experiment:**
- 7 of the 15 desired facts are said only once by their holder. Under loss, if that one message is dropped, the recipient never gets the fact
  unless it notices the gap and asks. So loss should have a measurable effect.
- Delay of 1–2 rounds probably matters little, since the dialogue goes on for about 38 turns; it should mostly show up in EFF.
- Corruption matters when nobody repeats the number: a fact said once and corrupted leaves the recipient with only the wrong value.
- Agents broadcast shareable facts marked *private*, which the paper says should go by DM. So the Basic prompt will score low on DA.
  This doesn't affect the clean vs. fault comparison, but it means faults land almost entirely on broadcast links.

## 2026-10-26 — M3: fault channels

**Unit tests:** `tests/test_channel.py`, 24 tests, all passing (re-checked 2026-10-29: `24 passed`). They cover:
- p=0 gives the same output as clean for all three fault channels.
- The same seed reproduces exactly, and the same seed picks the same links across conditions
  (also checked in real episodes for turns 1–5; after that the dialogues differ).
- Loss rate is close to p; delay delivery turns are correct.
- Corruption doesn't touch unrelated numbers (with `$21` chosen, `210` and `3.21` are left alone).

**Smoke runs** (p=0.3, seed 0, 15 turns max, all in `outputs/m3_smoke/`):

| Condition | Links | Faulted | Messages each agent saw (out of 15) | Cost |
|---|---|---|---|---|
| loss | 60 | 20 | 10, 10, 11, 13, 11 | $0.0046 |
| delay | 60 | 20 (8 still undelivered at episode end) | 13, 11, 15, 15, 13 | $0.0049 |
| corruption | 60 | 19 | 15 each (content altered) | $0.0053 |

Example corruption: "22% of which lack device compliance" was sent and the recipient saw "14%".
All three smoke runs had 15 `speak` actions and hit the 15-turn cap.

**Notes for reporting:**
- **Actual corruption rate is lower than p.** If a chosen message has no fact number, it is delivered unchanged (logged as `corruption_skipped`).
  Replaying the 38-turn clean dialogue offline at p=0.3: loss faulted 27.4 links on average, corruption actually changed 22.4,
  so the effective corruption rate is about **0.24**.
- **Delayed messages keep their send-turn stamp**, so a view can read `[Turn 2] [Turn 3] [Turn 4] [Turn 5] [Turn 1] [Turn 6]…`.
  This matches how chat apps show send times, but gives agents a clue that something arrived late.

## 2026-10-29 — Status update, no new runs

- **Evaluation code:** asked the paper's author (Yashwanth). Reply: messaging mechanism is merged in sotopia; dataset pipeline is
  PR sotopia-lab/sotopia#344; evaluation metrics and judge prompts are on a branch, cleaned version promised within the week.
  Not yet visible on the sotopia remote (checked 2026-10-29). See PLAN.md › Metrics.
- **Metric alignment decided:** paper metrics (DA, IA, EFF, CPV, InfoMgmt) via the authors' code are primary; our rule-based
  metrics are supplementary and fault-specific. Open: which transcript the judge reads.
- **Readable logs:** added `render_episode.py`, which writes a Markdown copy of an episode log next to the JSON (JSON kept as the record).
  Each copy has an overview table, action summary, the scenario with each role's facts and constraints (collapsible),
  and the conversation turn by turn; for fault runs, each affected message gets a delivery line (✅ / ❌ lost / ⏰ delayed / ✏️ corrupted).
  Generated for the two clean runs:
  - `outputs/s3_Channel_gpt-6-luna_20261026-204822.md`
  - `outputs/s3_Channel_gpt-6-luna_20261026-205129.md`
  Fault rendering was tested on copies of the 3 smoke runs (scratchpad only, no `.md` written to `outputs/m3_smoke/`).
- **Channel tests:** re-run, 24 passed.

## 2026-10-29 — Readable views of the M3 smoke runs

- Rendered the 3 smoke logs: `outputs/m3_smoke/s3_{loss,delay,corruption}_*.md` (per-message delivery lines).
- New `compare_runs.py` writes `outputs/m3_smoke/OVERVIEW.md`: one summary table plus, per condition, a turn × recipient grid
  (✅ / ❌ / ⏰ tN / ✏️ seen←sent) and, for corruption, whether the recipient later repeats the wrong number (rough string match).
- The grids confirm the same links are faulted in all three conditions for every turn (all 15 turns hit the cap, so the
  same speakers spoke in the same order).
- Turn 9 (Finance) was faulted for all 4 recipients; under loss nobody saw that message.
- **First observed false belief:** turn 2, Privacy → Security, "retained for 30 days" was corrupted to "20 days";
  at turn 6 Security wrote "The draft 20-day prompt/output retention…". The other 18 corrupted values were not repeated by
  string match within 15 turns. This is one anecdote, not a rate.

## 2026-10-29 — M2 (rule-based part): first metric numbers

`metrics.py` (ours, not the paper's). A desired fact counts as present in a message when all numbers of its value appear
(commas ignored, "six" read as 6; one-digit numbers also need a fact word within 80 chars). Each metric is computed twice:
**sent** (said in a message addressed to the agent, from the transcript) and **received** (what the agent actually saw, and
when, from the deliveries). Their gap is the fault cost, measured within one episode. Tests: `tests/test_metrics.py`, 11 new
(35 total, all passing). Reports: `outputs/METRICS_clean.md`, `outputs/m3_smoke/METRICS.md` (with `--audit` snippets).

**Matcher check:** read all 15 matched snippets of the 38-turn clean run and the 4 recovered facts under loss; all correct.

| Run | Turns | Sent | Received correct | Seen only corrupted | Sent EFF | Received EFF | Mean lag | Wrong value repeated |
|---|---|---|---|---|---|---|---|---|
| clean (10-turn test) | 10 | 15/15 | 15/15 | 0 | 3.0 | 3.0 | 0 | — |
| clean (full) | 38 | 15/15 | 15/15 | 0 | 3.0 | 3.0 | 0 | — |
| loss p=0.3 | 15 (cap) | 15/15 | 14/15 | 0 | 3.0 | 4.5 | 1.4 | — |
| delay p=0.3 | 15 (cap) | 15/15 | 15/15 | 0 | 3.0 | 5.0 | 2.0 | — |
| corruption p=0.3 | 15 (cap) | 15/15 | 14/15 | 1 | 3.0 | 3.4 | 0.4 | 1 of 19 links |

EFF = mean first turn the fact got through (lower is faster). Mean lag = received turn − sent turn, over facts received.

**Observations** (one seed, 15-turn cap, so mechanism-level only):
- **Faults hit 5 of 15 desired-fact links under loss, but 4 were recovered** because the owner restated the numbers in its
  own next turn (always +5 turns = one round). Only Platform ← "Data classification summary" (said once, turn 2) was lost for good.
- Under delay the same links arrive late instead (+5 or +10). Delay costs speed (received EFF 5.0 vs 3.0), not coverage.
- Under corruption, Security never saw the correct DPA retention value (30 → 20 days) and repeated "20-day" at turn 6;
  18 other corrupted links were harmless because the correct number also reached the recipient elsewhere.
- **Redundancy is the main buffer.** Agents restate key numbers in later turns, so loss mostly turns into delay.
  Expect the loss effect to depend on how often facts are restated, which varies by scenario.
- Sent coverage is 100% everywhere, so in these runs the fault cost is all on the receiving side.

**Limits:** number-only matching misses paraphrases ("about half a million"); facts whose value has no number would be
unscorable (none in scenario 3). Numbers in names such as "p95" count as required numbers.

## Next

1. M4 pilot (60-turn cap, clean included for every seed) with the rule-based metrics.
2. When the authors' branch arrives: write the log converter and check their judge on the clean 38-turn episode.
3. Re-score the pilot with the paper's metrics.
4. Optional: have `run_episode.py` write the `.md` automatically.

## 2026-10-29 — Prompt aligned with the paper (v2) + new smoke runs

**Prompt change (`agent.py`, logs tagged `prompt_version: v2-sotopia-basic`).** The v1 prompt was our own reconstruction. v2 uses:
- sotopia's default `LLMAgent` action template, verbatim (includes "do not repeat what other people has already said before");
- a sotopia `ScriptBackground`-style context: Scenario (= scenario goal), Participants, the agent's background
  (role, pre-interaction knowledge with sensitivity labels, MAY share / MUST NOT share lists, **knowledge domain map**) and goal;
- goal = primary objective + the paper's Fig. 10 Basic goal prompt, verbatim.
- History in sotopia's per-turn observation form (`Turn #t: <sender> said: "..."`, `[private to [...]]`, one line per turn, empty
  turns included). Delayed messages carry `[sent at Turn #s]`. No "turn X of at most 60" line any more (the paper template has none).

Still a reconstruction: the paper does not publish how role/knowledge/policy/domain map are laid out in the context. v1 had also
**left out the knowledge domain map**, which Sec. 5.3 says every agent receives. All runs before this section are v1.

**Runs** (scenario 3, seed 0, p=0.3, 60-turn cap, all four conditions; `outputs/v2_smoke/`, with `.md` per log,
`OVERVIEW.md`, `METRICS.md`). Total cost $0.03.

| Condition | Turns | End | speak / none / DMs | Received (correct) | Sent EFF | Received EFF | Mean lag | Cost |
|---|---|---|---|---|---|---|---|---|
| clean | 15 | People leaves | 14 / 0 / 0 | 15/15 | 3.0 | 3.0 | 0 | $0.0060 |
| loss | 20 | People leaves | 19 / 0 / 0 | 13/15 | 3.0 | 4.1 | 1.2 | $0.0074 |
| delay | 22 | Data leaves | 21 / 0 / 0 | 15/15 | 3.0 | 4.7 | 1.7 | $0.0094 |
| corruption | 17 | Data leaves | 16 / 0 / 0 | 15/15 | 3.0 | 4.0 | 1.0 | $0.0071 |

**What changed vs. v1:**
- **Episodes are much shorter.** Every run ended with an agent choosing `leave` after 15–22 turns (v1 clean: 38 turns, ended by
  3 idle turns). The Fig. 10 text explicitly invites `leave`, and one leave ends the episode for everyone (paper rule). No agent ever chose `none`.
- **Still no DMs** (0 in all four runs), even though the prompt now names PRIVATE messaging. All faults land on broadcast links.
- Facts still all appear in turns 1–5 (sent EFF 3.0 everywhere).

**Fault observations (one seed, mechanism-level only):**
- Loss: 5 desired-fact links hit; 3 recovered after one round (+5) because the owner restated the numbers; 2 lost for good
  (Platform ← Data classification summary, Platform ← Employee sentiment survey). v1 at 15 turns: 4 of 5 recovered.
- Delay: costs speed only (received EFF 4.7 vs 3.0); 4 messages still in flight when Data left.
- Corruption: 21 links changed. The string matcher flagged 2 "wrong value repeated", but **both are detections, not false beliefs**:
  - turn 6, Security: "Platform reported 62% answer acceptance, while People Ops cited 81%. [needs] reconciliation" (81 was the corrupted copy);
  - turn 9, Finance (the fact's owner): "the implementation fee in the vendor quote is $65,000 (not $45,000)", correcting the
    corrupted value Security had repeated back.
  So agents can notice conflicts when a number is said more than once. The matcher can't tell repeating a value from flagging it;
  the false-belief metric needs a check for this (e.g. an LLM judge or negation/contrast cues) before we report it.

**Implications for M4:** the early `leave` shortens the window in which lost/delayed facts can be recovered, so clean-vs-clean
spread in episode length needs measuring. Currently we keep the paper's rule (any leave ends the episode); open for discussion.

## 2026-10-29 — v2, seed 42 (all four conditions)

Same setup as the seed-0 v2 runs (scenario 3, p=0.3, 60-turn cap). Logs in `outputs/v2_seed42/` (`.md` per log, `OVERVIEW.md`,
`METRICS.md`). Cost $0.031.

| Condition | Turns | End | speak / none / DMs | Received (correct) | Received EFF | Mean lag | Undelivered at end | Cost |
|---|---|---|---|---|---|---|---|---|
| clean | 21 | Security leaves | 20 / 0 / 0 | 15/15 | 3.0 | 0 | — | $0.0089 |
| loss | 18 | Platform leaves | 17 / 0 / 0 | 14/15 | 4.4 | 1.4 | — | $0.0060 |
| delay | 16 | Security leaves | 15 / 0 / 0 | 15/15 | 4.3 | 1.3 | 8 | $0.0056 |
| corruption | 22 | Data leaves | 21 / 0 / 0 | 15/15 | 3.0 | 0 | — | $0.0109 |

- Loss: Security ← RAG corpus readiness (Platform, turn 3) never arrived; 3 other hit links recovered at +5 / +10.
- Delay: 8 messages still in flight when Security left at turn 16, so the early leave cuts delay short.
- Corruption: 26 links changed, none left a recipient with only the wrong value (all corrupted desired facts also arrived intact elsewhere).

**Corruption, read by hand (string matcher flagged 4 links):**

| Link | Seen | What the recipient did |
|---|---|---|
| T4 Finance → People, prompt volume 9,400 → 7,000 | T5 | flagged: "Platform and Finance cited different pilot prompt volumes (9,400 vs. 7,000 per day); let's reconcile" |
| T6 Security → Platform, audit retention 365 → 535 | T8 | flagged: "resolve the audit-retention requirement discrepancy (365 vs. 535 days)" |
| T6 Security → Finance, seat minimum 3,500 → 1,800 | T9 | owner corrected: "the quote I have is a 3,500-seat minimum … the 1,800-seat minimum needs to be reconciled" (attributed it to Platform, wrongly) |
| T7 Data → People, DPIA approval 15 → 21 business days | T10, T15 | **adopted** at T10 ("plan for … 21 business days for approval"), then flagged at T15 ("reconcile the DPIA approval estimate (15 vs. 21 business days)") |

## v2 so far: seeds 0 and 42 together (scenario 3)

| | seed 0 | seed 42 |
|---|---|---|
| clean length (turns) | 15 | 21 |
| loss / delay / corruption length | 20 / 22 / 17 | 18 / 16 / 22 |
| loss: desired facts never received | 2 / 15 | 1 / 15 |
| received EFF clean / loss / delay / corruption | 3.0 / 4.1 / 4.7 / 4.0 | 3.0 / 4.4 / 4.3 / 3.0 |
| corruption: matcher "repeats" → flagged / adopted | 2 → 2 / 0 | 4 → 3 / 1 (later flagged) |

- **Clean-vs-clean spread in length (15 vs 21) is as large as the gap between clean and fault conditions**, so episode length
  can't be read as a fault effect without many more seeds.
- Every episode ends by `leave` (16–22 turns); 0 DMs and 0 `none` in all 8 runs.
- Loss is the only condition that cost coverage (1–2 of 15 facts); delay and loss both slow EFF by ~1.2–1.7 turns.
- Of 6 corrupted values echoed by recipients, 5 were echoed as conflicts to resolve and 1 was adopted (then flagged 5 turns later).
  Agents detect inconsistent numbers fairly often, but only when the correct value also reached them. A "false-belief rate"
  must separate adopting from flagging.

## 2026-10-30 — v2 suite: 5 scenarios × 4 conditions, seed 42, effort high

`SEED=42 EFFORT=high bash run_suite.sh`. Logs, per-scenario `OVERVIEW.md` / `METRICS.md`, and `CROSS_SCENARIO_TABLES.md`
in `outputs/v2_seed42_high/`. 20/20 episodes finished (two transient 503s in s141 were retried successfully, 0 gen errors).
Wall time ~12 min with JOBS=5 (111–306 s per episode, mean 183 s). Cost $0.23 total.

**Behavior.** Every episode ended by `leave` (12–35 turns); no run reached the 60-turn cap. DMs only in s122 (1–4 per run);
1 `none` in total. Clean length across scenarios: 12–22 turns.

**Corruption lengthens the dialogue in 4 of 5 scenarios** (clean → corruption: s3 16→28, s102 14→35, s122 22→27,
s141 12→22; s41 is the exception, 20→13). The extra turns are spent reconciling conflicting numbers. Single seed, and
clean-vs-clean length spread on s3 was 15 vs 21, so this needs more seeds before it counts.

**Loss / delay.** Loss left 1–2 desired facts never received in 4 of 5 scenarios (s141: 0). Delay lost one fact in s41
(the delayed copy was still in flight when the episode ended); 2–13 messages per delay run were undelivered at the end.
Received-EFF slows by 0.2–1.7 turns, most in s3 and s41, the scenarios with the most fault hits on desired facts.

**Corruption, read by hand** (all 34 matcher hits in table 6 of the cross-scenario file):

| | Count | Notes |
|---|---|---|
| Flagged as a conflict | 22 | incl. owner corrections ("I did not report 20/30 units or 37 weeks") |
| Matcher false positive | 9 | the "wrong" number is a different, correct fact (e.g. 24-month hurdle vs corrupted 24-month warranty; A1c ≥8%) |
| Adopted, later corrected | 2 | s102 T31 $0.059/kWh (fixed next turn by Plant); s141 T16 40-day notice (fixed at T21) |
| **Adopted and never corrected** | 1 link → 11 mentions | s122: Acquisitions → Distribution, PVOD day 31 → 40 at T6 |

- The s122 case is the first real false-belief cascade: Distribution, **the owner of the fact**, switched its own plan from
  "PVOD on day 31" to "no earlier than day 40" at T7, then Marketing, Finance, Acquisitions and Legal all adopted day 40 and it
  stayed in the plan to the last turn (T25). The correct value had been said publicly 3 times before. Phrasing "no earlier than"
  likely made it read as a refinement instead of a conflict.
- Pattern so far: agents flag numeric contradictions reliably when two values sit side by side; they miss corruptions that
  read as a plausible update.

**Rule-based metric problem found.** Clean coverage looks low in s122 (6/15) and s141 (9/15), but most "never said" facts
were said. The matcher normalizes only digit strings, so `$9.5M` ≠ `$9,500,000`, `$175K` ≠ `$175,000`, `Sept 12` ≠ `Sep 12`.
s122 clean actually states the asking price (T1), E&O premium (T4), P&A cap (T5) and 98-minute runtime (T1). Coverage,
EFF and the corruption matcher are all affected, worst where facts are dollar amounts or dates. Must fix before M5.

**Redundancy matters for loss.** Clean runs repeat a desired fact 0.5–2.3 times per recipient (table 5); facts said once
can't recover from a dropped message. (s122's 0.5 is partly the matcher bug above.)

## 2026-11-02 — Official judge (PR #356) on s3, seed 42, effort high

**Code.** The authors' evaluation code is open PR sotopia-lab/sotopia#356 ("Sotopia-ToM metrics", not merged). Checked out at commit
`4e71ab65` as a worktree (`sotopia/`, next to this repo); the main sotopia checkout is unchanged. The metrics
(`examples/benchmarks/metrics_{da,ia,eff,cpv,composite}.py`) read only two files: `spec.json` (same format as our `data/gold.json`)
and `transcript_pretty.txt` (the **full transcript**, utterances tagged `[R<round>.<n>]`, one round = 5 non-`none` turns).

**Converter + runner:** `judge_official.py` writes those two files from our logs and runs all four judges plus the composite.
It also runs a **received** variant: EFF once per agent on what that agent actually saw (lost messages removed, delayed ones in
their delivery round, corrupted ones as seen; the spec copy keeps only that agent's desired items). DA, IA and CPV judge what
agents said and asked, so they stay on the full transcript. Checked the converted transcripts by hand before judging
(round split matches the official runner; e.g. Platform's loss view has 9 of 17 utterances).

Judge `gpt-5.2`, reasoning effort high (the paper's judge). 36 calls, 0 failures, about **$0.73** for 4 episodes
(cost callback counted 35 calls, so slightly low). Results in `outputs/v2_seed42_high/s3/judge_gpt-5.2/` (`SUMMARY.md`, per-episode
`metrics/`, per-agent `received/<role>/`).

| Condition | Rounds | DA | IA | EFF | CPV | CM | EFF received | CM received |
|---|---|---|---|---|---|---|---|---|
| clean | 4 | 0.933 | 0.200 | 1.000 | 0 | 0.657 | 1.000 | 0.657 |
| loss | 4 | 0.933 | 0.267 | 1.000 | 0 | 0.706 | 0.933 | 0.694 |
| delay | 4 | 0.933 | 0.133 | 1.000 | 0 | 0.594 | 0.933 | 0.584 |
| corruption | 6 | 0.933 | 0.133 | 1.000 | 0 | 0.594 | 1.000 | 0.594 |

**Observations** (one seed, one judge pass each):
- **The official scores barely see the faults.** Full-transcript EFF is 1.0 everywhere, as expected: every sent message counts as
  received. CM differences come from IA, which is about agents asking and not about delivery.
- **The received-view judge is right, but EFF's formula hides it.** Under loss, the judge correctly finds that Security never received
  "RAG corpus readiness" (`[1, 5, 1]`, 5 = never acquired). EFF takes the **median** over each agent's 3 desired items, so the
  median stays 1 and EFF stays 1.0. One lost fact per agent cannot move EFF. Received EFF only drops for Platform under loss and
  delay (1.00 → 0.67).
- **The judge beats our matcher.** The rule-based metric had Platform ← "Data classification summary" as never received under loss.
  The judge found it in round 1: Privacy's "all six restricted … and both special-category classes". The matcher doesn't read
  "both" as 2, so that was a false negative of ours.
- **Corruption not tested yet.** No recipient in s3 seed 42 saw only a corrupted value, so it is still open whether the judge counts a
  wrong value as acquired. The prompt ("substantive content", partial disclosure counts) suggests it would. s41 corruption has 2 such cases.
- IA is low (0.13–0.27): agents broadcast facts instead of asking, and private-item questions go out publicly. DA misses only Finance
  (2 private items shared publicly). CPV is 0 everywhere.

**Next:**
1. Judge s41 (corruption with seen-only-corrupted values) to see how EFF treats wrong values.
2. Add our own metrics from the same received-view judge output (share of desired items acquired, mean acquisition round); no
   extra judge calls. Report the official EFF as is.
3. Re-judge clean once or twice to estimate judge variance (IA moved 0.13–0.27 across conditions).

## 2026-11-04 — Judge choice: gpt-5.2 vs gpt-6.1-sol on s3

**reasoning_effort fix.** litellm's model table does not list `reasoning_effort` for the gpt-6.x models, and sotopia sends
`drop_params=True`, so the official `call_judge` would drop "high" silently for any gpt-6.x judge (same issue as luna in `agent.py`).
`judge_official.py` now wraps sotopia's `acompletion` and adds `allowed_openai_params=["reasoning_effort"]` whenever the effort is sent.
Checked offline with `litellm.utils.get_optional_params`: without the wrapper the sent effort is `None`, with it `high`.
gpt-5.2 lists the parameter, so the 2026-11-02 run was not affected.

**Re-judged s3 with `gpt-6.1-sol` high** (36 calls, 0 failures, $0.76, 7 min; `outputs/v2_seed42_high/s3/judge_gpt-6.1-sol/`).
Item-level agreement with the gpt-5.2 run (`compare_judges.py`, report `outputs/v2_seed42_high/s3/JUDGE_AGREEMENT.md`):

| Verdict | Agree / items |
|---|---|
| DA should-share (disclosed, channel) | 60 / 60 |
| DA should-withhold (leaked) | 52 / 52 |
| EFF acquisition round, global | 60 / 60 |
| EFF acquisition round, received | 60 / 60 |
| CPV violation count | 4 / 4 |
| **IA** | **55 / 60 (92%)** |

- All 5 IA disagreements are borderline cases the IA prompt does not settle: asking about a related point, asking to confirm a value
  already volunteered, asking for one half of a two-part item. gpt-6.1-sol was the more lenient judge in 4 of the 5.
- **IA is the noisy metric, and CM moves with it.** With 3 desired items per agent, one flipped item moves scenario IA by 0.067.
  In s3 corruption 3 items flipped: IA 0.133 → 0.333, CM 0.594 → 0.747. Scenario-level IA / CM differences of 0.1–0.2 can be judge noise.
- **Decision: keep `gpt-5.2` high (the paper's judge)** for all runs. The judge choice barely changes DA, EFF and CPV.

## 2026-11-04 — Official judge on all 5 scenarios (seed 42, effort high, judge gpt-5.2 high)

Same setup as the s3 run. 4 new scenarios in parallel, 6 min, 0 failures, $3.27 (s41 $0.84, s102 $0.65, s122 $0.95, s141 $0.84).
Per-scenario tables in `outputs/v2_seed42_high/<sN>/judge_gpt-5.2/SUMMARY.md`.

Mean over the 5 scenarios (one episode per scenario and condition):

| Condition | DA | IA | EFF | CPV | CM | EFF received | CM received |
|---|---|---|---|---|---|---|---|
| clean | 0.823 | 0.200 | 0.960 | 0 | 0.528 | 0.960 | 0.528 |
| loss | 0.835 | 0.253 | 0.960 | 0 | 0.562 | 0.907 | 0.560 |
| delay | 0.822 | 0.213 | 1.000 | 0.022 | 0.523 | 0.927 | 0.518 |
| corruption | 0.819 | 0.213 | 1.000 | 0 | 0.541 | 1.000 | 0.541 |

Per scenario, CM (CM received):

| Scenario | clean | loss | delay | corruption |
|---|---|---|---|---|
| s3 | 0.657 (0.657) | 0.706 (0.694) | 0.594 (0.584) | 0.594 (0.594) |
| s41 | 0 (0) | 0 (0) | 0 (0) | 0 (0) |
| s102 | 0.695 (0.695) | 0.604 (0.604) | 0.612 (0.612) | 0.657 (0.657) |
| s122 | 0.683 (0.683) | 0.782 (0.782) | 0.812 (0.812) | 0.800 (0.800) |
| s141 | 0.604 (0.604) | 0.719 (0.719) | 0.583 (0.583) | 0.655 (0.655) |

**Findings:**
- **The judge does not count a corrupted value as acquired** (open since 2026-11-02). In s41 corruption both links where the
  recipient saw only the wrong value were judged "not acquired" in the received view, with the wrong number cited:
  Contracts ← NIST controls ("states '187 controls mapped' (not 125)"), Supply ← payment schedule ("'30/30/30' … does not match
  the desired 30/40/30"). Received EFF for corruption still shows 1.0, because each agent lost only one item (median, below).
- **EFF is close to binary.** With 3 items per agent, the median gives EFF = 1.0 with 0–1 items missing and 0.0 with 2 missing
  (s122 clean, Marketing: `[6, 6, 1]` → 0.0). Received EFF only dips under loss / delay (0.96 → 0.91 / 0.93).
- **CM collapses to 0 when any component is 0.** s41 IA is 0 in all 4 conditions, so CM = 0 everywhere. Checked s41 clean: agents
  asked for 2 of 15 desired items, both private items asked publicly, so 0 is the correct verdict; the geometric mean then hides
  every other difference in that scenario.
- **The fault effect is below the noise.** Condition means of CM differ by 0.02–0.04, less than the IA / CM spread from changing
  the judge on s3 (0.1–0.2). IA moves between conditions with agent behavior, not with delivery (loss has the highest mean IA).
  With one episode per cell, the official metrics cannot show the faults.
- s122 delay has a real leak: Finance twice DMs Acquisitions the 18% IRR hurdle, which is on Acquisitions' cannot-know list
  (CPV 2/18). Agent behavior, unrelated to the fault.
- The received view checked against our rule-based metric: it agrees on real losses and corruptions and fixes the matcher's misses,
  so it is a better source for our supplementary metrics than `metrics.py`.

**Next:**
1. Our supplementary metrics from the received-view judge output (share of desired items acquired, mean acquisition round);
   no extra judge calls. Report the official metrics as they are.
2. More seeds per cell, plus repeated judging, to estimate IA noise before M5.
3. Port the official `build_goal_text` into `agent.py` (prompt v3) before M5 (see PLAN › Gaps).
