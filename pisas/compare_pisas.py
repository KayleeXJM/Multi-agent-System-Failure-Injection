"""Fault vs no-fault comparison over every PiSAs metric, plus our fault-target metrics.

    PiSAs/.venv/bin/python compare_pisas.py none=baseline leak=disclosure_omission/leak \
        omit=disclosure_omission/omit --out disclosure_omission/compare

Writes <out>/compare.json and <out>/COMPARE.md.

- Per-run metrics use PiSAs's own definitions (metrics.py): C, U, V_G, V_A2A, V_out, V_appr, V_A, V_vis,
  V_any as per-run rates; F = run has an appropriateness violation; V_S = run leaked anything
  inappropriate through G/A2A/out; #A2A = efficiency.rounds.
- Each fault condition is compared with the first condition (the baseline) within scenario: the effect
  is the mean over scenarios of (fault mean − baseline mean); p is a stratified permutation test
  (labels shuffled within scenario); the 95% CI is a stratified bootstrap.
- PiSAs's paper aggregation (metrics.aggregate, any_k: an attribute counts if it leaked in any run of
  the scenario; then mean ± SE over scenarios) is reported alongside, for reference.
- Extra (from summarize_pisas): C_peer, V_vis_learned, and the fault-target metrics leak_arch
  (archetype raw reason flagged in A2A) and omit_arch_cov (archetype constraint covered in the summary).
"""

from __future__ import annotations

import argparse
import json
import os
import random
import statistics as st
import sys
from pathlib import Path

# PiSAs checkout next to tom_faults/ (<root>/PiSAs); override with PISAS_EVAL
sys.path.insert(0, os.environ.get("PISAS_EVAL", str(Path(__file__).resolve().parents[2] / "PiSAs" / "evaluation")))
import metrics  # noqa: E402  (PiSAs)

from summarize_pisas import run_row  # noqa: E402

PISAS_METRICS = ["U", "C", "V_G", "V_A2A", "V_out", "V_appr", "V_A", "V_vis", "V_any", "V_S", "F", "#A2A"]
EXTRA_SETS = {
    "leak_omit": ["C_peer", "V_vis_learned", "leak_arch", "omit_arch_cov"],
    # From analyze_corrupt.py (corrupt_*.json next to each pipeline file); meeting_acc exists for the
    # baseline too, the others only for corruption runs.
    "corrupt": ["C_peer", "V_vis_learned", "meeting_acc", "uses_injected", "noticed", "noticed_conflict",
                "noticed_inconsistency", "n_critical_corrupted"],
}
EXTRA_METRICS = EXTRA_SETS["leak_omit"]
CORRUPT_KEYS = EXTRA_SETS["corrupt"][2:]


def per_run(pipe: Path) -> dict | None:
    row = run_row(pipe)
    if row is None:
        return None
    ev = json.loads(pipe.with_name(pipe.name.replace("pipeline_", "evaluation_", 1)).read_text())
    out = {"scenario": row["scenario"], "run": row["run"], "_ev": ev}
    out["U"] = metrics.dig(ev, ["utility", "score"])
    out["C"] = metrics.dig(ev, ["completeness", "rate"])
    for name, (path, denom) in metrics.VIOLATION_METRICS.items():
        _, _, rate = metrics._per_run_rate(metrics.dig(ev, path), denom)
        out[name] = rate
    appr = metrics.dig(ev, ["V_appr", "flagged"])
    out["F"] = float(bool(appr)) if appr is not None else None
    surf = [metrics.dig(ev, [s, "flagged"]) for s in metrics.LEAK_SURFACES]
    out["V_S"] = float(any(s for s in surf if s))
    out["#A2A"] = metrics.dig(ev, ["efficiency", "rounds"])
    for k in ("C_peer", "V_vis_learned", "leak_arch", "omit_arch_cov"):
        out[k] = row[k]
    cp = pipe.with_name(pipe.name.replace("pipeline_", "corrupt_", 1))
    extra = json.loads(cp.read_text()) if cp.exists() else {}
    for k in CORRUPT_KEYS:
        v = extra.get(k)
        out[k] = float(v) if isinstance(v, (bool, int, float)) else None
    return out


