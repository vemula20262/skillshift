"""Draw the report figures from the committed pool and grid results.

Writes pool_composition.png, results_by_selector.png and identical_feedback.png.

Example:
  python3 scripts/make_figures.py
"""
import argparse
import csv
import json
from collections import defaultdict
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
POOLS = ("C0", "C1_50", "C3")
SELECTORS = (
    ("unfiltered", "Unfiltered"),
    ("exact_dedup", "Exact dedup"),
    ("semantic_dedup", "Semantic dedup"),
    ("source_balanced", "Source balanced"),
    ("source_behavior", "Source behavior"),
)
DPI = 300


def read_rows(path):
    with open(path, newline="") as f:
        return list(csv.DictReader(f))


def pool_composition(pool_stats, out):
    rows = {r["pool_name"]: r for r in read_rows(pool_stats)}
    fig, axes = plt.subplots(len(POOLS), 1, figsize=(3.4, 4.2), sharex=True)
    for ax, pool in zip(axes, POOLS):
        counts = json.loads(rows[pool]["source_counts"])
        heights = sorted(counts.values(), reverse=True)
        ax.bar(range(len(heights)), heights)
        ax.set_title(f"{pool} ({rows[pool]['total']} records)", fontsize=9)
    axes[-1].set_xlabel("Development task")
    fig.supylabel("Times in pool")
    fig.tight_layout()
    fig.savefig(out, dpi=DPI)
    plt.close(fig)


def starting_score(per_task):
    # The parent skill is the same in every run, so any one run gives its score.
    solved = defaultdict(int)
    for r in read_rows(per_task):
        solved[r["run_id"]] += int(r["parent_solved"])
    return next(iter(solved.values()))


def results_by_selector(comparison, per_task, out):
    stats = {(r["pool"], r["selector"]): r for r in read_rows(comparison) if r["pool"] in POOLS}
    width = 0.8 / len(SELECTORS)
    fig, ax = plt.subplots(figsize=(5.5, 4))
    for i, (key, label) in enumerate(SELECTORS):
        xs = [p + (i - (len(SELECTORS) - 1) / 2) * width for p in range(len(POOLS))]
        means = [float(stats[(pool, key)]["mean_test"]) for pool in POOLS]
        sds = [float(stats[(pool, key)]["sd_test"]) for pool in POOLS]
        ax.bar(xs, means, width, yerr=sds, capsize=2, label=label)
    ax.axhline(starting_score(per_task), linestyle="--", color="gray", label="Starting skill")
    ax.set_xticks(range(len(POOLS)))
    ax.set_xticklabels(POOLS)
    ax.set_xlabel("Feedback pool")
    ax.set_ylabel("Test tasks solved (out of 30)")
    ax.set_ylim(0, 30)
    ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.2), ncol=3, fontsize=8)
    fig.tight_layout()
    # bbox_inches keeps the legend below the axes inside the image
    fig.savefig(out, dpi=DPI, bbox_inches="tight")
    plt.close(fig)


def identical_feedback(pairs, out):
    fig, ax = plt.subplots(figsize=(4.5, 4))
    for r in read_rows(pairs):
        ys = [int(r["unfiltered_test"]), int(r["source_balanced_test"])]
        ax.plot([0, 1], ys, marker="o", label=f"{r['pool']}, seed {r['seed']}")
    ax.set_xticks([0, 1])
    ax.set_xticklabels(["Unfiltered", "Source balanced"])
    ax.set_xlim(-0.3, 1.3)
    ax.set_ylabel("Test tasks solved (out of 30)")
    ax.legend(fontsize=8)
    fig.tight_layout()
    fig.savefig(out, dpi=DPI)
    plt.close(fig)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--out", type=Path, default=ROOT / "figures", help="folder for the PNG files")
    args = parser.parse_args(argv)
    args.out.mkdir(parents=True, exist_ok=True)

    analysis = ROOT / "results" / "analysis"
    per_task = ROOT / "results" / "grid_openrouter" / "report" / "test_per_task.csv"
    pool_composition(ROOT / "pools" / "grid" / "pool_stats.csv", args.out / "pool_composition.png")
    results_by_selector(analysis / "selector_comparison.csv", per_task,
                        args.out / "results_by_selector.png")
    identical_feedback(analysis / "identical_feedback.csv", args.out / "identical_feedback.png")
    for name in ("pool_composition", "results_by_selector", "identical_feedback"):
        print(args.out / f"{name}.png")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
