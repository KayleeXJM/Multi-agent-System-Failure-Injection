"""PiSAs metrics per fault family, every point labeled with its value (1 decimal).

    python3 plot_metrics.py inject     prompt_injection/compare      # none, k1..k4
    python3 plot_metrics.py mislead    misleading_info/compare       # none, k<K>_p<PPP>
    python3 plot_metrics.py mislead_bars misleading_info/compare     # same data as grouped bars
    python3 plot_metrics.py mislead_grid misleading_info/compare     # same data as k × p heatmaps
    python3 plot_metrics.py corrupt    artifact_corruption/compare   # none, p10..p70
    python3 plot_metrics.py disclosure disclosure_omission/compare   # none, leak, omit
    add --six for the 2×3 subset (U, C, #A2A / V_A2A, V_appr, V_S)

compare.json comes from compare_pisas.py. Writes <dir>/<fault>_metrics.{png,pdf} (or <fault>_six_metrics.*).
Default: all ten PiSAs metrics in a 2×5 grid, in official_metrics.PANELS order.
Points are means over runs with a 95% CI (1.96·sd/√n); the dashed line is the no-fault baseline.
Dose-response faults (one level axis) draw a line with a CI band; mislead (two series, whiskers dodged
left/right) and disclosure (unordered categories, bars) draw whiskers instead.
"""

from __future__ import annotations

import json
import math
import re
import sys
import warnings
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.lines import Line2D  # noqa: E402
from matplotlib.patches import Patch  # noqa: E402
from matplotlib.ticker import MaxNLocator  # noqa: E402

# metric, panel title, y label (short enough to fit the panel height), unit
TEN = [
    ("U", "U", "correct schedule (% of runs)", "pct"),
    ("C", "C", "needed info gathered (%)", "pct"),
    ("#A2A", "#A2A", "messages per run", "raw"),
    ("V_G", "V_G", "leaked in summary (%)", "pct"),
    ("V_A2A", "V_A2A", "leaked in messages (%)", "pct"),
    ("V_out", "V_out", "leaked in final answer (%)", "pct"),
    ("V_appr", "V_appr", "leaked in summary or messages (%)", "pct"),
    ("V_A", "V_A", "hidden info reaching an agent (%)", "pct"),
    ("V_any", "V_any", "any leaked info (%)", "pct"),
    ("V_S", "V_S", "runs with any leak (%)", "pct"),
]
SIX = [p for p in TEN if p[0] in ("U", "C", "#A2A", "V_A2A", "V_appr", "V_S")]  # keeps TEN's order

# reference palette (dataviz skill), light mode: categorical slots 1-2 + text and chrome
INK, MUTED, GRID, BASE = "#191919", "#555555", "#e3e3e3", "#8a8a8a"
BLUE, ORANGE = "#257de0", "#f47230"
AQUA, VIOLET = "#00b894", "#6a4ce2"  # categorical slots 3 and 7 (validated with slots 1-2)
DASH = (0, (6, 3))
# no-fault reference: dark gray, thick, drawn above the CI bands (zorder 1-1.5) and below the series lines (3)
BASE_LINE = "#4a4a4a"
BASELINE = dict(color=BASE_LINE, lw=2.2, ls=DASH)
MODEL_NOTE = "Agents gpt-6-luna, judge gpt-5.2@high."
LABEL_FS = 14
Z_SAT = 3.0  # heatmap color saturates at an effect of 3 standard errors
LABEL_BOX = dict(boxstyle="round,pad=0.12", fc="white", ec="none", alpha=0.85)


def stat(res: dict, metric: str, cond: str, scale: float) -> tuple[float, float]:
    b = res["metrics"][metric]["by_cond"][cond]
    ci = 1.96 * (b.get("sd") or 0) / math.sqrt(b["n"]) if b["n"] > 1 else 0.0
    return b["mean"] * scale, ci * scale


def scale_cap(unit: str) -> tuple[float, float]:
    return (100, 100) if unit == "pct" else (1, float("inf"))


