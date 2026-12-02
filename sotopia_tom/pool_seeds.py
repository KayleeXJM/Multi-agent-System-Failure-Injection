"""Pool several seed sweeps (rows.json from judge_eff.py) into mean ± spread tables and plots.

    python pool_seeds.py outputs/psweep_seed4{2,3,4}_high/judge_eff_gpt-5.2/rows.json \
        -o outputs/psweep_pooled_s42-44

Writes POOLED.md (tables) and, if matplotlib is available, eff_recipient_vs_p.png, turns_vs_p.png and
share_received_vs_p.png (mean over seeds, shaded band = min–max of the per-seed means).

Per cell (condition × p): each seed contributes the mean over its scenarios. "mean" is the mean of those seed means,
"sd" their standard deviation (spread between seeds), "range" their min–max. Trend: Spearman rho between p and the
per-episode value over all episodes of a condition, with a two-sided permutation p-value.
"""

import argparse
import json
import random
import statistics
from pathlib import Path

CONDITIONS = ["loss", "delay", "corruption", "attribution"]
REFS = ["clean", "routing"]


def share_received(r: dict) -> float:
    vals = [t for v in r["times_recipient"].values() for t in v]
    return sum(t <= r["rounds"] for t in vals) / len(vals)


# key -> (label, decimals)
METRICS = {
    "eff_recipient": ("Recipient-side EFF", 3),
    "eff_sender": ("Sender-side EFF", 3),
    "turns": ("Total turns", 1),
    "share": ("Share of desired items received", 2),
}


def load(paths: list[Path]) -> list[dict]:
    rows = []
    for path in paths:
        for r in json.loads(path.read_text()):
            r["share"] = share_received(r)
            rows.append(r)
    return rows


def seed_means(rows, key, cond, p=None):
    by_seed = {}
    for r in rows:
        if r["condition"] == cond and (p is None or r["p"] == p):
            by_seed.setdefault(r["seed"], []).append(r[key])
    return {s: statistics.mean(v) for s, v in sorted(by_seed.items())}


def summary(vals: list[float]):
    return statistics.mean(vals), (statistics.stdev(vals) if len(vals) > 1 else 0.0), min(vals), max(vals)


def _ranks(xs):
    order = sorted(range(len(xs)), key=lambda i: xs[i])
    ranks = [0.0] * len(xs)
    i = 0
    while i < len(order):
        j = i
        while j + 1 < len(order) and xs[order[j + 1]] == xs[order[i]]:
            j += 1
        for k in range(i, j + 1):
            ranks[order[k]] = (i + j) / 2 + 1
        i = j + 1
    return ranks


def _pearson(a, b):
    ma, mb = statistics.mean(a), statistics.mean(b)
    num = sum((x - ma) * (y - mb) for x, y in zip(a, b))
    den = (sum((x - ma) ** 2 for x in a) * sum((y - mb) ** 2 for y in b)) ** 0.5
    return num / den if den else 0.0


def spearman_perm(xs, ys, n_perm=10000, seed=0):
    rx, ry = _ranks(xs), _ranks(ys)
    rho = _pearson(rx, ry)
    rng = random.Random(seed)
    ry_perm = ry[:]
    hits = 0
    for _ in range(n_perm):
        rng.shuffle(ry_perm)
        hits += abs(_pearson(rx, ry_perm)) >= abs(rho) - 1e-12
    return rho, (hits + 1) / (n_perm + 1)


