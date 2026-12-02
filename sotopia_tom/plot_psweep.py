"""Plot recipient-side EFF and total turns vs fault rate p (default matplotlib style).

Reads rows.json written by judge_eff.py. One line per fault condition (mean over scenarios),
clean (p=0) as a dashed horizontal line, the value printed next to every point.

    python plot_psweep.py outputs/psweep_seed43_high/judge_eff_gpt-5.2/rows.json \
        -o outputs/psweep_seed43_high/figures

Needs matplotlib (pip install matplotlib, or: uv run --no-project --with matplotlib python plot_psweep.py ...).
"""

import argparse
import json
import statistics
from pathlib import Path

import matplotlib.pyplot as plt

CONDITIONS = ["loss", "delay", "corruption", "attribution"]

# metric key -> (title, y label, y limits or None, value format)
METRICS = {
    "eff_recipient": ("Recipient-side EFF vs fault rate", "Recipient-side EFF", (0, 1.08), "{:.2f}"),
    "turns": ("Total turns vs fault rate", "Total turns", None, "{:.1f}"),
}


def mean_of(rows: list[dict], key: str, condition: str, p: float | None = None) -> float:
    return statistics.mean(r[key] for r in rows if r["condition"] == condition and (p is None or r["p"] == p))


def plot(rows: list[dict], key: str, out_path: Path) -> None:
    title, ylabel, ylim, fmt = METRICS[key]
    ps = sorted({r["p"] for r in rows if r["condition"] in CONDITIONS})
    seeds = sorted({r["seed"] for r in rows})
    n_scenarios = len({r["scenario"] for r in rows})

    fig, ax = plt.subplots(figsize=(8, 5))
    for cond in CONDITIONS:
        ys = [mean_of(rows, key, cond, p) for p in ps]
        ax.plot(ps, ys, marker="o", label=cond)
        for x, y in zip(ps, ys):
            ax.annotate(fmt.format(y), (x, y), textcoords="offset points", xytext=(0, 6),
                        ha="center", fontsize=8)

    clean = mean_of(rows, key, "clean")
    ax.axhline(clean, color="gray", linestyle="--", label=f"clean (p=0) = {fmt.format(clean)}")

    ax.set_xticks(ps)
    ax.set_xlabel("Fault probability p")
    ax.set_ylabel(f"{ylabel} (mean over {n_scenarios} scenarios)")
    ax.set_title(f"{title} (seed {', '.join(map(str, seeds))})")
    if ylim:
        ax.set_ylim(*ylim)
    ax.legend()
    fig.tight_layout()
    fig.savefig(out_path, dpi=200)
    plt.close(fig)
    print(out_path)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("rows", type=Path, help="rows.json from judge_eff.py")
    parser.add_argument("-o", "--out-dir", type=Path, required=True)
    args = parser.parse_args()

    rows = json.loads(args.rows.read_text())
    args.out_dir.mkdir(parents=True, exist_ok=True)
    for key in METRICS:
        plot(rows, key, args.out_dir / f"{key}_vs_p.png")


if __name__ == "__main__":
    main()