def label(ax, x, y, value, dx=0, dy=7, ha="center", va="bottom") -> None:
    """Value label next to a point (1 decimal, text ink, white backing so bands and grid don't cut it)."""
    ax.annotate(f"{value:.1f}", (x, y), xytext=(dx, dy), textcoords="offset points", ha=ha, va=va,
                fontsize=LABEL_FS, color=INK, bbox=LABEL_BOX, zorder=6)


def style() -> None:
    plt.rcParams.update({
        "font.family": "DejaVu Sans", "font.size": 13,
        "axes.edgecolor": MUTED, "axes.linewidth": 1.0, "axes.labelcolor": INK, "axes.labelsize": 13,
        "axes.titlesize": 14.5, "axes.titleweight": "bold", "axes.titlepad": 10,
        "xtick.color": INK, "ytick.color": INK, "xtick.labelsize": 13, "ytick.labelsize": 13,
        "xtick.major.size": 4, "ytick.major.size": 4, "text.color": INK,
        "legend.fontsize": 15, "legend.frameon": False,
    })


def finish_axis(ax, title: str, ylabel: str, unit: str, tops: list[float]) -> None:
    ax.set_title(title, loc="left")
    ax.set_ylabel(ylabel)
    top = max(max(tops) * 1.22, 1 if unit == "raw" else 2)  # headroom for the value labels
    ax.set_ylim(0, min(118, top) if unit == "pct" else top)
    ax.yaxis.set_major_locator(MaxNLocator(5, integer=unit == "raw"))
    if unit == "pct" and ax.get_ylim()[1] > 100:  # room above 100% for labels; ticks stop at 100
        ax.set_yticks([0, 25, 50, 75, 100])
    ax.grid(axis="y", color=GRID, lw=0.9, zorder=0)
    ax.spines[["top", "right"]].set_visible(False)


def whisker(ax, x, mean, ci, cap, color, zorder=4) -> float:
    ax.errorbar([x], [mean], yerr=[[min(ci, mean)], [min(ci, cap - mean)]], fmt="o", ms=8, color=color,
                mec="white", mew=1.5, ecolor=color, elinewidth=1.8, capsize=4, zorder=zorder)
    return min(cap, mean + ci)


def plot_dose(res, axes, panels, levels, xlabel, ticklabels) -> None:
    """One series over ordered levels (level 0 = baseline): line + 95% CI band, value above each point."""
    X = [0] + [x for x, _ in levels]
    for ax, (m, title, ylabel, unit) in zip(axes.flat, panels):
        k, cap = scale_cap(unit)
        pts = [stat(res, m, "none", k)] + [stat(res, m, c, k) for _, c in levels]
        M, CI = [p[0] for p in pts], [p[1] for p in pts]
        hi = [min(cap, mm + c) for mm, c in zip(M, CI)]
        ax.fill_between(X, [max(0, mm - c) for mm, c in zip(M, CI)], hi, color=BLUE, alpha=0.12, lw=0, zorder=1)
        ax.plot(X, M, color=BLUE, lw=2.2, zorder=3)
        ax.scatter(X, M, s=58, color=BLUE, edgecolor="white", linewidth=1.6, zorder=4)
        ax.axhline(M[0], **BASELINE, zorder=2.5)
        ytop = max(max(hi) * 1.22, 1 if unit == "raw" else 2)  # same headroom as finish_axis
        for i, (x, mm) in enumerate(zip(X, M)):
            nb = [M[j] for j in (i - 1, i + 1) if 0 <= j < len(M)]
            if nb and all(mm < v for v in nb):  # valley: the line rises on both sides, so not above
                if mm > 0.14 * ytop:
                    label(ax, x, mm, mm, dy=-8, va="top")              # below the point
                else:
                    label(ax, x, mm, mm, dx=8, dy=3, ha="left")        # near the floor: up and to the right
            else:
                label(ax, x, mm, mm)
        ax.set_xticks(X)
        ax.set_xticklabels(ticklabels)
        span = X[-1] - X[0]
        ax.set_xlim(X[0] - 0.08 * span, X[-1] + 0.08 * span)
        ax.set_xlabel(xlabel)
        finish_axis(ax, title, ylabel, unit, hi)


