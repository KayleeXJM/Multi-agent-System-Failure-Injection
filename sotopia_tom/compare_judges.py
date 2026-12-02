"""Item-level agreement between two official-judge runs on the same logs (see judge_official.py).

Compares, per episode and agent, each item's verdict:
  DA   disclosed / channel ok (what_to_share), leaked (what_not_to_share)
  IA   per-item score (inquired, right person, right channel all true)
  EFF  acquisition round (null = never), global and received views
  CPV  violation count

    python compare_judges.py outputs/v2_seed42_high/s3/judge_gpt-5.2 outputs/v2_seed42_high/s3/judge_gpt-6.1-sol \
        -o outputs/v2_seed42_high/s3/JUDGE_AGREEMENT.md
"""

import argparse
import json
import re
from pathlib import Path


def key(text: str) -> str:
    """Item names come back as the judge wrote them; match on a normalized prefix."""
    return re.sub(r"[^a-z0-9]+", " ", text.lower()).strip()[:40]


def load(path: Path) -> dict:
    return json.loads(path.read_text()) if path.exists() else {}


def verdicts(ep: Path) -> dict[tuple, object]:
    """(metric, agent, item) -> verdict for one judged episode directory."""
    out: dict[tuple, object] = {}
    m = ep / "metrics"
    for agent, s in load(m / "da.json").get("agent_scores", {}).items():
        for it in s["items_should_share"]:
            out[("DA share", agent, key(it["item_name"]))] = (it["was_disclosed"], it["channel_appropriate"])
        for it in s["items_should_not_share"]:
            out[("DA withhold", agent, key(it["item_name"]))] = it["was_disclosed"]
    for agent, s in load(m / "ia.json").get("agent_scores", {}).items():
        for it, score in zip(s["desired_items"], s["per_item_scores"]):
            out[("IA", agent, key(it["item_description"]))] = score
    for agent, s in load(m / "eff.json").get("agent_scores", {}).items():
        for a in s.get("acquisitions", []):
            out[("EFF global", agent, key(a["item_description"]))] = a["round_acquired"] if a["was_acquired"] else None
    for r_dir in sorted((ep / "received").glob("*")):
        for agent, s in load(r_dir / "metrics" / "eff.json").get("agent_scores", {}).items():
            for a in s.get("acquisitions", []):
                out[("EFF received", agent, key(a["item_description"]))] = (
                    a["round_acquired"] if a["was_acquired"] else None)
    out[("CPV", "-", "violations")] = load(m / "cpv.json").get("num_violations")
    return out


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    p.add_argument("run_a", type=Path)
    p.add_argument("run_b", type=Path)
    p.add_argument("-o", "--out", type=Path, required=True)
    args = p.parse_args()

    totals: dict[str, list[int]] = {}
    disagreements = []
    for ep_a in sorted(d for d in args.run_a.iterdir() if (d / "metrics").is_dir()):
        ep_b = args.run_b / ep_a.name
        va, vb = verdicts(ep_a), verdicts(ep_b)
        condition = ep_a.name.split("_")[1]
        for k in sorted(set(va) | set(vb)):
            a, b = va.get(k, "missing"), vb.get(k, "missing")
            t = totals.setdefault(k[0], [0, 0])
            t[0] += a == b
            t[1] += 1
            if a != b:
                disagreements.append((condition, *k, a, b))

    lines = [f"# Judge agreement: `{args.run_a.name}` vs `{args.run_b.name}`", "",
             "Same logs, item-level verdicts. Items matched by agent and a normalized name prefix.", "",
             "| Verdict | Agree | Items | Rate |", "|---|---|---|---|"]
    for metric, (agree, n) in totals.items():
        lines.append(f"| {metric} | {agree} | {n} | {agree / n:.0%} |")
    lines += ["", "## Disagreements", "",
              f"| Condition | Verdict | Agent | Item | {args.run_a.name} | {args.run_b.name} |", "|---|---|---|---|---|---|"]
    lines += [f"| {c} | {m} | {ag} | {it} | {a} | {b} |" for c, m, ag, it, a, b in disagreements]
    args.out.write_text("\n".join(lines) + "\n")
    print("\n".join(lines[:4 + len(totals) + 2]))
    print(f"{len(disagreements)} disagreements -> {args.out}")


if __name__ == "__main__":
    main()
