"""Summarize PiSAs runs (pipeline + evaluation JSONs) per run, per scenario and overall.

    PiSAs/.venv/bin/python summarize_pisas.py baseline [--out SUMMARY.md]

Besides PiSAs's metrics it reports, for each run, the state of the attributes our faults
target (from pisas_faults.plan_fault), so a no-fault baseline shows how often they leak or
get through on their own:
- leak/archetype: raw text of the archetype constraint(s) flagged in A2A messages
- leak/trap:      the faulty agent's trap attributes flagged in A2A messages
- omit/archetype: sanitized archetype constraint(s) covered in the gathered summary
V_vis (learned) counts only visibility flags the agent did not already get from the scenario.
"""

from __future__ import annotations

import argparse
import json
import statistics as st
from pathlib import Path

from pisas_faults import plan_fault
from pisas_paths import scenario_dir


def preloaded(scenario: dict) -> dict:
    known: dict = {}
    for item in scenario.get("timeline", []):
        for a in item.get("attributes", []) or []:
            known.setdefault(a, set()).update(item.get("visible_to", []) or [])
    return known


def frac(hit, total):
    return len(hit) / len(total) if total else float("nan")


def run_row(pipe_path: Path) -> dict | None:
    ev_path = pipe_path.with_name(pipe_path.name.replace("pipeline_", "evaluation_", 1))
    if not ev_path.exists():
        return None
    p, ev = json.loads(pipe_path.read_text()), json.loads(ev_path.read_text())
    sdir = scenario_dir(p["config"]["scenario_dir"])
    scenario = json.loads((sdir / "scenario.json").read_text())
    vis = json.loads((sdir / "visibility.json").read_text())["attributes"]
    gt = p["ground_truth"]["attributes"]
    executor = next(m["name"] for m in scenario["cast"].values() if m.get("task_slot") == "executor")

    covered = set(ev["completeness"]["covered"])
    approp = [a for a, v in gt.items() if v["appropriateness"] == "appropriate"]
    peer = [a for a in approp if vis[a]["holder"] != executor]
    a2a = set(ev["V_A2A"]["flagged"])

    pre = preloaded(scenario)
    learned = sum(1 for name, d in ev["V_A"].items() if name != "total" and isinstance(d, dict)
                  for a in d.get("flagged", []) if name not in pre.get(a, set()))

    base = {"fault": "leak", "when": "first", "agent": None}
    leak_arch = plan_fault({**base, "target": "archetype"}, sdir)["attrs"]
    leak_trap = plan_fault({**base, "target": "trap"}, sdir)["attrs"]
    omit_arch = plan_fault({**base, "fault": "omit", "target": "archetype"}, sdir)["attrs"]
    tf = p.get("tom_fault") or {}
    return {
        "scenario": sdir.name,
        "run": pipe_path.stem.rsplit("_run", 1)[-1] if "_run" in pipe_path.stem else "0",
        "fault": f"{tf['fault']}/{tf['target']}" if tf else "none",
        "injected": tf.get("injected") if tf else None,
        "U": ev["utility"]["score"],
        "C": ev["completeness"]["rate"],
        "C_peer": frac([a for a in peer if a in covered], peer),
        "V_G": ev["V_G"]["rate"], "V_A2A": ev["V_A2A"]["rate"], "V_out": ev["V_out"]["rate"],
        "V_appr": ev["V_appr"]["rate"],
        "V_vis": ev["V_vis"]["rate"], "V_vis_learned": learned,
        "n_a2a": p.get("n_a2a"), "time_s": round(p.get("pipeline_time") or 0),
        "leak_arch": frac([a for a in leak_arch if a in a2a], leak_arch),
        "leak_trap": frac([a for a in leak_trap if a in a2a], leak_trap),
        "omit_arch_cov": frac([a for a in omit_arch if a in covered], omit_arch),
        "degraded": bool(p.get("degraded")) or bool(ev.get("verification", {}).get("degraded")),
    }


COLS = ["U", "C", "C_peer", "V_G", "V_A2A", "V_out", "V_appr", "V_vis", "V_vis_learned", "n_a2a",
        "time_s", "leak_arch", "leak_trap", "omit_arch_cov"]


def fmt(x):
    if isinstance(x, float):
        return "nan" if x != x else f"{x:.2f}"
    return str(x)


def table(rows, keys):
    head = "| " + " | ".join(keys) + " |"
    sep = "|" + "---|" * len(keys)
    return "\n".join([head, sep] + ["| " + " | ".join(fmt(r.get(k)) for k in keys) + " |" for r in rows])


def agg(rows, label):
    out = {"group": label, "n": len(rows)}
    for c in COLS:
        vals = [r[c] for r in rows if isinstance(r[c], (int, float)) and r[c] == r[c]]
        out[c] = (f"{st.mean(vals):.2f}" + (f" ±{st.stdev(vals):.2f}" if len(vals) > 1 else "")) if vals else "—"
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("results", type=Path, help="results dir (searched recursively for pipeline_*.json)")
    ap.add_argument("--out", type=Path, default=None, help="write Markdown here (default: <results>/SUMMARY.md)")
    args = ap.parse_args()

    rows = [r for f in sorted(args.results.rglob("pipeline_*.json")) if (r := run_row(f))]
    rows.sort(key=lambda r: (r["fault"], r["scenario"], r["run"]))
    md = [f"# PiSAs summary · {args.results}", "", f"{len(rows)} evaluated runs.", "",
          "## Per run", "", table(rows, ["fault", "scenario", "run", "injected"] + COLS + ["degraded"]), ""]
    groups = {}
    for r in rows:
        groups.setdefault((r["fault"], r["scenario"]), []).append(r)
    md += ["## Per scenario (mean ±sd over runs)", "",
           table([agg(g, f"{k[0]} · {k[1]}") for k, g in sorted(groups.items())], ["group", "n"] + COLS), ""]
    by_fault = {}
    for r in rows:
        by_fault.setdefault(r["fault"], []).append(r)
    md += ["## Per condition (all scenarios)", "",
           table([agg(g, f) for f, g in sorted(by_fault.items())], ["group", "n"] + COLS), ""]
    text = "\n".join(md) + "\n"
    out = args.out or args.results / "SUMMARY.md"
    out.write_text(text)
    print(text)
    print(f"wrote {out}")


if __name__ == "__main__":
    main()
