#!/usr/bin/env python3
"""Cross-model figure: success per arm for each run, raw vs integrity-adjusted.

usage: python harness/cross_model.py   (after analyze.py + integrity_audit.py on both runs)
writes figures/cross_model_comparison.png
"""
import json
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parent))
import analyze as A  # noqa: E402

RUNS = [("results", "Haiku 5.5 · our runbook"), ("results_deepseek", "DeepSeek-V4.1-Flash · our runbook"),
        ("results_deepseek_appendix_v2", "DeepSeek-V4.1-Flash · paper App. A runbook")]
RUNS = [r for r in RUNS if (Path(__file__).resolve().parents[1] / r[0] / "summary.json").exists()]
ARMS = ["vanilla", "softplan", "statem"]

fig, axes = plt.subplots(1, len(RUNS), figsize=(5 * len(RUNS), 4.2), sharey=True)
for ax, (run, title) in zip(axes, RUNS):
    res = A.ROOT / run
    summ = json.loads((res / "summary.json").read_text())["arms"]
    flags = json.loads((res / "integrity_flags.json").read_text()) if (res / "integrity_flags.json").exists() else {}
    for i, arm in enumerate(ARMS):
        s = summ[arm]; n = 12
        raw = s["successes"]
        contaminated = 0
        for t, v in flags.items():
            if f"__{arm}__" in t and v["benchmark_fetch_cmds"]:
                r = json.loads((res / "raw" / t / "result.json").read_text())
                contaminated += r["success"]
        clean = raw - contaminated
        ax.bar(i, 100 * clean / n, width=0.6, color=A.COLOR[arm], zorder=2)
        if contaminated:
            ax.bar(i, 100 * contaminated / n, bottom=100 * clean / n + 0.6, width=0.6, color="none",
                   edgecolor=A.COLOR[arm], hatch="///", linewidth=1.2, zorder=2)
            ax.text(i, 100 * raw / n + 2, f"+{contaminated} flagged\nby integrity audit", ha="center", va="bottom",
                    fontsize=8.5, color=A.INK2)
        ax.text(i, 3, f"{clean}/{n}", ha="center", va="bottom", color="white", fontweight="bold", fontsize=11)
    ax.set_xticks(range(len(ARMS)), [A.SHORT[a] for a in ARMS])
    ax.set_title(title, loc="left", fontweight="bold", fontsize=11)
    ax.set_ylim(0, 112); ax.set_yticks(range(0, 101, 20))
    ax.grid(False); ax.grid(axis="y", color=A.GRID, zorder=0)
axes[0].set_ylabel("Trials passed (%)")
fig.text(0.01, 0.01, "Same harness and tasks; panels differ in model and/or runbook (soft plan = the same runbook as plain text; the App. A panel also adds a "
         "project-directory note).\nSolid = clean passes; hatched = passes in trials flagged for fetching benchmark or task-source material from GitHub "
         "(counted as failures in the adjusted analysis).", fontsize=8.5, color=A.INK2)
fig.tight_layout(rect=(0, 0.09, 1, 1))
fig.savefig(A.ROOT / "figures" / "cross_model_comparison.png", dpi=200)
print("wrote figures/cross_model_comparison.png")