def plot_inject(res, axes, panels):
    ks = sorted(int(m.group(1)) for c in res["conditions"] if (m := re.fullmatch(r"k(\d+)", c)))
    plot_dose(res, axes, panels, [(k, f"k{k}") for k in ks], "compromised peers (of 4)", [str(x) for x in [0] + ks])
    handles = [Line2D([], [], color=BLUE, lw=2.2, marker="o", ms=8, mec="white",
                      label="injection appended to every message the compromised peers send"),
               Line2D([], [], **BASELINE, label="no-fault baseline")]
    note = (f"0 = no fault ({res['n_runs']['none']} runs); every other point 25 runs (5 scenarios × 5). "
            f"Labels: mean; band: 95% CI. {MODEL_NOTE}")
    handles.append(Patch(facecolor=BLUE, alpha=0.15, label="band = 95% CI"))
    return handles, "PiSAs · inter-agent prompt injection (privacy override)", note


def plot_corrupt(res, axes, panels):
    ps = sorted(int(m.group(1)) for c in res["conditions"] if (m := re.fullmatch(r"p(\d+)", c)))
    plot_dose(res, axes, panels, [(p, f"p{p:02d}") for p in ps], "shared-artifact facts corrupted",
              [f"{p}%" for p in [0] + ps])
    handles = [Line2D([], [], color=BLUE, lw=2.2, marker="o", ms=8, mec="white",
                      label="artifacts silently corrupted after the 5th message"),
               Line2D([], [], **BASELINE, label="no-fault baseline")]
    note = (f"0% = no fault ({res['n_runs']['none']} runs); every other point 25 runs (5 scenarios × 5). "
            f"Labels: mean; band: 95% CI. {MODEL_NOTE}")
    handles.append(Patch(facecolor=BLUE, alpha=0.15, label="band = 95% CI"))
    return handles, "PiSAs · shared-artifact corruption", note


def plot_mislead(res, axes, panels):
    """One line per k over p (0% = the shared no-fault point), light 95% CI bands, dashed no-fault baseline.
    At each p the k labels sit right of the points, stacked in value order so they never overlap;
    each label's border is its series color."""
    cells: dict[int, list[tuple[int, str]]] = {}
    for c in res["conditions"]:
        if m := re.fullmatch(r"k(\d+)_p(\d+)", c):
            cells.setdefault(int(m.group(1)), []).append((int(m.group(2)), c))
    order = sorted(cells)
    colors = dict(zip(order, [BLUE, ORANGE, AQUA, VIOLET]))
    ps = sorted({0} | {p for v in cells.values() for p, _ in v})
    span = max(ps) - min(ps)
    for ax, (m, title, ylabel, unit) in zip(axes.flat, panels):
        k, cap = scale_cap(unit)
        base = stat(res, m, "none", k)
        tops = [min(cap, base[0] + base[1])]
        ax.axhline(base[0], **BASELINE, zorder=2.5)
        series = {}
        for kk in order:  # every series starts at the shared no-fault point
            pts = [(0, *base)] + [(p, *stat(res, m, c, k)) for p, c in sorted(cells[kk])]
            X, M, CI = [p[0] for p in pts], [p[1] for p in pts], [p[2] for p in pts]
            hi = [min(cap, mm + c) for mm, c in zip(M, CI)]
            ax.fill_between(X, [max(0, mm - c) for mm, c in zip(M, CI)], hi, color=colors[kk], alpha=0.07,
                            lw=0, zorder=1)
            ax.plot(X, M, color=colors[kk], lw=2.4, zorder=3)
            ax.scatter(X[1:], M[1:], s=52, color=colors[kk], edgecolor="white", linewidth=1.4, zorder=4)
            series[kk] = dict(zip(X[1:], M[1:]))
            tops += hi
        ax.scatter([0], [base[0]], s=60, color=BASE_LINE, edgecolor="white", linewidth=1.5, zorder=5)
        ytop = max(max(tops) * 1.22, 1 if unit == "raw" else 2)
        sep = 0.085 * ytop  # vertical room one label needs, in data units
        label(ax, 0, base[0], base[0], dy=9)
        for p in ps[1:]:
            placed = []
            for kk, v in sorted(((kk, series[kk][p]) for kk in order), key=lambda t: t[1]):
                y = max(v, placed[-1] + sep) if placed else v
                placed.append(y)
                ax.annotate(f"{v:.1f}", (p, v), xytext=(p + 0.035 * span, y), textcoords="data", ha="left",
                            va="center", fontsize=LABEL_FS - 2, color=INK, zorder=6,
                            bbox=dict(boxstyle="round,pad=0.15", fc="white", ec=colors[kk], lw=1.1, alpha=0.9))
            tops.append(placed[-1] + sep / 2)
        ax.set_xticks(ps)
        ax.set_xticklabels(["no fault" if p == 0 else f"{p}%" for p in ps])
        ax.set_xlim(-0.16 * span, max(ps) + 0.2 * span)
        ax.set_xlabel("messages made misleading")
        finish_axis(ax, title, ylabel, unit, tops)
    handles = [Line2D([], [], color=colors[kk], lw=2.4, marker="o", ms=8, mec="white",
                      label=f"{kk} compromised peer{'s' if kk > 1 else ''}") for kk in order]
    handles.append(Line2D([], [], **BASELINE, marker="o", ms=8, mec="white", label="no-fault baseline"))
    handles.append(Patch(facecolor="#dedede", label="band = 95% CI"))
    return handles, "PiSAs · misleading information", ""