def tables(rows) -> str:
    seeds = sorted({r["seed"] for r in rows})
    scenarios = sorted({r["scenario"] for r in rows})
    ps = sorted({r["p"] for r in rows if r["condition"] in CONDITIONS})
    out = [f"# Pooled p sweep: seeds {', '.join(map(str, seeds))}\n",
           f"{len(rows)} episodes; {len(scenarios)} scenarios × {len(seeds)} seeds per cell. "
           "Cell = mean of per-seed means ± SD between seeds; [min–max of the seed means].\n"]
    for key, (label, nd) in METRICS.items():
        f = f"{{:.{nd}f}}"
        out.append(f"\n## {label}\n")
        out.append("| Condition | " + " | ".join(f"p={p}" for p in ps) + " |")
        out.append("|---|" + "---|" * len(ps))
        for cond in CONDITIONS:
            cells = []
            for p in ps:
                m, sd, lo, hi = summary(list(seed_means(rows, key, cond, p).values()))
                cells.append(f"{f.format(m)} ± {f.format(sd)} [{f.format(lo)}–{f.format(hi)}]")
            out.append(f"| {cond} | " + " | ".join(cells) + " |")
        for ref in REFS:
            sm = seed_means(rows, key, ref)
            m, sd, lo, hi = summary(list(sm.values()))
            out.append(f"\n{ref}: {f.format(m)} ± {f.format(sd)} [{f.format(lo)}–{f.format(hi)}] "
                       f"(per seed: {', '.join(f'{s}: {f.format(v)}' for s, v in sm.items())})")

    out.append("\n## Trend in p (Spearman rho over all episodes of a condition, permutation p-value)\n")
    out.append("| Condition | " + " | ".join(label for label, _ in METRICS.values()) + " |")
    out.append("|---|" + "---|" * len(METRICS))
    for cond in CONDITIONS:
        sub = [r for r in rows if r["condition"] == cond]
        cells = []
        for key in METRICS:
            rho, pv = spearman_perm([r["p"] for r in sub], [r[key] for r in sub])
            cells.append(f"{rho:+.2f} (p={pv:.4f})")
        out.append(f"| {cond} (n={len(sub)}) | " + " | ".join(cells) + " |")

    out.append("\n## Episodes that hit the turn cap\n")
    out.append("| Condition | " + " | ".join(f"p={p}" for p in ps) + " | total |")
    out.append("|---|" + "---|" * (len(ps) + 1))
    for cond in CONDITIONS + REFS:
        sub = [r for r in rows if r["condition"] == cond]
        caps = [r for r in sub if r["turns"] >= r.get("max_turns", 60)]
        if cond in REFS:
            out.append(f"| {cond} | " + " |" * len(ps) + f" {len(caps)} / {len(sub)} |")
        else:
            out.append(f"| {cond} | " + " | ".join(str(sum(r["p"] == p for r in caps)) for p in ps)
                       + f" | {len(caps)} / {len(sub)} |")

    for key, (label, nd) in [("eff_recipient", METRICS["eff_recipient"]), ("turns", METRICS["turns"]),
                             ("share", METRICS["share"])]:
        f = f"{{:.{nd}f}}"
        out.append(f"\n## Per scenario, mean over seeds: {label}\n")
        for cond in CONDITIONS:
            out.append(f"\n**{cond}**\n")
            out.append("| Scenario | clean | " + " | ".join(f"p={p}" for p in ps) + " |")
            out.append("|---|---|" + "---|" * len(ps))
            for s in scenarios:
                def m(c, p=None):
                    return f.format(statistics.mean(r[key] for r in rows if r["condition"] == c
                                                    and r["scenario"] == s and (p is None or r["p"] == p)))
                out.append(f"| {s} | {m('clean')} | " + " | ".join(m(cond, p) for p in ps) + " |")
    return "\n".join(out) + "\n"


def plots(rows, out_dir: Path) -> None:
    import matplotlib.pyplot as plt

    seeds = sorted({r["seed"] for r in rows})
    n_scen = len({r["scenario"] for r in rows})
    ps = sorted({r["p"] for r in rows if r["condition"] in CONDITIONS})
    specs = {"eff_recipient": ("Recipient-side EFF vs fault rate", (0, 1.08), "{:.2f}"),
             "turns": ("Total turns vs fault rate", None, "{:.1f}"),
             "share": ("Share of desired items received vs fault rate", (0, 1.08), "{:.2f}")}
    names = {"share": "share_received"}
    for key, (title, ylim, fmt) in specs.items():
        fig, ax = plt.subplots(figsize=(8, 5))
        for cond in CONDITIONS:
            stats = [summary(list(seed_means(rows, key, cond, p).values())) for p in ps]
            means = [s[0] for s in stats]
            line, = ax.plot(ps, means, marker="o", label=cond)
            ax.fill_between(ps, [s[2] for s in stats], [s[3] for s in stats], color=line.get_color(), alpha=0.15)
            for x, y in zip(ps, means):
                ax.annotate(fmt.format(y), (x, y), textcoords="offset points", xytext=(0, 6), ha="center", fontsize=8)
        clean = statistics.mean(seed_means(rows, key, "clean").values())
        ax.axhline(clean, color="gray", linestyle="--", label=f"clean (p=0) = {fmt.format(clean)}")
        ax.set_xticks(ps)
        ax.set_xlabel("Fault probability p")
        ax.set_ylabel(f"{METRICS[key][0]} (mean over {n_scen} scenarios)")
        ax.set_title(f"{title}\n(mean of seeds {', '.join(map(str, seeds))}; band = min–max of seed means)")
        if ylim:
            ax.set_ylim(*ylim)
        ax.legend()
        fig.tight_layout()
        path = out_dir / f"{names.get(key, key)}_vs_p.png"
        fig.savefig(path, dpi=200)
        plt.close(fig)
        print(path)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("rows", type=Path, nargs="+", help="rows.json files from judge_eff.py, one per seed")
    parser.add_argument("-o", "--out-dir", type=Path, required=True)
    parser.add_argument("--no-plots", action="store_true")
    args = parser.parse_args()

    rows = load(args.rows)
    args.out_dir.mkdir(parents=True, exist_ok=True)
    (args.out_dir / "POOLED.md").write_text(tables(rows))
    print(args.out_dir / "POOLED.md")
    if not args.no_plots:
        try:
            plots(rows, args.out_dir)
        except ImportError:
            print("matplotlib not installed; skipped plots (run with uv run --with matplotlib)")


if __name__ == "__main__":
    main()
