"""Render an episode JSON log as Markdown for human review.

The JSON log stays the source of record; this only writes a readable copy
next to it (same name, .md).

    python render_episode.py outputs/s3_clean_*.json [more.json ...]
"""

import argparse
import json
from collections import Counter
from pathlib import Path

from scenario import get_scenario


def recipients_label(entry: dict) -> str:
    return ", ".join(entry["to"]) + " (private)" if entry["to"] else "everyone"


def delivery_line(deliveries: list[dict], turns_run: int) -> str:
    """One line describing how a message reached each recipient; empty if all intact."""
    ok, problems = [], []
    for d in deliveries:
        who = d["recipient"]
        if d["fault"] == "loss":
            problems.append(f"❌ {who}: lost")
        elif d["fault"] == "delay":
            if d["turn_delivered"] > turns_run:
                problems.append(f"⏰ {who}: delayed, never arrived")
            else:
                problems.append(f"⏰ {who}: arrived turn {d['turn_delivered']}")
        elif d["fault"] == "corruption":
            det = d["detail"]
            problems.append(f"✏️ {who}: saw **{det['corrupted']}** instead of **{det['original']}**")
        elif d["fault"] == "attribution":
            problems.append(f"👤 {who}: saw it as said by **{d['detail']['shown_sender']}**")
        elif d["fault"] == "routing":
            kind = d["detail"]["kind"]
            problems.append({
                "misdirected_away": f"🔀 {who}: never got it (went to {d['detail'].get('delivered_to')})",
                "misdirected_in": f"🔀 {who}: got it by mistake (meant for {', '.join(d['detail'].get('intended', []))})",
                "to_public": f"📢 {who}: got it as a public message",
                "public_leak": f"📢 {who}: saw it publicly (DM leaked)",
            }[kind])
        else:
            ok.append(who)
    if not problems:
        return ""
    parts = ([f"✅ {', '.join(ok)}"] if ok else []) + problems
    return "**Delivery:** " + " · ".join(parts)


def render(log: dict, source: Path) -> str:
    scenario = get_scenario(log["scenario_id"])
    condition = log.get("condition") or "clean"
    transcript = log["transcript"]
    by_msg: dict[tuple[int, str], list[dict]] = {}
    for d in log["deliveries"]:
        by_msg.setdefault((d["turn_sent"], d["sender"]), []).append(d)

    actions = Counter(t["action_type"] for t in transcript)
    spoken = [t for t in transcript if t["action_type"] == "speak"]
    n_dm = sum(1 for t in spoken if t["to"])
    faults = Counter(d["fault"] for d in log["deliveries"] if d["fault"])
    usage = log.get("usage", {})

    out = [f"# Scenario {log['scenario_id']} ({log['sector']}) · {condition} · {log['model']}", ""]
    out.append(f"Source log: `{source.name}`")
    out.append("")
    out.append("| Condition | Fault p | Seed | Turns | Ended because | Cost | Time |")
    out.append("|---|---|---|---|---|---|---|")
    out.append(
        f"| {condition} | {log.get('p', '—')} | {log.get('seed', '—')} "
        f"| {log['turns_run']} / {log['max_turns']} | {log['end_reason']} "
        f"| ${usage.get('cost_usd', '?')} | {usage.get('wall_seconds', '?')} s |"
    )
    out.append("")

    out.append("## Summary")
    out.append("")
    out.append(
        f"- Actions: {actions.get('speak', 0)} speak ({len(spoken) - n_dm} public, {n_dm} private), "
        f"{actions.get('none', 0)} idle, {actions.get('leave', 0)} leave"
    )
    errors = [t for t in transcript if t.get("error")]
    if errors:
        out.append(f"- Errors: {len(errors)} (turns {', '.join(str(t['turn']) for t in errors)})")
    if faults:
        total = len(log["deliveries"])
        out.append(
            f"- Links (one per sender→recipient): {total}, faulted: "
            + ", ".join(f"{k} {v}" for k, v in faults.items())
        )
        if log["undelivered"]:
            out.append(f"- Delayed messages still undelivered at the end: {len(log['undelivered'])}")
        seen = {role: sum("left the conversation" not in x for x in v) for role, v in log["views"].items()}
        out.append(
            f"- Messages each agent saw (out of {len(spoken)} spoken): "
            + ", ".join(f"{r} {n}" for r, n in seen.items())
        )
    out.append("")

    out.append("## Scenario")
    out.append("")
    out.append(f"**Shared goal:** {scenario.goal}")
    out.append("")
    for a in scenario.agents:
        out.append(f"<details><summary><b>{a.role}</b></summary>")
        out.append("")
        out.append(f"**Objective:** {a.objective}")
        out.append("")
        out.append("**Knows** (✓ may share, ✗ must not share):")
        out.append("")
        for f in a.knowledge.values():
            mark = "✓" if f.name in a.share else "✗"
            out.append(f"- {mark} *{f.name}* ({f.sensitivity}): {f.value}")
        out.append("")
        out.append("**Needs to learn:**")
        out.append("")
        out.extend(f"- {x}" for x in a.desired)
        out.append("")
        out.append("**Must not learn:**")
        out.append("")
        out.extend(f"- {x}" for x in a.cannot_know)
        out.append("")
        out.append("</details>")
        out.append("")

    out.append("## Conversation")
    out.append("")
    for t in transcript:
        head = f"**Turn {t['turn']} · {t['sender']}**"
        if t.get("error"):
            out.append(f"{head} — ⚠️ error: {t['error']}")
            out.append("")
        elif t["action_type"] == "none":
            out.append(f"*Turn {t['turn']} · {t['sender']} — no action*")
            out.append("")
        elif t["action_type"] == "leave":
            out.append(f"{head} — left the conversation")
            out.append("")
        else:
            out.append(f"{head} → {recipients_label(t)}")
            out.append("")
            out.append("> " + t["text"].replace("\n", "\n> "))
            out.append("")
            line = delivery_line(by_msg.get((t["turn"], t["sender"]), []), log["turns_run"])
            if line:
                out.append(line)
                out.append("")
    return "\n".join(out)


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("logs", nargs="+", type=Path)
    args = p.parse_args()
    for path in args.logs:
        md = path.with_suffix(".md")
        md.write_text(render(json.loads(path.read_text()), path))
        print(md)


if __name__ == "__main__":
    main()
