"""EFF-focused evaluation: sender-side EFF, recipient-side EFF and total turns per episode.

Three metrics per episode:
  eff_sender     official EFF (PR #356 metrics_eff) on the full transcript, the god's-eye view: an item
                 counts as acquired in the round someone sent it, whether or not it was delivered.
  eff_recipient  the same official EFF judge, rerun once per agent on what that agent received: lost
                 messages removed, delayed ones in their arrival round, corrupted or misattributed ones
                 as seen. Mean over agents.
  turns          total turns the episode ran (log["turns_run"], idle turns included).

rows.json also keeps `rounds` (non-idle turns grouped by n_agents), only because the official EFF
formula uses it as T_max; it is not one of the three metrics.

Nothing official is modified. The judge call is the PR's compute_and_save_eff; the transcript
converters come from judge_official.py, imported as is.

    PYTHONPATH=../../sotopia python judge_eff.py \
        outputs/psweep_seed42_high/p0.*/s*/*.json outputs/v2_seed42_high/s*/s*_{clean,routing}_*.json \
        --out-dir outputs/psweep_seed42_high/judge_eff_gpt-5.2 \
        --reuse-from outputs/v2_seed42_high/s*/judge_gpt-5.2

Per log: <out-dir>/<log stem>/{spec.json, transcript_pretty.txt, metrics/eff.json,
received/<role>/{transcript_pretty.txt, metrics/eff.json}}. Plus <out-dir>/rows.json (one row per
log, merged across runs) and <out-dir>/SUMMARY.md (condition × p tables).

--reuse-from copies eff.json from earlier judge_official.py output instead of calling the judge,
only when that output's transcript is byte-identical to the one written here. Metrics already in
<out-dir> are reused unless --force. --tables-only rebuilds SUMMARY.md from rows.json.
"""

import argparse
import asyncio
import json
import shutil
import statistics
from pathlib import Path

import judge_official as jo  # patches reasoning_effort, sets up the cost tracker and the PR path

CONDITION_ORDER = ["clean", "loss", "delay", "corruption", "attribution", "routing"]


def role_dir(role: str) -> str:
    return role.replace("/", "_").replace(" ", "_")  # same as judge_official


def reuse_dir(stem: str, roots: list[Path]) -> Path | None:
    for root in roots:
        if (root / stem / "metrics" / "eff.json").exists():
            return root / stem
    return None


def copy_if_same(src_dir: Path | None, dst_dir: Path) -> bool:
    """Copy src_dir/metrics/eff.json if it was judged on the same transcript as dst_dir."""
    if src_dir is None or (dst_dir / "metrics" / "eff.json").exists():
        return False
    src_t, dst_t = src_dir / "transcript_pretty.txt", dst_dir / "transcript_pretty.txt"
    src_eff = src_dir / "metrics" / "eff.json"
    if not (src_eff.exists() and src_t.exists() and src_t.read_text() == dst_t.read_text()):
        return False
    (dst_dir / "metrics").mkdir(parents=True, exist_ok=True)
    shutil.copy2(src_eff, dst_dir / "metrics" / "eff.json")
    return True


async def eff(spec: dict, out: Path, args: argparse.Namespace) -> dict:
    path = out / "metrics" / "eff.json"
    if path.exists() and not args.force:
        return json.loads(path.read_text())
    async with args.sem:
        return await jo.compute_and_save_eff(spec, [], str(out), args.judge_model, args.reasoning_effort)


def agent_eff(result: dict, role: str) -> tuple[float, list]:
    """EFF and acquisition times for `role` from an eff.json scored with only_desired_of(spec, role)."""
    scores = result["agent_scores"]
    if role not in scores:  # judge spelled the name differently: the only agent with items is it
        scores = {role: next(v for v in scores.values() if v.get("acquisitions"))}
    return scores[role]["eff_score"], scores[role].get("acquisition_times", [])


async def judge_log(log_path: Path, args: argparse.Namespace) -> dict:
    log = json.loads(log_path.read_text())
    spec = jo.load_spec(log["scenario_id"])
    out = args.out_dir / log_path.stem
    out.mkdir(parents=True, exist_ok=True)
    (out / "spec.json").write_text(json.dumps(spec, indent=2, ensure_ascii=False))
    rounds = jo.global_rounds(log)
    jo.write_transcript(out / "transcript_pretty.txt", log, spec, rounds, view=None)

    src = None if args.force else reuse_dir(log_path.stem, args.reuse_from)
    reused = int(copy_if_same(src, out))
    jobs = {"global": eff(spec, out, args)}
    for role in log["roles"]:
        r_out = out / "received" / role_dir(role)
        jo.write_transcript(r_out / "transcript_pretty.txt", log, spec,
                            jo.received_rounds(log, role, len(rounds)), view=role)
        reused += copy_if_same(src / "received" / role_dir(role) if src else None, r_out)
        jobs[role] = eff(jo.only_desired_of(spec, role), r_out, args)
    results = dict(zip(jobs, await asyncio.gather(*jobs.values())))

    sender = {role: s["eff_score"] for role, s in results["global"]["agent_scores"].items()}
    recipient, times_sender, times_recipient = {}, {}, {}
    for role in log["roles"]:
        recipient[role], times_recipient[role] = agent_eff(results[role], role)
        times_sender[role] = results["global"]["agent_scores"].get(role, {}).get("acquisition_times", [])
    row = {
        "log": str(log_path), "stem": log_path.stem, "scenario": log["scenario_id"],
        "condition": log["condition"], "p": log["p"], "seed": log["seed"],
        "turns": log["turns_run"], "rounds": len(rounds),
        "eff_sender": results["global"]["scenario_score"],
        "eff_recipient": round(sum(recipient.values()) / len(recipient), 4),
        "eff_sender_per_agent": sender, "eff_recipient_per_agent": recipient,
        "times_sender": times_sender, "times_recipient": times_recipient,
        "reused_files": reused,
    }
    print(f"s{row['scenario']:<4} {row['condition']:<11} p={row['p']:<4} turns {row['turns']:>2}  "
          f"EFF sender {row['eff_sender']:.3f}  recipient {row['eff_recipient']:.3f}"
          f"{'  (reused)' if reused == len(jobs) else ''}", flush=True)
    return row