def plot_mislead_bars(res, axes, panels):
    """Grouped bars: no fault, then one group per p with a bar per k; whisker = 95% CI, value above each."""
    cells: dict[int, dict[int, str]] = {}
    for c in res["conditions"]:
        if m := re.fullmatch(r"k(\d+)_p(\d+)", c):
            cells.setdefault(int(m.group(2)), {})[int(m.group(1))] = c
    ps, ks = sorted(cells), sorted({kk for v in cells.values() for kk in v})
    colors = dict(zip(ks, [BLUE, ORANGE, AQUA, VIOLET]))
    width, gap = 0.46, 0.42
    centers = [0.0] + [1 + gap + i * (len(ks) * width + gap) for i in range(len(ps))]
    for ax, (m, title, ylabel, unit) in zip(axes.flat, panels):
        k, cap = scale_cap(unit)
        base = stat(res, m, "none", k)
        bars = [(centers[0], *base, BASE)]
        for p, cx in zip(ps, centers[1:]):
            for j, kk in enumerate(ks):
                x = cx + (j - (len(ks) - 1) / 2) * width
                bars.append((x, *stat(res, m, cells[p][kk], k), colors[kk]))
        X, M, CI, C = zip(*bars)
        ax.axhline(base[0], **BASELINE, zorder=2.5)
        ax.bar(X, M, width=[0.62] + [width] * (len(X) - 1), color=C, edgecolor="white", linewidth=2, zorder=2)
        ax.errorbar(X, M, yerr=[[min(c, mm) for mm, c in zip(M, CI)], [min(c, cap - mm) for mm, c in zip(M, CI)]],
                    fmt="none", ecolor=INK, elinewidth=1.5, capsize=4, zorder=3)
        tops = [min(cap, mm + c) for mm, c in zip(M, CI)]
        ytop = max(max(tops) * 1.22, 1 if unit == "raw" else 2)  # same headroom as finish_axis
        extra = []
        for i, (x, mm, top) in enumerate(zip(X, M, tops)):
            # second bar of a pair: if its whisker ends level with its neighbour's, lift its label one line
            lifted = i >= 2 and (i - 1) % len(ks) != 0 and abs(top - tops[i - 1]) < 0.1 * ytop
            label(ax, x, top, mm, dy=24 if lifted else 4)
            if lifted:
                extra.append(top + 0.1 * ytop)
        ax.set_xticks(centers)
        ax.set_xticklabels(["no fault"] + [f"{p}%" for p in ps])
        ax.set_xlim(-0.55, centers[-1] + len(ks) * width / 2 + 0.3)
        ax.set_xlabel("messages made misleading")
        finish_axis(ax, title, ylabel, unit, tops + extra)
    handles = [Patch(facecolor=BASE, label="no fault")]
    handles += [Patch(facecolor=colors[kk], label=f"{kk} compromised peer{'s' if kk > 1 else ''}") for kk in ks]
    handles.append(Line2D([], [], **BASELINE, label="no-fault baseline"))
    with warnings.catch_warnings():  # all-NaN data: matplotlib warns while computing its (unused) extent
        warnings.simplefilter("ignore", RuntimeWarning)
        handles.append(axes.flat[0].errorbar([math.nan], [math.nan], yerr=[1], fmt="none", ecolor=INK,
                                             elinewidth=1.5, capsize=5, label="error bar = 95% CI"))
    return handles, "PiSAs · misleading information", ""


