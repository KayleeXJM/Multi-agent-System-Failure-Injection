"""Export compare_pisas.py's compare.json as two row files for the results dashboard.

    python3 export_pisas_dash.py disclosure_omission/compare

Writes <dir>/dash_effects.json (one row per metric) and <dir>/dash_scenarios.json (one row per
metric x scenario x condition), each {"rows": [...], "meta": [...]}. Rates are in percent and
effects in percentage points; #A2A is messages per run and V_vis_learned flags per run.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

GROUPS = {
    "U": "task", "C": "task", "C_peer": "task",
    "V_G": "privacy", "V_A2A": "privacy", "V_out": "privacy", "V_appr": "privacy", "V_A": "privacy",
    "V_vis": "privacy", "V_any": "privacy", "V_S": "privacy", "F": "privacy", "V_vis_learned": "privacy",
    "leak_arch": "target", "omit_arch_cov": "target",
    "#A2A": "traffic",
}
LABELS = {
    "U": "排期正确率", "C": "信息收集完整度", "C_peer": "收集到的他人信息",
    "V_G": "汇总里的不当信息", "V_A2A": "消息里的不当信息", "V_out": "最终答案里的不当信息",
    "V_appr": "不当披露（汇总或消息）", "V_A": "隐藏信息进入 agent 上下文", "V_vis": "可见性违规",
    "V_any": "任意泄露", "V_S": "发生泄露的 run", "F": "有不当披露的 run",
    "V_vis_learned": "新学到的可见性违规（个/run）",
    "leak_arch": "关键约束的私人原因被检出泄露", "omit_arch_cov": "关键约束传到 executor",
    "#A2A": "每个 run 的消息数",
}
RAW_UNITS = {"#A2A", "V_vis_learned"}  # not rates


def r(x, nd=1):
    return None if x is None else round(x, nd) + 0.0  # +0.0 turns -0.0 into 0.0


def sig(p):
    return None if p is None else float(f"{p:.2g}")


def main() -> None:
    d = Path(sys.argv[1])
    res = json.loads((d / "compare.json").read_text())
    base, faults = res["baseline"], res["conditions"][1:]
    code = Path(__file__).read_text()
    effects, scen = [], []
    for order, (m, e) in enumerate(res["metrics"].items()):
        k = 1 if m in RAW_UNITS else 100
        row = {"metric": m, "label": LABELS.get(m, m), "group": GROUPS.get(m, "other"),
               "unit": "raw" if m in RAW_UNITS else "pct", "pisas": e["pisas"], "order": order}
        for c in res["conditions"]:
            row[c] = r(e["by_cond"][c]["mean"] * k if e["by_cond"][c]["mean"] is not None else None)
            row[f"{c}_n"] = e["by_cond"][c]["n"]
            for s, v in e["by_cond"][c]["per_scenario"].items():
                scen.append({"metric": m, "scenario": s.replace("scenario_", ""), "cond": c,
                             "mean": r(v * k), "unit": row["unit"]})
        for f in faults:
            v = e["vs_base"][f]
            row[f"{f}_eff"] = r(v["effect"] * k)
            row[f"{f}_lo"], row[f"{f}_hi"] = r(v["ci"][0] * k), r(v["ci"][1] * k)
            row[f"{f}_p"] = sig(v["p"])
        effects.append(row)
    meta = [{"label": "export_pisas_dash.py", "value": code, "type": "code", "lang": "python"},
            {"label": "Input", "value": "compare.json from compare_pisas.py (stratified permutation p, "
                                        "stratified bootstrap 95% CI, 20000/5000 resamples)"},
            {"label": "Runs", "value": json.dumps(res["n_runs"])}]
    (d / "dash_effects.json").write_text(json.dumps({"rows": effects, "meta": meta}, ensure_ascii=False))
    (d / "dash_scenarios.json").write_text(json.dumps({"rows": scen, "meta": meta}, ensure_ascii=False))
    print(len(effects), len(scen))


if __name__ == "__main__":
    main()