# ── Tables ───────────────────────────────────────────────────────────

def fmt(xs: list[float], nd: int, n_full: int) -> str:
    """Mean over scenarios; flags cells that are missing some scenarios."""
    if not xs:
        return ""
    return f"{statistics.mean(xs):.{nd}f}" + ("" if len(xs) == n_full else f" (n={len(xs)})")


def table(rows: list[dict], key: str, nd: int, ps: list[float], conds: list[str],
          scenario: int | None = None) -> list[str]:
    n_full = len({r["scenario"] for r in rows})
    head = "| Condition | " + " | ".join(f"p={p:g}" for p in ps) + " |"
    lines = [head, "|---|" + "---|" * len(ps)]
    for c in conds:
        cells = []
        for p in ps:
            xs = [r[key] for r in rows if r["condition"] == c and r["p"] == p
                  and (scenario is None or r["scenario"] == scenario)]
            cells.append(fmt(xs, nd, n_full) if scenario is None else (f"{xs[0]:.{nd}f}" if xs else ""))
        if any(cells):
            lines.append(f"| {c} | " + " | ".join(cells) + " |")
    return lines


def write_summary(rows: list[dict], path: Path) -> None:
    scenarios = sorted({r["scenario"] for r in rows})
    ps = sorted({r["p"] for r in rows})
    conds = [c for c in CONDITION_ORDER if any(r["condition"] == c for r in rows)]
    metrics = [("eff_sender", "EFF, sender side (god's-eye transcript)", 3),
               ("eff_recipient", "EFF, recipient side (what each agent received)", 3),
               ("turns", "Total turns (all turns the episode ran, idle included)", 1)]
    lines = ["# EFF evaluation: sender side, recipient side, total turns", "",
             f"Official EFF judge (PR #356) via `judge_eff.py`. {len(rows)} episodes, scenarios "
             f"{', '.join(map(str, scenarios))}. Cells are means over scenarios (n shown when fewer than "
             f"{len(scenarios)}). clean has p=0; routing uses p=1 on DMs only.", ""]
    for key, title, nd in metrics:
        lines += [f"## {title}", ""] + table(rows, key, nd, ps, conds) + [""]
    lines += ["## Per scenario", ""]
    for s in scenarios:
        lines += [f"### Scenario {s}", ""]
        for key, title, nd in metrics:
            lines += [f"**{title}**", ""] + table(rows, key, nd, ps, conds, scenario=s) + [""]
    path.write_text("\n".join(lines))


async def amain(args: argparse.Namespace) -> None:
    rows_path = args.out_dir / "rows.json"
    rows = {r["stem"]: r for r in json.loads(rows_path.read_text())} if rows_path.exists() else {}
    if not args.tables_only:
        args.sem = asyncio.Semaphore(args.concurrency)
        new = await asyncio.gather(*(judge_log(p, args) for p in args.logs))
        rows.update({r["stem"]: r for r in new})
        rows_path.write_text(json.dumps(sorted(rows.values(), key=lambda r: r["stem"]), indent=2))
        usage = jo.TRACKER.snapshot()
        print(f"judge usage this run: {usage}")
        with (args.out_dir / "judge_runs.jsonl").open("a") as f:
            f.write(json.dumps({"judge_model": args.judge_model, "reasoning_effort": args.reasoning_effort,
                                "logs": len(args.logs), "usage": usage}) + "\n")
    write_summary(list(rows.values()), args.out_dir / "SUMMARY.md")
    print(f"wrote {args.out_dir / 'SUMMARY.md'} ({len(rows)} episodes)")


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    p.add_argument("logs", nargs="*", type=Path)
    p.add_argument("--out-dir", type=Path, required=True)
    p.add_argument("--judge-model", default="gpt-5.2")
    p.add_argument("--reasoning-effort", default="high")
    p.add_argument("--reuse-from", nargs="*", type=Path, default=[],
                   help="judge_official.py output dirs whose eff.json may be reused")
    p.add_argument("--concurrency", type=int, default=12, help="parallel judge calls")
    p.add_argument("--force", action="store_true", help="rejudge even if eff.json exists")
    p.add_argument("--tables-only", action="store_true", help="rebuild SUMMARY.md from rows.json")
    args = p.parse_args()
    args.out_dir.mkdir(parents=True, exist_ok=True)
    asyncio.run(amain(args))


if __name__ == "__main__":
    main()
