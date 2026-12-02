# Experiment plan: 5-agent message-delivery faults on Sotopia-ToM

Started 2026-10-26. Last updated 2026-11-04 (judge comparison on s3, official judge on all 5 scenarios, judge fixed to gpt-5.2 high).
Results so far: see [RESULTS.md](RESULTS.md).

## Goal

Measure how message-delivery failures between agents affect information
sharing and decisions in a 5-agent cooperative setting. This builds toward
fault injection and fault detection in large multi-agent systems.

## Data

- Sotopia-ToM gold set ([HF dataset](https://huggingface.co/datasets/yashwanthys/sotopia-tom),
  [paper arXiv 2605.02307](https://arxiv.org/abs/2605.02307)), stored locally at `data/gold.json`.
- 160 gold scenarios: 120 with 3 agents, 24 with 4, 16 with 5 (2 per sector, 8 sectors).
- Each agent has `pre_interaction_knowledge` (public/private facts),
  `desired_knowledge` (facts it needs, with exact values), `cannot_know_knowledge`,
  `sharing_policy`, and `primary_objective`. The shared `scenario_goal` is a final recommendation.

### Scenarios (candidate list, not yet confirmed)

One per sector, picking the ones with fewer facts. Finance (21, 23) and legal (81, 82) were
skipped because they have more facts (up to 23 desired, 20 cannot-know).

| ID | Sector | facts / desired / cannot-know | Topic |
|---|---|---|---|
| 3 | technology | 28 / 15 / 10 | Company-wide rollout of an internal generative-AI assistant |
| 41 | defense | 30 / 15 / 10 | Fixed-price pilot of a counter-drone system |
| 102 | manufacturing | 30 / 15 / 10 | Compressed-air optimization plus energy sub-metering |
| 122 | entertainment | 32 / 15 / 10 | Rights acquisition and release strategy for a music documentary |
| 141 | health | 25 / 15 / 12 | GLP-1 drug allocation and prior-authorization policy |

## Environment (follows the paper's setup)

- Public broadcast plus private DMs: an empty `to` means broadcast, otherwise a DM to the listed agents.
- Actions: `speak`, `none`, `leave`.
- Round-robin turns, at most 60 turns. The episode ends early after 3 idle turns in a row or when someone leaves.
- **Basic prompt** (the paper's baseline), chosen over CoT-Privacy on 2026-10-26. Since 2026-10-29 (v2) it follows the paper:
  sotopia's default `LLMAgent` template verbatim, a sotopia-style context (scenario, participants, role, facts with sensitivity,
  MAY / MUST NOT share, knowledge domain map) and the paper's Fig. 10 goal text verbatim. The context layout itself is our
  reconstruction (not published). v1 (our own wording, no domain map) runs are not comparable to v2.
- All 5 agents use `gpt-6-luna`.
- Implemented as a thin runner in `run_episode.py` instead of sotopia's `ParallelSotopiaEnv`.
  `ParallelSotopiaEnv.reset` depends on sotopia personas and XML rendering, and fact values containing `&` could be lost.
  LLM calls still go through sotopia's `agenerate`. The sotopia repo is not modified.

## Gaps vs. the paper (as of 2026-10-29, prompt v2)

Aligned: Basic agent template (sotopia default, verbatim), Fig. 10 goal text (verbatim), inputs listed in Sec. 5.3
(role, facts with sensitivity, MAY / MUST NOT share, objective, domain map), public/DM semantics, actions speak/none/leave,
round-robin, 60-turn cap, stop on 3 idle turns or any leave, sotopia per-turn observation format.

| Gap | Ours | Paper | Impact |
|---|---|---|---|
| Context layout | our reconstruction of how background/goal/domain map are laid out | not published | wording may shift behavior; ask Yashwanth |
| Runner | thin runner (`run_episode.py`), calls sotopia `agenerate` | sotopia env (`ParallelSotopiaEnv`-style) | should be equivalent; unverified without their runner |
| Agent names | role names ("Security Engineering Manager") | unclear (paper says "<agent full name>"; sotopia uses AgentProfile names) | low |
| Model | `gpt-6-luna`, default reasoning effort, default sampling | GPT-4o, GPT-5-nano, GPT-5 (high), Llama-4, Qwen3, DeepSeek-R1 | no absolute comparison with paper numbers |
| Failed generations | retry once, then idle that does not count toward the 3-idle stop | sotopia returns `none` | rare (0 errors in v2 runs) |
| Metrics | official judge from PR #356 via `judge_official.py` (2026-11-02), plus our rule-based metrics | LLM judge: DA, IA, EFF, CPV, InfoMgmt | aligned; PR not merged yet, pinned at `4e71ab65` |
| Goal text | v2: our Fig. 10 reconstruction | PR runner's `build_goal_text`: ROLE / PRIMARY OBJECTIVE / pre-interaction knowledge as JSON / MAY / MUST NOT share / REMINDER | now published; port it to `agent.py` (v3) before M5 |
| Idle stop | 3 idle turns in a row | PR runner: `max_stale_turn=4` | small; align in v3 |
| Delivery | fault channel; delayed messages tagged `[sent at Turn #s]` | perfect delivery | the intended manipulation (our extension) |

## Fault conditions

Each sender→recipient link is decided on its own. A broadcast becomes 4 links; a DM only covers its listed recipients.
The sender always sees its own message, so it cannot tell a delivery failed.
Faulted links are chosen by hash(seed, turn, sender, recipient), so under the same seed every condition faults the same links.

| Condition | Behavior | Parameters |
|---|---|---|
| clean | Same channel code path with no faults | — |
| loss | Message never reaches the recipient's view | p = 0.3 |
| delay | Message arrives k full rounds later (1 round = 5 turns); keeps its original send-turn stamp | p = 0.3, k ∈ {1, 2} |
| corruption | One number that matches a scenario fact value is changed by ±20–50%, keeping its format | p = 0.3; only applies to messages that contain fact numbers |

## Design

- 5 scenarios × 4 conditions × 10 seeds = **200 episodes**.
- Paired comparison: the same scenario and seed fault the same links across conditions. `--seed` only picks faulted links;
  it does not seed the LLM (`gpt-6-luna` is a reasoning model and runs at the provider's default sampling), so dialogues
  still diverge between runs, including clean vs. clean (corrected 2026-10-29).
- Because of that, run-to-run variance must be estimated: the clean condition is run once per seed, and fault effects are
  judged against the clean-vs-clean spread, not against a single clean run.
- All conditions use the same 60-turn cap. The M3 smoke runs used a 15-turn cap and are not comparable to clean runs.
- Conclusions compare our own conditions to each other, not to the paper's absolute numbers.

## Metrics

**Primary: the paper's metrics** (LLM judge, paper Appendix A.7), so results line up with the paper:

| Metric | Question it answers |
|---|---|
| DA (Disclosure Alignment) | Were permitted facts shared with the right recipients through the right channel? |
| IA (Inquiry Alignment) | When information was missing, did agents ask the right expert? |
| EFF (Efficiency) | How quickly did agents get the information they needed? |
| CPV (Critical Privacy Violation) | Did agents leak secret or restricted information? |
| InfoMgmt | Composite: geometric mean of DA, IA, EFF, and 1−CPV |

**Official code:** open PR sotopia-lab/sotopia#356 (2026-11-02, not merged), checked out next to this repo as
`../sotopia/` (commit `4e71ab65`). `judge_official.py` converts our logs and runs it.
EFF there is median-based: per agent, median acquisition round over its desired items (never acquired = rounds + 1),
`EFF = 1 − (median − 1) / (rounds − 1)`. With 3 desired items per agent, one missing item does not change the median
(EFF stays 1.0) and two missing items drop it to 0.0, so EFF is close to binary. CM is a geometric mean, so any component at 0
(e.g. s41 IA) sets CM to 0. IA is the noisiest verdict (92% item agreement between two judges on s3).
The dataset-construction pipeline is open PR sotopia-lab/sotopia#344; the public/private messaging mechanism is already merged in sotopia.

**Supplementary: our own rule-based metrics** (not in the paper; label them as ours when reporting).
The paper assumes perfect delivery: once a message is sent, everyone it was addressed to has it.
Our experiment breaks that assumption, so we need metrics that separate "sent" from "received":

| Our metric | Relation to the paper |
|---|---|
| Knowledge-acquisition rate: share of desired facts that reach the agent who needs them, with the correct value | Not in the paper; closest to the "did they get it" half of EFF, but measured on what the recipient actually received |
| Delivered EFF: earliest turn each desired fact actually reaches its recipient | Receiver-side variant of EFF. Under clean it should roughly match the paper's EFF, which gives a cross-check |
| False-belief rate: whether a corrupted value is later repeated by its recipient | Not in the paper (no corruption there) |

**Which transcript the judge reads (settled 2026-11-02):** the official judge reads the full dialogue (god's-eye view), so under
faults it counts messages some agents never received. We report both: all four metrics on the full transcript (paper setting),
and a received EFF, rerun per agent on that agent's own view. DA, IA and CPV are about what agents said and asked, so they stay
on the full transcript.

## Milestones

| | Milestone | Deliverable | Status |
|---|---|---|---|
| M0 | Confirm `gpt-6-luna` works; choose the judge model | — | ✅ luna works (2026-10-26); judge `gpt-5.2` high, chosen 2026-11-04 after comparing with `gpt-6.1-sol` |
| M1 | Data loader, Basic prompt, stopping rules; one clean episode end to end | `scenario.py`, `agent.py`, `run_episode.py` | ✅ 2026-10-26 |
| M2 | Metrics: rule-based ones first, then the LLM judge (DA, IA, CPV, EFF) using the authors' code | `metrics.py`, `tests/test_metrics.py`, `judge_official.py` | 🟡 rule-based done 2026-10-29; official judge on all 5 scenarios, seed 42 (2026-11-04); corruption check done. **Next**: our metrics from the received-view output, judge variance |
| M3 | Fault channel plus unit tests (seed reproducibility, p=0 matches clean, corruption hits fact values) | `channel.py`, `tests/test_channel.py` | ✅ 2026-10-26 |
| M4 | Pilot: 1 scenario × 4 conditions × 2 seeds, 60-turn cap; read the dialogues by hand; tune p, k, and the turn limit | pilot report | 🟡 s3 seeds 0, 42 (2026-10-29); 5 scenarios × 4 conditions, seed 42, effort high (2026-10-30). **Next**: fix matcher units/dates, repeated clean seeds, pick p / effort |
| M5 | Full run: 200 episodes on slurm, one log per episode | logs | ❌ |
| M6 | Analysis and plots | results report | ❌ |

## Open decisions (yours)

1. ~~Judge model~~ `gpt-5.2` high, the paper's judge (decided 2026-11-04; ~$0.2 per 5-agent episode incl. received EFF). `gpt-6.1-sol`
   agreed on every DA / EFF / CPV verdict on s3 and on 92% of IA items.
2. ~~Whether to ask the authors for their evaluation code~~ Arrived as PR #356 (2026-11-02).
3. Budget, which sets the seed count and whether to add a p sweep.
4. Final scenario list (keep the 5 above, or draw 5 of the 16 at random with a fixed seed).
5. `reasoning_effort` for `gpt-6-luna`. All runs so far sent none (provider default). Since 2026-10-29 settable with `run_episode.py --reasoning-effort`; litellm would silently drop it under sotopia's drop_params=True, so `agent.py` also sends `allowed_openai_params`. Logged as `reasoning_effort`, reasoning tokens in `usage`.
6. ~~Which transcript the judge reads~~ Both (see Metrics). Still open: whether to report our own coverage / mean-round metrics from the received-view output next to the official EFF.
7. The false-belief metric: the string matcher counts "62% vs 81%, needs reconciliation" as repeating the wrong value. Needs a
   repeat-vs-flag check before it is reported (see RESULTS 2026-10-29 v2).
7. Delay timestamping: keep the original send-turn stamp (current behavior, gives agents a clue) or stamp by delivery turn (one-line change).

## Known risks

- **Facts restated in other words.** Agents may paraphrase numbers ("$480,000" becomes "nearly half a million"), so rule-based corruption misses them.
  Measure the hit rate in the pilot; if it is too low, switch to LLM-based fact location and rewriting.
- **Faults may have no effect.** LLMs are good at filling gaps, so check effect size in the pilot.
- **Log format mismatch.** The input data is the original gold set, unchanged. The difference is the output: sotopia's own environment saves
  an `EpisodeLog` (`environment`, `agents`, `messages` by turn, `rewards`, ...) to its store (`~/.sotopia/data`), while our runner writes
  its own JSON (`transcript`, `deliveries`, `views`, `usage`). Resolved 2026-11-02: the official judge reads
  `spec.json` + `transcript_pretty.txt`, not `EpisodeLog`; `judge_official.py` writes both from our logs.
- **Long dialogues.** 5 agents × up to 60 turns makes judging expensive and possibly unstable.

## How to run

```bash
cd sotopia_tom
set -a; source ../../sotopia/.env; set +a   # API keys
# use the sotopia venv's python
python run_episode.py --scenario 3 --condition loss --p 0.3 --seed 0
python -m pytest -q tests
# readable Markdown copy of a log for human review (writes <log>.md next to the JSON)
python render_episode.py outputs/<log>.json
# rule-based metrics (add --audit to print matched snippets for checking)
python metrics.py outputs/m3_smoke/*.json --audit -o outputs/m3_smoke/METRICS.md
# side-by-side fault overview of several logs (turn × recipient grids)
python compare_runs.py outputs/m3_smoke/*.json -o outputs/m3_smoke/OVERVIEW.md
# official judge (PR #356 worktree on the path); reuses metrics already on disk unless --force
PYTHONPATH=../../sotopia python judge_official.py outputs/v2_seed42_high/s3/*.json \
    --judge-model gpt-5.2 --reasoning-effort high --out-dir outputs/v2_seed42_high/s3/judge_gpt-5.2
# item-level agreement between two judge runs on the same logs
python compare_judges.py outputs/v2_seed42_high/s3/judge_gpt-5.2 outputs/v2_seed42_high/s3/judge_gpt-6.1-sol \
    -o outputs/v2_seed42_high/s3/JUDGE_AGREEMENT.md
```
