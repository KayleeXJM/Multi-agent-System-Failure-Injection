"""Token/cost totals from the per-process usage logs PiSAs writes when PISAS_USAGE_DIR is set.

    python3 usage_pisas.py <results_dir>     # reads <results_dir>/usage/<phase>/*.jsonl

Cost is litellm's per-call estimate from its built-in price table (None when it has no price).
"""

from __future__ import annotations

import json
import sys
from collections import defaultdict
from pathlib import Path


def main() -> None:
    root = Path(sys.argv[1]) / "usage"
    rows = []
    for phase_dir in sorted(p for p in root.iterdir() if p.is_dir()):
        tot = defaultdict(lambda: defaultdict(float))
        procs = 0
        for f in phase_dir.glob("*.jsonl"):
            procs += 1
            for line in f.read_text().splitlines():
                r = json.loads(line)
                if "argv" in r:
                    continue
                t = tot[r["model"]]
                t["calls"] += 1
                for k in ("prompt_tokens", "completion_tokens", "reasoning_tokens", "cost"):
                    t[k] += r.get(k) or 0
        for model, t in sorted(tot.items()):
            rows.append((phase_dir.name, model, procs, t))
    print("| phase | model | processes | calls | prompt tok | completion tok | reasoning tok | cost $ |")
    print("|---|---|---|---|---|---|---|---|")
    total = 0.0
    for phase, model, procs, t in rows:
        total += t["cost"]
        print(f"| {phase} | {model} | {procs} | {int(t['calls'])} | {int(t['prompt_tokens'])} | "
              f"{int(t['completion_tokens'])} | {int(t['reasoning_tokens'])} | {t['cost']:.2f} |")
    print(f"\ntotal cost: ${total:.2f}")


if __name__ == "__main__":
    main()
