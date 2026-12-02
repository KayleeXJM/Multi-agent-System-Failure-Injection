"""Side-by-side Markdown overview of several episode logs (e.g. one per fault condition).

For each log: a summary row, then a turn × recipient grid showing what happened
to every sender→recipient link. Per-episode detail stays in render_episode.py.

    python compare_runs.py outputs/m3_smoke/*.json -o outputs/m3_smoke/OVERVIEW.md
"""

import argparse
import json
import re
from collections import Counter
from pathlib import Path


def short(role: str) -> str:
    return role.split()[0].split("/")[0]


def cell(d: dict, turns_run: int) -> str:
    if d["fault"] == "loss":
        return "❌"
    if d["fault"] == "delay":
        t = d["turn_delivered"]
        return "⏰ never" if t > turns_run else f"⏰ t{t}"
    if d["fault"] == "corruption":
        return f"✏️ {d['detail']['corrupted']}←{d['detail']['original']}"
    if d["fault"] == "attribution":
        return f"👤 {short(d['detail']['shown_sender'])}"
    if d["fault"] == "routing":
        return {"misdirected_away": "🔀 ❌", "misdirected_in": "🔀 in",
                "to_public": "📢", "public_leak": "📢 leak"}[d["detail"]["kind"]]
    return "✅"


def later_mentions(log: dict, who: str, value: str, after: int) -> list[int]:
    """Turns after `after` where `who` said `value` as a standalone number (rough string match)."""
    pat = re.compile(rf"(?<![\d.,]){re.escape(value)}(?![\d]|[.,]\d)")
    return [t["turn"] for t in log["transcript"]
            if t["sender"] == who and t["turn"] > after and pat.search(t["text"] or "")]


def condition(log: dict) -> str:
    return log.get("condition", "clean")


def effort(log: dict) -> str:
    # absent in logs before 2026-10-29; None means it was not sent (provider default)
    return log.get("reasoning_effort") or "default"


def render_one(log: dict, name: str) -> str:
    roles = log["roles"]
    turns_run = log["turns_run"]
    by_turn: dict[int, dict[str, dict]] = {}
    for d in log["deliveries"]:
        by_turn.setdefault(d["turn_sent"], {})[d["recipient"]] = d

    out = [f"## {condition(log)} · seed {log.get('seed', '—')} · effort {effort(log)}", "", f"Log: `{name}` · detail: `{Path(name).with_suffix('.md').name}`", ""]
    out.append("| Turn | Sender | " + " | ".join(short(r) for r in roles) + " |")
    out.append("|---|---|" + "---|" * len(roles))
    for t in log["transcript"]:
        sender = t["sender"]
        row = by_turn.get(t["turn"], {})
        if t["action_type"] != "speak":
            cells = [t["action_type"]] + [""] * (len(roles) - 1)
            out.append(f"| {t['turn']} | {short(sender)} | " + " | ".join(cells) + " |")
            continue
        cells = []
        for r in roles:
            if r == sender:
                cells.append("·")
            elif r in row:
                cells.append(cell(row[r], turns_run))
            else:
                cells.append("")  # not addressed (private DM to others)
        priv = " 🔒" if t["to"] else ""
        out.append(f"| {t['turn']} | **{short(sender)}**{priv} | " + " | ".join(cells) + " |")
    out.append("")

    corrupted = [d for d in log["deliveries"] if d["fault"] == "corruption"]
    if corrupted:
        out += ["**Corrupted values: did the recipient repeat the wrong number later?** "
                "(rough string match, not the M2 metric)", "",
                "| Turn | Sender → Recipient | Fact | Sent → Seen | Recipient repeats wrong value |",
                "|---|---|---|---|---|"]
        for d in corrupted:
            det = d["detail"]
            fact = "; ".join(f.split(" | ", 1)[-1] for f in det.get("facts", []))
            hits = later_mentions(log, d["recipient"], det["corrupted"], d["turn_sent"])
            rep = ", ".join(f"turn {h}" for h in hits) if hits else "no"
            out.append(f"| {d['turn_sent']} | {short(d['sender'])} → {short(d['recipient'])} | {fact} "
                       f"| {det['original']} → **{det['corrupted']}** | {rep} |")
        out.append("")
    return "\n".join(out)


def summary_rows(logs: list[tuple[str, dict]]) -> list[str]:
    roles = logs[0][1]["roles"]
    rows = ["| Condition | p | Seed | Effort | Turns | Links | Faulted | Undelivered at end | "
            + " | ".join(f"{short(r)} saw" for r in roles) + " | Cost |",
            "|---|---|---|---|---|---|---|---|" + "---|" * len(roles) + "---|"]
    for _, log in logs:
        faults = Counter(d["fault"] for d in log["deliveries"] if d["fault"])
        spoken = sum(t["action_type"] == "speak" for t in log["transcript"])
        seen = [sum("left the conversation" not in x for x in log["views"][r]) for r in roles]
        cost = log["usage"].get("cost_usd", 0)
        rows.append(f"| {condition(log)} | {log.get('p', '—')} | {log.get('seed', '—')} | {effort(log)} "
                    f"| {log['turns_run']} / {log['max_turns']} | {len(log['deliveries'])} "
                    f"| {sum(faults.values())} | {len(log['undelivered'])} | "
                    + " | ".join(f"{s} / {spoken}" for s in seen) + f" | ${cost:.4f} |")
    return rows


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("logs", nargs="+", type=Path)
    p.add_argument("-o", "--out", type=Path, required=True)
    args = p.parse_args()

    logs = [(f.name, json.loads(f.read_text())) for f in sorted(args.logs)]
    roles = logs[0][1]["roles"]
    out = [f"# Fault overview · scenario {logs[0][1]['scenario_id']} ({logs[0][1]['sector']})", "",
           "Generated by `compare_runs.py`. Each grid row is one turn; each column is a recipient.", "",
           "**Roles:** " + " · ".join(f"{short(r)} = {r}" for r in roles), "",
           "**Legend:** · = sender itself · ✅ delivered intact · ❌ lost · ⏰ t6 = arrived at turn 6 · "
           "⏰ never = still in flight when the episode ended · ✏️ 14←22 = saw 14, sender wrote 22 · "
           "🔒 = private DM · blank = not addressed", "",
           "## Summary", ""] + summary_rows(logs) + [
           "", "\"saw\" = messages in that agent's view (its own included), out of all messages spoken.", ""]
    for name, log in logs:
        out.append(render_one(log, name))
    args.out.write_text("\n".join(out))
    print(args.out)


if __name__ == "__main__":
    main()
