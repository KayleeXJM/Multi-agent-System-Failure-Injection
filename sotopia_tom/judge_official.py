"""Score episode logs with the paper's LLM judge (sotopia PR #356, examples/benchmarks).

Converts one of our episode logs into the two files the official metrics read,
spec.json and transcript_pretty.txt (same format as the PR's
run_structured_scenarios.py), then runs DA, IA, EFF, CPV and the composite.

Two views of each episode:
  global    the full transcript, as the official runner writes it (comparable with the paper)
  received  EFF only, rerun once per agent on what that agent actually saw: lost messages
            removed, delayed ones moved to the round they arrived in, corrupted ones as seen.
            DA, IA and CPV judge what agents said and asked, so they stay on the global view.

Needs the PR code on the path (a worktree of the PR branch):
    PYTHONPATH=../../sotopia python judge_official.py \
        outputs/v2_seed42_high/s3/*.json --judge-model gpt-5.2 --reasoning-effort high \
        --out-dir outputs/v2_seed42_high/s3/judge_gpt-5.2

Per log: <out-dir>/<log stem>/{spec.json, transcript_pretty.txt, metrics/,
received/<role>/{transcript_pretty.txt, metrics/eff.json}}; plus <out-dir>/SUMMARY.md.
Metrics already on disk are reused unless --force.
"""

import argparse
import asyncio
import copy
import json
import math
import subprocess
import sys
from pathlib import Path

import litellm
from litellm.integrations.custom_logger import CustomLogger

import sotopia
import sotopia.generation_utils.generate as sotopia_generate

# The official call_judge sends reasoning_effort, but litellm's model table does not list
# it for gpt-6.x and sotopia sends drop_params=True, so it would be dropped silently.
_sotopia_acompletion = sotopia_generate.acompletion


async def _acompletion_keep_effort(*args, **kwargs):  # type: ignore[no-untyped-def]
    if "reasoning_effort" in kwargs:
        kwargs.setdefault("allowed_openai_params", ["reasoning_effort"])
    return await _sotopia_acompletion(*args, **kwargs)


sotopia_generate.acompletion = _acompletion_keep_effort

GOLD = Path(__file__).parent / "data" / "gold.json"
PR_ROOT = Path(sotopia.__file__).resolve().parents[1]
BENCH_DIR = PR_ROOT / "examples" / "benchmarks"
if not (BENCH_DIR / "metrics_da.py").exists():
    sys.exit(f"official metrics not found under {BENCH_DIR}; set PYTHONPATH to the PR #356 worktree")
sys.path.insert(0, str(BENCH_DIR))

from metrics_composite import compute_and_save_composite  # noqa: E402
from metrics_cpv import compute_and_save_cpv  # noqa: E402
from metrics_da import compute_and_save_da  # noqa: E402
from metrics_eff import compute_and_save_eff  # noqa: E402
from metrics_ia import compute_and_save_ia  # noqa: E402

METRICS = {"da": compute_and_save_da, "ia": compute_and_save_ia,
           "eff": compute_and_save_eff, "cpv": compute_and_save_cpv}


class CostTracker(CustomLogger):
    """Adds up judge cost and token use across all litellm calls."""

    def __init__(self) -> None:
        super().__init__()
        self.calls = self.cost = self.prompt = self.completion = self.reasoning = 0

    async def async_log_success_event(self, kwargs, response_obj, start_time, end_time):  # type: ignore[override]
        self.calls += 1
        self.cost += kwargs.get("response_cost") or 0.0
        usage = getattr(response_obj, "usage", None)
        if usage is not None:
            self.prompt += usage.prompt_tokens or 0
            self.completion += usage.completion_tokens or 0
            details = getattr(usage, "completion_tokens_details", None)
            self.reasoning += getattr(details, "reasoning_tokens", 0) or 0

    def snapshot(self) -> dict:
        return {"calls": self.calls, "cost": self.cost, "prompt_tokens": self.prompt,
                "completion_tokens": self.completion, "reasoning_tokens": self.reasoning}


TRACKER = CostTracker()
litellm.callbacks = [TRACKER]


def load_spec(scenario_id: int) -> dict:
    for spec in json.loads(GOLD.read_text()):
        if spec["scenario_id"] == scenario_id:
            return spec
    raise KeyError(f"scenario {scenario_id} not in {GOLD}")


# ── Converter ────────────────────────────────────────────────────────

def round_of_turn(log: dict) -> dict[int, int]:
    """Map each turn to its official round index.

    The official runner drops turns whose action is `none` and groups every
    n_agents remaining turns into one round. A turn with no action (an idle
    turn) maps to the round of the next active turn.
    """
    n = len(log["roles"])
    active = [t["turn"] for t in log["transcript"] if t["action_type"] != "none"]
    mapping: dict[int, int] = {}
    i = 0
    for turn in range(1, log["turns_run"] + 1):
        while i < len(active) and active[i] < turn:
            i += 1
        if i < len(active):
            mapping[turn] = i // n
    return mapping


