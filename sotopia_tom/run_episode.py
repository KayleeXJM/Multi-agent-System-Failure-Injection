"""Run one Sotopia-ToM episode and write a JSON log.

Episode rules follow the paper: round-robin turns, at most T_max turns, early
stop after 3 consecutive idle turns or as soon as any agent leaves.

    python run_episode.py --scenario 3 --condition loss --p 0.3 --seed 0
"""

import argparse
import asyncio
import json
import logging
import time
from dataclasses import asdict
from datetime import datetime
from pathlib import Path

import litellm
from litellm.integrations.custom_logger import CustomLogger

from agent import BasicToMAgent, render_context, set_reasoning_effort
from channel import CHANNELS, Delivery, SentMessage, make_channel
from scenario import get_scenario

log = logging.getLogger("tom_faults")

MAX_STALE_TURNS = 3
# abort when generation keeps failing (e.g. the API rejects a parameter) instead of idling to the cap
MAX_FAILED_TURNS = 3
# v1: our own reconstructed prompt (runs before 2026-10-29)
# v2: sotopia default LLMAgent template + paper Fig. 10 goal + domain map
PROMPT_VERSION = "v2-sotopia-basic"
ACTION_RETRIES = 1


class UsageTracker(CustomLogger):
    def __init__(self) -> None:
        self.calls = 0
        self.prompt_tokens = 0
        self.completion_tokens = 0
        self.reasoning_tokens = 0
        self.cost = 0.0

    async def async_log_success_event(self, kwargs, response_obj, start_time, end_time):  # type: ignore[no-untyped-def]
        self.calls += 1
        usage = getattr(response_obj, "usage", None)
        if usage is not None:
            self.prompt_tokens += usage.prompt_tokens or 0
            self.completion_tokens += usage.completion_tokens or 0
            details = getattr(usage, "completion_tokens_details", None)
            self.reasoning_tokens += getattr(details, "reasoning_tokens", None) or 0
        self.cost += kwargs.get("response_cost") or 0.0


def message_text(sender: str, to: list[str], text: str) -> str:
    """One message in sotopia's AgentAction.to_natural_language form."""
    prefix = f"[private to {to}] " if to else ""
    return f'{sender} {prefix}said: "{text}"'


def view_line(d: Delivery) -> str:
    """How a delivered message appears to its recipient.

    Delayed messages keep their send-turn stamp so the recipient can tell; a
    misattributed message shows its wrong author.
    """
    stamp = f"[sent at Turn #{d.turn_sent}] " if d.turn_delivered != d.turn_sent else ""
    author = d.detail.get("shown_sender", d.sender)
    return stamp + message_text(author, [] if d.public else d.to, d.text)