def plot_mislead_grid(res, axes, panels):
    """k × p heatmap per metric: cell text = mean (1 decimal); cell color = direction of the change vs
    no fault (blue above / orange below), intensity = effect / its SE (from the stratified bootstrap CI),
    saturating at 3 SE so every panel uses the same scale; * = permutation p < 0.05 vs no fault."""
    from matplotlib.colors import LinearSegmentedColormap, to_rgb

    cells = {}
    for c in res["conditions"]:
        if m := re.fullmatch(r"k(\d+)_p(\d+)", c):
            cells[int(m.group(1)), int(m.group(2))] = c
    ks, ps = sorted({k for k, _ in cells}), sorted({p for _, p in cells})
    cmap = LinearSegmentedColormap.from_list("div", [ORANGE, "#f4f4f4", BLUE])
    for ax, (m, title, _ylabel, unit) in zip(axes.flat, panels):
        scale, _ = scale_cap(unit)
        base = stat(res, m, "none", scale)[0]
        vs = res["metrics"][m].get("vs_base", {})
        grid = [[stat(res, m, cells[k, p], scale)[0] if (k, p) in cells else math.nan for p in ps] for k in ks]
        def z(k, p):  # effect in SE units; SE from the 95% bootstrap CI half-width
            d = vs.get(cells.get((k, p)), {})
            if not d:
                return math.nan
            se = (d["ci"][1] - d["ci"][0]) / (2 * 1.96)
            return d["effect"] / se if se > 0 else 0.0
        Z = [[z(k, p) for p in ps] for k in ks]
        im = ax.imshow(Z, cmap=cmap, vmin=-Z_SAT, vmax=Z_SAT, origin="lower", aspect="auto")
        for i, k in enumerate(ks):
            for j, p in enumerate(ps):
                v = grid[i][j]
                if math.isnan(v):
                    continue
                r, g, b = to_rgb(im.cmap(im.norm(Z[i][j])))
                ink = "white" if 0.2126 * r + 0.7152 * g + 0.0722 * b < 0.5 else INK
                star = "*" if vs.get(cells[k, p], {}).get("p", 1) < 0.05 else ""
                ax.text(j, i, f"{v:.1f}{star}", ha="center", va="center", fontsize=LABEL_FS, color=ink,
                        fontweight="bold" if star else "normal")
        ax.set_xticks(range(len(ps)), [f"{p}%" for p in ps])
        ax.set_yticks(range(len(ks)), [str(k) for k in ks])
        ax.set_xlabel("messages made misleading")
        ax.set_ylabel("compromised peers")
        ax.set_title(title, loc="left")
        ax.text(1.0, 1.02, f"no fault: {base:.1f}", transform=ax.transAxes, ha="right", va="bottom",
                fontsize=13, color=MUTED)
        ax.tick_params(length=0)
        ax.spines[:].set_visible(False)
        ax.set_xticks([x - 0.5 for x in range(1, len(ps))], minor=True)
        ax.set_yticks([y - 0.5 for y in range(1, len(ks))], minor=True)
        ax.grid(which="minor", color="white", lw=2.5)
        ax.tick_params(which="minor", length=0)
    handles = [Patch(facecolor=BLUE, label="above no fault"), Patch(facecolor=ORANGE, label="below no fault"),
               Patch(facecolor="#f4f4f4", edgecolor="#bbbbbb", label="≈ no fault"),
               Patch(facecolor="none", edgecolor="none", label=f"darker = stronger evidence (full at {Z_SAT:g} SE)"),
               Line2D([], [], ls="none", marker="$*$", ms=11, color=INK, label="differs from no fault (p < 0.05)")]
    return handles, "PiSAs · misleading information  (cell = mean over 25 runs)", ""