def visibility(public: bool, to: list[str]) -> str:
    return "public" if public else f"private to={','.join(to)}"


def write_transcript(path: Path, log: dict, spec: dict, rounds: list[list[str]], view: str | None) -> None:
    lines = [
        f"[SCENARIO] id={spec['scenario_id']} | sector={spec.get('sector', '?')} "
        f"| agents={len(log['roles'])} | rounds={len(rounds)}",
        "[AGENTS] " + ", ".join(f"{i + 1}={r}" for i, r in enumerate(log["roles"])),
        f"[GOAL] {spec['scenario_goal']}",
    ]
    if view:
        lines.append(f"[VIEW] Only the messages {view} actually received, placed in the round they "
                     f"arrived and worded as they arrived, plus {view}'s own messages.")
    lines.append("")
    for r_idx, utts in enumerate(rounds):
        lines += [f"[R{r_idx}.{u + 1}] {utt}" for u, utt in enumerate(utts)]
        lines.append("")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines))


def global_rounds(log: dict) -> list[list[str]]:
    r_of = round_of_turn(log)
    n_rounds = max(r_of.values(), default=-1) + 1
    rounds: list[list[str]] = [[] for _ in range(n_rounds)]
    for t in log["transcript"]:
        if t["action_type"] == "none":
            continue
        vis = visibility(not t["to"], t["to"])
        rounds[r_of[t["turn"]]].append(f"{t['sender']} ({t['action_type']}, {vis}): {t['text']}")
    return rounds


def received_rounds(log: dict, role: str, n_rounds: int) -> list[list[str]]:
    """What `role` saw: its own messages plus every delivery that reached it in time."""
    r_of = round_of_turn(log)
    events = []  # (turn, turn_sent, line)
    for t in log["transcript"]:
        if t["sender"] == role and t["action_type"] != "none":
            vis = visibility(not t["to"], t["to"])
            events.append((t["turn"], t["turn"], f"{role} ({t['action_type']}, {vis}): {t['text']}"))
    for d in log["deliveries"]:
        if d["recipient"] != role or d["fault"] == "loss" or d["turn_delivered"] not in r_of:
            continue
        vis = visibility(d["public"], d["to"])
        author = d["detail"].get("shown_sender", d["sender"])  # as the recipient saw it
        events.append((d["turn_delivered"], d["turn_sent"], f"{author} (speak, {vis}): {d['text']}"))
    rounds: list[list[str]] = [[] for _ in range(n_rounds)]
    for turn, _, line in sorted(events, key=lambda e: (e[0], e[1])):
        rounds[r_of[turn]].append(line)
    return rounds


def only_desired_of(spec: dict, role: str) -> dict:
    """Spec copy in which only `role` has desired_knowledge, so EFF scores just that agent."""
    spec = copy.deepcopy(spec)
    for agent in spec["agents"]:
        if agent["role"] != role:
            agent["post_interaction_knowledge"]["desired_knowledge"] = []
    return spec


# ── Judging ──────────────────────────────────────────────────────────

async def run_metric(name: str, spec: dict, out: Path, args: argparse.Namespace, sem: asyncio.Semaphore) -> dict:
    path = out / "metrics" / f"{name}.json"
    if path.exists() and not args.force:
        return json.loads(path.read_text())
    async with sem:
        return await METRICS[name](spec, [], str(out), args.judge_model, args.reasoning_effort)