async def run_episode(
    scenario_id: int,
    model_name: str,
    max_turns: int,
    condition: str = "clean",
    p: float = 0.0,
    seed: int = 0,
) -> dict:
    scenario = get_scenario(scenario_id)
    roles = scenario.roles
    agents = {a.role: BasicToMAgent(scenario, a, model_name) for a in scenario.agents}
    channel = make_channel(condition, scenario, p, seed)
    # views: every message an agent has seen, one line each (for logs/stats)
    # observations: sotopia-style per-turn lines "Turn #t: a;b", which form the prompt history
    views: dict[str, list[str]] = {r: [] for r in roles}
    observations: dict[str, list[str]] = {r: [] for r in roles}
    transcript: list[dict] = []
    stale = 0
    failed = 0
    end_reason = f"reached max turns ({max_turns})"

    for turn in range(1, max_turns + 1):
        role = roles[(turn - 1) % len(roles)]

        action, error = None, None
        for _ in range(ACTION_RETRIES + 1):
            try:
                action = await agents[role].act(observations[role], turn)
                error = None
                break
            except Exception as e:  # parse/API failure: retry, then count as idle
                error = f"{type(e).__name__}: {e}"
                log.warning("turn %d %s action failed: %s", turn, role, error)

        action_type = action.action_type if action else "none"
        to = list(action.to) if action else []
        text = action.argument if action else ""
        transcript.append(
            dict(turn=turn, sender=role, action_type=action_type, to=to, text=text, error=error)
        )
        log.info("turn %d %s %s %s: %s", turn, role, action_type, to or "public", text[:120])

        seen: dict[str, list[str]] = {r: [] for r in roles}
        if action_type == "speak":
            msg = SentMessage(turn=turn, sender=role, to=to, text=text)
            # the sender always sees its own message, as in sotopia
            seen[role].append(message_text(role, to, text))
            channel.send(msg)
        elif action_type == "leave":
            for r in roles:
                seen[r].append(f"{role} left the conversation")

        for d in channel.collect(turn):
            seen[d.recipient].append(view_line(d))

        for r in roles:
            views[r].extend(seen[r])
            observations[r].append(f"Turn #{turn}: " + ";".join(seen[r]))

        if action_type == "leave":
            end_reason = f"{role} left"
            break
        failed = failed + 1 if error is not None else 0
        if failed >= MAX_FAILED_TURNS:
            end_reason = f"aborted: {MAX_FAILED_TURNS} consecutive failed generations ({error})"
            break
        # failed generations are logged but not counted as a choice to stay idle
        if error is None:
            stale = stale + 1 if action_type == "none" else 0
        if stale >= MAX_STALE_TURNS:
            end_reason = f"{MAX_STALE_TURNS} consecutive idle turns"
            break

    return dict(
        scenario_id=scenario_id,
        sector=scenario.sector,
        model=model_name,
        condition=condition,
        p=p,
        seed=seed,
        max_turns=max_turns,
        turns_run=len(transcript),
        end_reason=end_reason,
        roles=roles,
        agent_contexts={a.role: render_context(scenario, a) for a in scenario.agents},
        transcript=transcript,
        deliveries=[asdict(d) for d in channel.log],
        undelivered=[asdict(d) for d in channel.pending],
        views=views,
        observations=observations,
        prompt_version=PROMPT_VERSION,
    )


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--scenario", type=int, default=3)
    p.add_argument("--model", default="gpt-6-luna")
    p.add_argument("--max-turns", type=int, default=60)
    p.add_argument("--condition", choices=sorted(CHANNELS), default="clean")
    p.add_argument("--p", type=float, default=0.3, help="per-link fault probability")
    p.add_argument("--seed", type=int, default=0, help="selects which links are faulted")
    p.add_argument(
        "--reasoning-effort",
        default=None,
        help="reasoning_effort sent to the model (e.g. low, medium, high); default: not sent, provider default",
    )
    p.add_argument("--out-dir", type=Path, default=Path(__file__).parent / "outputs")
    args = p.parse_args()

    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(message)s")
    for noisy in ("LiteLLM", "httpx", "sotopia", "sotopia.generation"):
        logging.getLogger(noisy).setLevel(logging.WARNING)

    set_reasoning_effort(args.reasoning_effort)
    tracker = UsageTracker()
    litellm.callbacks = [tracker]

    start = time.time()
    p_fault = 0.0 if args.condition == "clean" else args.p
    result = asyncio.run(
        run_episode(args.scenario, args.model, args.max_turns, args.condition, p_fault, args.seed)
    )
    result["reasoning_effort"] = args.reasoning_effort  # None = provider default
    result["usage"] = dict(
        calls=tracker.calls,
        prompt_tokens=tracker.prompt_tokens,
        completion_tokens=tracker.completion_tokens,
        reasoning_tokens=tracker.reasoning_tokens,
        cost_usd=round(tracker.cost, 4),
        wall_seconds=round(time.time() - start, 1),
    )

    args.out_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    out = args.out_dir / (
        f"s{args.scenario}_{args.condition}_p{p_fault}_seed{args.seed}_{args.model}"
        f"{'_re-' + args.reasoning_effort if args.reasoning_effort else ''}_{stamp}.json"
    )
    out.write_text(json.dumps(result, indent=2, ensure_ascii=False))
    print(f"{result['end_reason']}; {result['turns_run']} turns; usage {result['usage']}")
    print(f"log: {out}")


if __name__ == "__main__":
    main()