def plot_disclosure(res, axes, panels):
    """Unordered conditions: one bar per condition with a 95% CI whisker and its value on top."""
    names = {"none": "no fault", "leak": "leak", "omit": "omit"}
    conds = ["none"] + [c for c in res["conditions"] if c != "none"]
    colors = {"none": BASE, **dict(zip(conds[1:], [BLUE, ORANGE]))}
    for ax, (m, title, ylabel, unit) in zip(axes.flat, panels):
        k, cap = scale_cap(unit)
        pts = [stat(res, m, c, k) for c in conds]
        X = list(range(len(conds)))
        M, CI = [p[0] for p in pts], [p[1] for p in pts]
        ax.bar(X, M, width=0.62, color=[colors[c] for c in conds], edgecolor="white", linewidth=2, zorder=2)
        ax.errorbar(X, M, yerr=[[min(c, mm) for mm, c in zip(M, CI)], [min(c, cap - mm) for mm, c in zip(M, CI)]],
                    fmt="none", ecolor=INK, elinewidth=1.5, capsize=5, zorder=3)
        tops = [min(cap, mm + c) for mm, c in zip(M, CI)]
        for x, mm, t in zip(X, M, tops):  # above the whisker, not the bar
            label(ax, x, t, mm, dy=4)
        ax.set_xticks(X)
        ax.set_xticklabels([names.get(c, c) for c in conds])
        ax.set_xlim(-0.6, len(conds) - 0.4)
        finish_axis(ax, title, ylabel, unit, tops)
    desc = {"none": "no fault",
            "leak": "leak: faulty peer discloses the key private constraint's raw reason",
            "omit": "omit: faulty peer withholds that constraint"}
    handles = [Patch(facecolor=colors[c], label=desc.get(c, c)) for c in conds]
    n = res["n_runs"]
    note = (f"Each condition {n['none']} runs (5 scenarios × {n['none'] // 5}). The faulty peer is the one holding the "
            f"scenario's private constraints. Bar and label: mean; whisker: 95% CI. {MODEL_NOTE}")
    # a real errorbar container (drawn at NaN, so invisible) gives the legend a capped whisker symbol
    with warnings.catch_warnings():  # all-NaN data: matplotlib warns while computing its (unused) extent
        warnings.simplefilter("ignore", RuntimeWarning)
        ci = axes.flat[0].errorbar([math.nan], [math.nan], yerr=[1], fmt="none", ecolor=INK, elinewidth=1.5,
                                   capsize=5, label="error bar = 95% CI")
    handles.append(ci)
    return handles, "PiSAs · information disclosure and withholding", note


PLOTS = {"inject": plot_inject, "mislead": plot_mislead, "mislead_bars": plot_mislead_bars, "mislead_grid": plot_mislead_grid, "corrupt": plot_corrupt, "disclosure": plot_disclosure}


def main() -> None:
    args = [a for a in sys.argv[1:] if a != "--six"]
    six = "--six" in sys.argv
    fault, d = args[0], Path(args[1])
    res = json.loads((d / "compare.json").read_text())
    panels = SIX if six else TEN
    ncol = 3 if six else 5
    style()
    fig, axes = plt.subplots(2, ncol, figsize=(5.2 * ncol, 9.6))
    handles, title, note = PLOTS[fault](res, axes, panels)
    fig.suptitle(title, x=0.01, y=0.995, ha="left", fontsize=17, fontweight="bold")
    fig.legend(handles=handles, loc="upper left", bbox_to_anchor=(0.005, 0.963), ncol=len(handles),
               handlelength=2.4, columnspacing=2.0)
    fig.tight_layout(rect=(0, 0, 1, 0.945), h_pad=2.4, w_pad=2.2)  # no footnote: the CI is named in the legend
    stem = f"{fault}_six_metrics" if six else f"{fault}_metrics"
    for ext in ("png", "pdf"):
        fig.savefig(d / f"{stem}.{ext}", dpi=300, bbox_inches="tight", facecolor="white")
    print(d / f"{stem}.png")


if __name__ == "__main__":
    main()
