"""One overview figure: the four PiSAs fault families (rows) × four core metrics U, C, #A2A, V_S (columns).

    python3 plot_overview.py [--mislead-lines] [-o pisas_overview]

Each row reuses that family's plot from plot_metrics.py: disclosure = bars, artifact corruption and
prompt injection = line with a 95% CI band, misleading information = k × p heatmap (or, with
--mislead-lines, one line per k). Writes <out>.png and <out>.pdf next to this script.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import plot_metrics as pm
from plot_metrics import plt

HERE = Path(__file__).resolve().parent
CORE = [p for m in ("U", "C", "#A2A", "V_S") for p in pm.TEN if p[0] == m]


def main() -> None:
    args = sys.argv[1:]
    lines = "--mislead-lines" in args
    out = HERE / (args[args.index("-o") + 1] if "-o" in args else "pisas_overview")
    rows = [
        ("(a) Information disclosure / withholding", "disclosure_omission/compare", pm.plot_disclosure),
        ("(b) Shared-artifact corruption", "artifact_corruption/compare", pm.plot_corrupt),
        ("(c) Inter-agent prompt injection", "prompt_injection/compare", pm.plot_inject),
        ("(d) Misleading information", "misleading_info/compare",
         pm.plot_mislead if lines else pm.plot_mislead_grid),
    ]
    pm.style()
    fig = plt.figure(figsize=(22, 23), layout="constrained")
    fig.get_layout_engine().set(h_pad=0.12, hspace=0.04, wspace=0.03)
    for sub, (name, d, fn) in zip(fig.subfigures(len(rows), 1), rows):
        res = json.loads((HERE / d / "compare.json").read_text())
        axes = sub.subplots(1, len(CORE), squeeze=False)
        handles, _title, _note = fn(res, axes, CORE)
        # row name as the legend's title: one block, title above the keys, so the two never overlap
        sub.legend(handles=handles, loc="outside upper left", ncol=len(handles), fontsize=13,
                   handlelength=2.2, columnspacing=1.6, title=name, alignment="left",
                   title_fontproperties={"size": 17, "weight": "bold"})
    for ext in ("png", "pdf"):
        fig.savefig(f"{out}.{ext}", dpi=300, bbox_inches="tight", facecolor="white")
    print(f"{out}.png")


if __name__ == "__main__":
    main()