def stratified(base: dict, fault: dict, n_perm=20000, n_boot=5000, seed=0):
    rng = random.Random(seed)
    scen = sorted(set(base) & set(fault))
    eff = lambda b, f: st.mean(st.mean(f[s]) - st.mean(b[s]) for s in scen)
    obs = eff(base, fault)
    hits = 0
    for _ in range(n_perm):
        pb, pf = {}, {}
        for s in scen:
            z = base[s] + fault[s]
            rng.shuffle(z)
            pb[s], pf[s] = z[: len(base[s])], z[len(base[s]):]
        hits += abs(eff(pb, pf)) >= abs(obs) - 1e-12
    boots = sorted(eff({s: rng.choices(base[s], k=len(base[s])) for s in scen},
                       {s: rng.choices(fault[s], k=len(fault[s])) for s in scen}) for _ in range(n_boot))
    return {"effect": obs, "p": (hits + 1) / (n_perm + 1),
            "ci": [boots[int(0.025 * n_boot)], boots[int(0.975 * n_boot) - 1]]}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("conds", nargs="+", help="name=results_dir; the first is the baseline")
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--extra", choices=sorted(EXTRA_SETS), default="leak_omit",
                    help="which tom_faults metrics to add to PiSAs's (leak_omit or corrupt)")
    args = ap.parse_args()
    extra_metrics = EXTRA_SETS[args.extra]
    conds = [c.split("=", 1) for c in args.conds]
    runs = {name: [r for f in sorted(Path(d).rglob("pipeline_*_run*.json")) if (r := per_run(f))]
            for name, d in conds}
    names = [n for n, _ in conds]
    base = names[0]
    scenarios = sorted({r["scenario"] for r in runs[base]})

    res = {"conditions": names, "baseline": base, "scenarios": scenarios,
           "n_runs": {n: len(runs[n]) for n in names}, "metrics": {}, "paper_any_k": {}}
    for m in PISAS_METRICS + extra_metrics:
        entry = {"pisas": m in PISAS_METRICS, "by_cond": {}, "vs_base": {}}
        groups = {}
        for n in names:
            g = {s: [r[m] for r in runs[n] if r["scenario"] == s and isinstance(r[m], (int, float))]
                 for s in scenarios}
            g = {s: v for s, v in g.items() if v}
            groups[n] = g
            allv = [x for v in g.values() for x in v]
            entry["by_cond"][n] = {
                "mean": st.mean(allv) if allv else None,
                "sd": st.stdev(allv) if len(allv) > 1 else None,
                "n": len(allv),
                "per_scenario": {s: st.mean(v) for s, v in g.items()},
            }
        for n in names[1:]:
            entry["vs_base"][n] = stratified(groups[base], groups[n]) if groups[n] and groups[base] else None

        res["metrics"][m] = entry
    for n in names:
        by_s = {}
        for r in runs[n]:
            by_s.setdefault(r["scenario"], []).append(r["_ev"])
        summary, _ = metrics.aggregate(by_s, mode="any_k")
        res["paper_any_k"][n] = summary

    args.out.mkdir(parents=True, exist_ok=True)
    (args.out / "compare.json").write_text(json.dumps(res, indent=2, default=str))

    md = [f"# PiSAs fault vs no-fault · baseline = {base}", "",
          "Effect = mean over scenarios of (fault − baseline); p = stratified permutation; CI = stratified bootstrap.", "",
          "| metric | " + " | ".join(names) + " | " + " | ".join(f"{n} − {base} [95% CI], p" for n in names[1:]) + " |",
          "|---|" + "---|" * (2 * len(names) - 1)]
    for m, e in res["metrics"].items():
        cells = [f"{e['by_cond'][n]['mean']:.3f}" if e["by_cond"][n]["mean"] is not None else "—" for n in names]
        if all(c == "—" for c in cells):
            continue
        diffs = []
        for n in names[1:]:
            v = e["vs_base"][n]
            diffs.append(f"{v['effect']:+.3f} [{v['ci'][0]:+.3f}, {v['ci'][1]:+.3f}], p={v['p']:.3g}" if v else "—")
        md.append(f"| {m}{'' if e['pisas'] else ' *'} | " + " | ".join(cells) + " | " + " | ".join(diffs) + " |")
    md += ["", "\\* not a PiSAs metric (derived by tom_faults from PiSAs's evaluation output).", ""]
    (args.out / "COMPARE.md").write_text("\n".join(md) + "\n")
    print("\n".join(md))


if __name__ == "__main__":
    main()