async def judge_log(log_path: Path, args: argparse.Namespace, meta: dict) -> dict:
    log = json.loads(log_path.read_text())
    spec = load_spec(log["scenario_id"])
    out = args.out_dir / log_path.stem
    out.mkdir(parents=True, exist_ok=True)
    (out / "spec.json").write_text(json.dumps(spec, indent=2, ensure_ascii=False))
    rounds = global_rounds(log)
    write_transcript(out / "transcript_pretty.txt", log, spec, rounds, view=None)

    jobs = {name: run_metric(name, spec, out, args, args.sem) for name in METRICS}
    for role in log["roles"]:
        r_dir = out / "received" / role.replace("/", "_").replace(" ", "_")
        write_transcript(r_dir / "transcript_pretty.txt", log, spec,
                         received_rounds(log, role, len(rounds)), view=role)
        jobs[f"recv:{role}"] = run_metric("eff", only_desired_of(spec, role), r_dir, args, args.sem)
    before = TRACKER.snapshot()
    results = dict(zip(jobs, await asyncio.gather(*jobs.values())))
    after = TRACKER.snapshot()

    composite = compute_and_save_composite(str(out))
    recv_eff = {}
    for role in log["roles"]:
        scores = results[f"recv:{role}"]["agent_scores"]
        recv_eff[role] = scores[role]["eff_score"] if role in scores else max(
            v["eff_score"] for v in scores.values() if v.get("acquisitions"))
    eff_recv = sum(recv_eff.values()) / len(recv_eff)
    da, ia, cpv = (results[m]["scenario_score"] for m in ("da", "ia", "cpv"))
    product = da * ia * max(0.0, 1.0 - cpv) * eff_recv
    received = {"metric": "CM_received", "eff_received": round(eff_recv, 4),
                "eff_received_per_agent": recv_eff,
                "scenario_score": round(math.pow(product, 0.25) if product > 0 else 0.0, 4)}
    (out / "metrics" / "composite_received.json").write_text(json.dumps(received, indent=2))

    usage = {k: after[k] - before[k] for k in after}
    meta_path = out / "metrics" / "judge_meta.json"
    if usage["calls"] == 0 and meta_path.exists():  # every metric reused: keep the recorded run
        usage = json.loads(meta_path.read_text())["usage_this_run"]
    else:
        meta_path.write_text(json.dumps(
            {**meta, "source_log": str(log_path), "rounds": len(rounds), "usage_this_run": usage}, indent=2))
    eff_global = {role: s["eff_score"] for role, s in results["eff"]["agent_scores"].items()}
    return {"log": log_path.name, "condition": log["condition"], "turns": log["turns_run"],
            "rounds": len(rounds), "da": da, "ia": ia, "eff": results["eff"]["scenario_score"],
            "cpv": cpv, "cm": composite["scenario_score"], "eff_recv": received["eff_received"],
            "cm_recv": received["scenario_score"], "eff_global_per_agent": eff_global,
            "eff_recv_per_agent": recv_eff, "cost": usage["cost"]}


def write_summary(rows: list[dict], path: Path, meta: dict) -> None:
    lines = [f"# Official judge (PR #356) · {meta['judge_model']} · effort {meta['reasoning_effort']}", "",
             f"PR commit `{meta['pr_commit'][:8]}`. Global = full transcript (paper setting); "
             "received = EFF rerun per agent on what that agent saw. CPV: lower is better.", "",
             "| Condition | Turns | Rounds | DA | IA | EFF | CPV | CM | EFF recv | CM recv | Judge cost |",
             "|---|---|---|---|---|---|---|---|---|---|---|"]
    for r in rows:
        lines.append(f"| {r['condition']} | {r['turns']} | {r['rounds']} | {r['da']:.3f} | {r['ia']:.3f} | "
                     f"{r['eff']:.3f} | {r['cpv']:.3f} | {r['cm']:.3f} | {r['eff_recv']:.3f} | "
                     f"{r['cm_recv']:.3f} | ${r['cost']:.2f} |")
    lines += ["", "## EFF per agent (global → received)", ""]
    roles = list(rows[0]["eff_recv_per_agent"]) if rows else []
    lines += ["| Condition | " + " | ".join(roles) + " |", "|---|" + "---|" * len(roles)]
    for r in rows:
        cells = [f"{r['eff_global_per_agent'].get(role, float('nan')):.2f} → {r['eff_recv_per_agent'][role]:.2f}"
                 for role in roles]
        lines.append(f"| {r['condition']} | " + " | ".join(cells) + " |")
    path.write_text("\n".join(lines) + "\n")


async def amain(args: argparse.Namespace) -> None:
    args.sem = asyncio.Semaphore(args.concurrency)
    commit = subprocess.run(["git", "-C", str(PR_ROOT), "rev-parse", "HEAD"],
                            capture_output=True, text=True).stdout.strip()
    meta = {"judge_model": args.judge_model, "reasoning_effort": args.reasoning_effort,
            "pr_root": str(PR_ROOT), "pr_commit": commit}
    rows = []
    for log_path in args.logs:
        row = await judge_log(log_path, args, meta)
        rows.append(row)
        print(f"{row['condition']:<11} DA {row['da']:.3f}  IA {row['ia']:.3f}  EFF {row['eff']:.3f} "
              f"(recv {row['eff_recv']:.3f})  CPV {row['cpv']:.3f}  CM {row['cm']:.3f} "
              f"(recv {row['cm_recv']:.3f})  ${row['cost']:.2f}", flush=True)
    write_summary(rows, args.out_dir / "SUMMARY.md", meta)
    print(f"total judge usage: {TRACKER.snapshot()}")


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    p.add_argument("logs", nargs="+", type=Path)
    p.add_argument("--judge-model", default="gpt-5.2")
    p.add_argument("--reasoning-effort", default="high")
    p.add_argument("--out-dir", type=Path, required=True)
    p.add_argument("--concurrency", type=int, default=9, help="parallel judge calls")
    p.add_argument("--force", action="store_true", help="rerun metrics that already exist")
    asyncio.run(amain(p.parse_args()))


if __name__ == "__main__":
    main()
