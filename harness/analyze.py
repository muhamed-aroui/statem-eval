#!/usr/bin/env python3
"""Aggregate results/raw/*/result.json -> metrics.csv, summary.json, tables, figures.

Statistics
- Primary metric: trial success (Terminal-Bench reward == 1, all tests pass).
- Secondary: partial credit = tests_passed / tests_total (verifier pytest cases).
- 95% CIs: cluster bootstrap over tasks (resample tasks, keep all trials of a task),
  10,000 resamples, fixed RNG seed. Tasks, not trials, are the unit of generalisation.
- Paired tests: trials are paired by (task, seed) across arms; exact McNemar
  (two-sided binomial on discordant pairs) for success; Wilcoxon signed-rank for
  partial credit. With 12 pairs these tests have low power and are reported as such.
"""
from __future__ import annotations

import json
import os
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from scipy import stats  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
# Override with env vars to analyse a second run (e.g. results_deepseek/, figures_deepseek/).
RES = Path(os.environ.get("TB_RESULTS_DIR", ROOT / "results")).resolve()
RAW = RES / "raw"
FIG = Path(os.environ.get("TB_FIGURES_DIR", ROOT / "figures")).resolve()
CFG = json.loads((ROOT / "configs" / "experiment.json").read_text())
ARMS = [a for a in ["vanilla", "softplan", "statem", "statem_nohook"]]
LABEL = {"vanilla": "Vanilla Claude Code", "softplan": "Soft plan (same procedure, text only)",
         "statem": "StateM runtime + stop hook", "statem_nohook": "StateM, no stop hook"}
SHORT = {"vanilla": "Vanilla", "softplan": "Soft plan", "statem": "StateM", "statem_nohook": "StateM (no hook)"}
# Reference categorical palette, slots 1-3 (validated all-pairs for 3 series, light mode).
COLOR = {"vanilla": "#2a78d6", "softplan": "#eb6834", "statem": "#1baf7a", "statem_nohook": "#eda100"}
INK, INK2, GRID, SURF = "#0b0b0b", "#52514e", "#e4e3df", "#fcfcfb"
B = 10_000
rng = np.random.default_rng(20261211)

plt.rcParams.update({
    "figure.facecolor": SURF, "axes.facecolor": SURF, "savefig.facecolor": SURF,
    "axes.edgecolor": GRID, "axes.labelcolor": INK2, "xtick.color": INK2, "ytick.color": INK2,
    "text.color": INK, "font.size": 10, "axes.titlesize": 11.5, "axes.titleweight": "semibold",
    "axes.spines.top": False, "axes.spines.right": False, "axes.grid": True, "grid.color": GRID,
    "grid.linewidth": 0.8, "axes.axisbelow": True, "legend.frameon": False,
})


def classify_denials(stream: Path) -> dict:
    """Split rejected Bash calls into (a) Claude Code's built-in safety check and
    (b) this harness's rule that `statem` must be invoked as a standalone command."""
    out = {"safety_denials": 0, "harness_denials": 0, "first_safety_denied_cmd": None}
    cmds = {}
    for line in stream.read_text(errors="replace").splitlines():
        try:
            e = json.loads(line)
        except json.JSONDecodeError:
            continue
        if e.get("type") == "assistant":
            for b in e["message"].get("content") or []:
                if b.get("type") == "tool_use":
                    cmds[b["id"]] = (b.get("input") or {}).get("command", "")
        elif e.get("type") == "user" and isinstance(e["message"].get("content"), list):
            for b in e["message"]["content"]:
                if b.get("type") != "tool_result" or not b.get("is_error"):
                    continue
                txt = json.dumps(b.get("content"))
                if "statem" in txt and ("standalone" in txt or "own line" in txt):
                    out["harness_denials"] += 1
                elif "permission" in txt.lower() and "denied" in txt.lower():
                    out["safety_denials"] += 1
                    if out["first_safety_denied_cmd"] is None:
                        out["first_safety_denied_cmd"] = cmds.get(b["tool_use_id"], "")[:300]
    return out


def load() -> pd.DataFrame:
    rows = []
    for p in sorted(RAW.glob("*/result.json")):
        r = json.loads(p.read_text())
        r.update(classify_denials(p.parent / "agent_stream.jsonl"))
        rows.append(r)
    df = pd.DataFrame(rows)
    df["partial"] = df["tests_passed"] / df["tests_total"]
    df.loc[df["tests_total"].isna(), "partial"] = 0.0
    return df


def cluster_boot(df, col, arm):
    sub = df[df.arm == arm]
    tasks = sub.task.unique()
    per_task = sub.groupby("task")[col].agg(["sum", "count"])
    idx = rng.integers(0, len(tasks), size=(B, len(tasks)))
    s = per_task.loc[tasks, "sum"].to_numpy()[idx].sum(1)
    n = per_task.loc[tasks, "count"].to_numpy()[idx].sum(1)
    return np.percentile(s / n, [2.5, 97.5])


def paired_diff_boot(df, col, a, b):
    """Cluster bootstrap CI for mean(b) - mean(a), pairing by task."""
    pa = df[df.arm == a].groupby("task")[col].mean()
    pb = df[df.arm == b].groupby("task")[col].mean()
    tasks = sorted(set(pa.index) & set(pb.index))
    d = (pb.loc[tasks] - pa.loc[tasks]).to_numpy()
    idx = rng.integers(0, len(tasks), size=(B, len(tasks)))
    return float(d.mean()), np.percentile(d[idx].mean(1), [2.5, 97.5])


def mcnemar(df, a, b):
    m = df[df.arm.isin([a, b])].pivot_table(index=["task", "seed"], columns="arm", values="success").dropna()
    b_only = int(((m[b] == 1) & (m[a] == 0)).sum())
    a_only = int(((m[a] == 1) & (m[b] == 0)).sum())
    n = a_only + b_only
    p = 1.0 if n == 0 else float(stats.binomtest(b_only, n, 0.5).pvalue)
    return {"pairs": int(len(m)), "b_wins": b_only, "a_wins": a_only, "p_exact": p}


def wilcoxon(df, col, a, b):
    m = df[df.arm.isin([a, b])].pivot_table(index=["task", "seed"], columns="arm", values=col).dropna()
    d = m[b] - m[a]
    if (d != 0).sum() == 0:
        return {"pairs": int(len(m)), "p": 1.0}
    return {"pairs": int(len(m)), "p": float(stats.wilcoxon(m[b], m[a], zero_method="wilcox").pvalue)}


def main():
    df = load()
    arms = [a for a in ARMS if a in set(df.arm)]
    df.to_csv(RES / "metrics.csv", index=False)

    # ---- per-arm summary
    summ = {}
    for a in arms:
        s = df[df.arm == a]
        lo, hi = cluster_boot(df, "success", a)
        plo, phi = cluster_boot(df, "partial", a)
        cov = s.groupby("task").success.max()
        summ[a] = {
            "trials": int(len(s)), "successes": int(s.success.sum()),
            "success_rate": float(s.success.mean()), "success_ci95": [float(lo), float(hi)],
            "partial_credit": float(s.partial.mean()), "partial_ci95": [float(plo), float(phi)],
            "task_coverage": f"{int(cov.sum())}/{len(cov)}",
            "agent_timeouts": int(s.agent_timed_out.sum()),
            "agent_wall_sec_median": float(s.agent_wall_sec.median()), "agent_wall_sec_mean": float(s.agent_wall_sec.mean()),
            "turns_median": float(s.num_turns.median()), "bash_calls_mean": float(s.bash_calls.mean()),
            "statem_calls_mean": float(s.statem_calls.mean()),
            "cost_usd_mean": float(s.cost_usd_api_equiv.mean()), "cost_usd_total": float(s.cost_usd_api_equiv.sum()),
            "output_tokens_mean": float(s.output_tokens.mean()),
            "cost_per_success_usd": float(s.cost_usd_api_equiv.sum() / s.success.sum()) if s.success.sum() else None,
            "container_peak_mem_mib_median": float(s.container_peak_mem_mib.median()),
            "stop_hook_continuations_total": int(s.stop_hook_continuations.sum()),
            "agent_active_sec_median": float(s.agent_active_sec.median()),
            "trials_with_background_task": int((s.background_tasks > 0).sum()),
            "trials_with_safety_denial": int((s.safety_denials > 0).sum()),
            "failures_after_safety_denial": int(((s.safety_denials > 0) & (s.success == 0)).sum()),
            "recovered_after_safety_denial": int(((s.safety_denials > 0) & (s.success == 1)).sum()),
            "failures_without_safety_denial": int(((s.safety_denials == 0) & (s.success == 0)).sum()),
            "harness_statem_rule_denials_total": int(s.harness_denials.sum()),
        }
        if a.startswith("statem"):
            summ[a]["final_state_counts"] = s.statem_final_state.fillna("unknown").value_counts().to_dict()
            summ[a]["reached_handoff_rate"] = float((s.statem_final_state == "handoff").mean())

    comps = []
    for a, b in [("vanilla", "softplan"), ("softplan", "statem"), ("vanilla", "statem"), ("statem", "statem_nohook")]:
        if a in arms and b in arms:
            d, (lo, hi) = paired_diff_boot(df, "success", a, b)
            dp, (plo, phi) = paired_diff_boot(df, "partial", a, b)
            comps.append({"a": a, "b": b, "delta_success_pp": 100 * d, "delta_success_ci95_pp": [100 * lo, 100 * hi],
                          "mcnemar": mcnemar(df, a, b), "delta_partial_pp": 100 * dp,
                          "delta_partial_ci95_pp": [100 * plo, 100 * phi], "wilcoxon_partial": wilcoxon(df, "partial", a, b),
                          "delta_cost_usd_mean": float(df[df.arm == b].cost_usd_api_equiv.mean() - df[df.arm == a].cost_usd_api_equiv.mean()),
                          "delta_wall_sec_median": float(df[df.arm == b].agent_wall_sec.median() - df[df.arm == a].agent_wall_sec.median())})

    per_task = df.pivot_table(index="task", columns="arm", values="success", aggfunc="sum").reindex(columns=arms)
    per_task_partial = df.pivot_table(index="task", columns="arm", values="partial", aggfunc="mean").reindex(columns=arms)
    out = {"config": CFG, "n_trials": int(len(df)), "arms": summ, "comparisons": comps,
           "per_task_successes": per_task.fillna(0).astype(int).to_dict(),
           "per_task_partial_credit": per_task_partial.round(3).to_dict()}
    (RES / "summary.json").write_text(json.dumps(out, indent=2, default=float))

    # ---- markdown tables
    n_seeds = df.groupby(["task", "arm"]).size().max()
    lines = ["| Arm | Success (trials) | 95% CI (task-cluster bootstrap) | Partial credit | Task coverage | Median agent time (s) | Mean cost/trial (USD, API-equiv.) | Cost per success (USD) | Timeouts |",
             "|---|---|---|---|---|---|---|---|---|"]
    for a in arms:
        s = summ[a]
        cps = f"{s['cost_per_success_usd']:.3f}" if s["cost_per_success_usd"] else "—"
        lines.append(f"| {LABEL[a]} | {s['successes']}/{s['trials']} ({100*s['success_rate']:.1f}%) | "
                     f"[{100*s['success_ci95'][0]:.1f}, {100*s['success_ci95'][1]:.1f}] | {100*s['partial_credit']:.1f}% | "
                     f"{s['task_coverage']} | {s['agent_wall_sec_median']:.0f} | {s['cost_usd_mean']:.3f} | {cps} | {s['agent_timeouts']} |")
    lines += ["", "| Comparison (B − A) | Δ success (pp) | 95% CI | McNemar B-wins / A-wins, exact p | Δ partial credit (pp) | 95% CI | Wilcoxon p | Δ mean cost (USD) | Δ median time (s) |",
              "|---|---|---|---|---|---|---|---|---|"]
    for c in comps:
        m = c["mcnemar"]
        lines.append(f"| {SHORT[c['b']]} − {SHORT[c['a']]} | {c['delta_success_pp']:+.1f} | [{c['delta_success_ci95_pp'][0]:+.1f}, {c['delta_success_ci95_pp'][1]:+.1f}] | "
                     f"{m['b_wins']} / {m['a_wins']}, p={m['p_exact']:.2f} | {c['delta_partial_pp']:+.1f} | "
                     f"[{c['delta_partial_ci95_pp'][0]:+.1f}, {c['delta_partial_ci95_pp'][1]:+.1f}] | {c['wilcoxon_partial']['p']:.2f} | "
                     f"{c['delta_cost_usd_mean']:+.3f} | {c['delta_wall_sec_median']:+.0f} |")
    lines += ["", f"Per-task successes (out of {n_seeds} trials) and mean partial credit:", "",
              "| Task | " + " | ".join(SHORT[a] for a in arms) + " |", "|---|" + "---|" * len(arms)]
    for t in per_task.index:
        cells = [f"{int(per_task.loc[t, a]) if not pd.isna(per_task.loc[t, a]) else 0}/{n_seeds} ({100*per_task_partial.loc[t, a]:.0f}%)" for a in arms]
        lines.append(f"| {t} | " + " | ".join(cells) + " |")
    (RES / "tables.md").write_text("\n".join(lines) + "\n")

    figures(df, arms, summ, comps, per_task, per_task_partial, n_seeds)
    print("\n".join(lines))


def figures(df, arms, summ, comps, per_task, per_task_partial, n_seeds):
    FIG.mkdir(exist_ok=True)
    x = np.arange(len(arms))
    # 1. performance comparison: success + partial credit with task-cluster CIs, trial dots
    fig, axes = plt.subplots(1, 2, figsize=(10, 4.2))
    for ax, key, ci, title in [(axes[0], "success_rate", "success_ci95", "Task success rate (all tests pass)"),
                               (axes[1], "partial_credit", "partial_ci95", "Partial credit (fraction of verifier tests passed)")]:
        vals = [100 * summ[a][key] for a in arms]
        lo = [100 * (summ[a][key] - summ[a][ci][0]) for a in arms]
        hi = [100 * (summ[a][ci][1] - summ[a][key]) for a in arms]
        ax.bar(x, vals, width=0.55, color=[COLOR[a] for a in arms], edgecolor=SURF, linewidth=2)
        ax.errorbar(x, vals, yerr=[lo, hi], fmt="none", ecolor=INK2, elinewidth=1.2, capsize=4)
        for i, v in enumerate(vals):
            ax.text(i, 2, f"{v:.0f}%", ha="center", va="bottom", color=SURF, fontweight="semibold")
        ax.set_xticks(x, [SHORT[a] for a in arms]); ax.set_ylim(0, 100); ax.set_ylabel("%")
        ax.set_title(title, loc="left"); ax.grid(axis="x", visible=False)
    fig.text(0.01, 0.005, f"Claude Code ({', '.join(sorted(df.model.unique()))}) on {len(per_task)} Terminal-Bench 2.1 tasks × {n_seeds} trials per arm. "
             "Error bars: 95% cluster-bootstrap CI over tasks.", color=INK2, fontsize=8.5)
    fig.tight_layout(rect=(0, 0.04, 1, 1)); fig.savefig(FIG / "performance_comparison.png", dpi=200); plt.close(fig)

    # 2. per-task heatmap (successes out of n_seeds), sequential single hue
    from matplotlib.colors import LinearSegmentedColormap
    cmap = LinearSegmentedColormap.from_list("blue_seq", ["#eef4fc", "#86b6ef", "#2a78d6", "#104281"])
    fig, ax = plt.subplots(figsize=(6.8, 0.55 * len(per_task) + 1.4))
    M = per_task_partial.to_numpy(dtype=float)
    ax.imshow(M, cmap=cmap, vmin=0, vmax=1, aspect="auto")
    for i, t in enumerate(per_task.index):
        for j, a in enumerate(arms):
            s = per_task.loc[t, a]; p = per_task_partial.loc[t, a]
            ax.text(j, i, f"{0 if pd.isna(s) else int(s)}/{n_seeds}\n{100*p:.0f}% tests", ha="center", va="center",
                    fontsize=8.5, color=SURF if p > 0.55 else INK)
    ax.set_xticks(range(len(arms)), [SHORT[a] for a in arms]); ax.set_yticks(range(len(per_task)), per_task.index)
    ax.grid(False); ax.tick_params(length=0)
    for s in ax.spines.values():
        s.set_visible(False)
    ax.set_title("Per-task outcome: full successes / trials, and mean tests passed", loc="left")
    fig.tight_layout(); fig.savefig(FIG / "per_task_heatmap.png", dpi=200); plt.close(fig)

    # 3. efficiency: wall time, cost, turns (separate panels, one axis each)
    fig, axes = plt.subplots(1, 3, figsize=(11, 3.8))
    for ax, col, title, scale in [(axes[0], "agent_wall_sec", "Agent wall-clock per trial (s)", 1),
                                  (axes[1], "cost_usd_api_equiv", "API-equivalent cost per trial (USD)", 1),
                                  (axes[2], "num_turns", "Agent turns per trial", 1)]:
        data = [df[df.arm == a][col].dropna().to_numpy() * scale for a in arms]
        bp = ax.boxplot(data, positions=x, widths=0.5, patch_artist=True, showfliers=False,
                        medianprops={"color": INK, "linewidth": 1.5}, whiskerprops={"color": INK2}, capprops={"color": INK2})
        for patch, a in zip(bp["boxes"], arms):
            patch.set_facecolor(COLOR[a]); patch.set_alpha(0.35); patch.set_edgecolor(COLOR[a])
        for i, (d, a) in enumerate(zip(data, arms)):
            jitter = rng.uniform(-0.12, 0.12, len(d))
            ax.scatter(i + jitter, d, s=22, color=COLOR[a], edgecolor=SURF, linewidth=1, zorder=3)
        ax.set_xticks(x, [SHORT[a] for a in arms]); ax.set_title(title, loc="left"); ax.grid(axis="x", visible=False)
    fig.tight_layout(); fig.savefig(FIG / "efficiency_comparison.png", dpi=200); plt.close(fig)

    # 4. decomposition ("ablation"): procedure-content effect vs runtime effect
    names = {("vanilla", "softplan"): "Procedure as text\n(Soft plan − Vanilla)",
             ("softplan", "statem"): "Runtime + gates + stop hook\n(StateM − Soft plan)",
             ("vanilla", "statem"): "Total StateM effect\n(StateM − Vanilla)",
             ("statem", "statem_nohook"): "Remove stop hook\n(no-hook − StateM)"}
    cs = [c for c in comps if (c["a"], c["b"]) in names]
    fig, axes = plt.subplots(1, 2, figsize=(10.5, 0.75 * len(cs) + 1.8), sharey=True)
    for ax, key, title in [(axes[0], "success", "Δ task success (pp)"), (axes[1], "partial", "Δ partial credit (pp)")]:
        for i, c in enumerate(cs):
            d = c[f"delta_{key}_pp"]; lo, hi = c[f"delta_{key}_ci95_pp"]
            col = COLOR[c["b"]]
            ax.plot([lo, hi], [i, i], color=col, linewidth=2, solid_capstyle="round")
            ax.scatter([d], [i], s=60, color=col, edgecolor=SURF, linewidth=2, zorder=3)
            ax.text(d, i + 0.22, f"{d:+.1f}", ha="center", va="bottom", fontsize=9, color=INK)
        ax.axvline(0, color=INK2, linewidth=1)
        ax.set_yticks(range(len(cs)), [names[(c["a"], c["b"])] for c in cs]); ax.invert_yaxis()
        ax.set_title(title, loc="left"); ax.grid(axis="y", visible=False)
    fig.text(0.01, 0.01, "Points: mean paired difference over tasks; bars: 95% cluster-bootstrap CI.", color=INK2, fontsize=8.5)
    fig.tight_layout(rect=(0, 0.05, 1, 1)); fig.savefig(FIG / "ablation_study.png", dpi=200); plt.close(fig)

    # 5. failure attribution: outcome x Claude Code safety denial, per arm (status palette)
    cats = [("pass, no denial", lambda d: (d.success == 1) & (d.safety_denials == 0), "#0ca30c", None),
            ("pass after safety denial", lambda d: (d.success == 1) & (d.safety_denials > 0), "#0ca30c", "///"),
            ("fail after safety denial", lambda d: (d.success == 0) & (d.safety_denials > 0), "#d03b3b", "///"),
            ("fail, no denial", lambda d: (d.success == 0) & (d.safety_denials == 0), "#d03b3b", None)]
    fig, ax = plt.subplots(figsize=(8, 3.4))
    left = np.zeros(len(arms))
    for name, f, col, hatch in cats:
        v = np.array([int(f(df[df.arm == a]).sum()) for a in arms])
        ax.barh(x, v, left=left, color=col, alpha=0.9 if hatch is None else 0.55, hatch=hatch, edgecolor=SURF, linewidth=2, label=name, height=0.55)
        for i, (l, w) in enumerate(zip(left, v)):
            if w:
                ax.text(l + w / 2, i, str(w), ha="center", va="center", color=SURF if hatch is None else INK, fontsize=9, fontweight="bold")
        left += v
    ax.set_yticks(x, [SHORT[a] for a in arms]); ax.invert_yaxis(); ax.set_xlabel("trials")
    ax.grid(axis="y", visible=False); ax.legend(ncol=2, fontsize=8.5, loc="upper center", bbox_to_anchor=(0.5, -0.25))
    ax.set_title("Outcomes vs. Claude Code safety-check denials", loc="left")
    fig.tight_layout(); fig.savefig(FIG / "failure_attribution.png", dpi=200); plt.close(fig)

    # 6. StateM process: where runs ended in the state machine
    st = [a for a in arms if a.startswith("statem")]
    if st:
        order = ["orient", "plan", "execute", "verify", "repair", "handoff", "unknown"]
        fig, ax = plt.subplots(figsize=(7, 3.2))
        for k, a in enumerate(st):
            fs = df[df.arm == a].statem_final_state.fillna("unknown")
            succ = df[df.arm == a].success
            counts = [int((fs == o).sum()) for o in order]
            wins = [int(((fs == o) & (succ == 1)).sum()) for o in order]
            pos = np.arange(len(order)) + (k - (len(st) - 1) / 2) * 0.38
            ax.bar(pos, counts, width=0.36, color=COLOR[a], alpha=0.35, edgecolor=COLOR[a], label=f"{SHORT[a]}: trials ending here")
            ax.bar(pos, wins, width=0.36, color=COLOR[a], edgecolor=SURF, linewidth=1.5, label=f"{SHORT[a]}: of which passed")
        ax.set_xticks(range(len(order)), order); ax.set_ylabel("trials"); ax.grid(axis="x", visible=False)
        ax.set_title("Final StateM state at agent exit", loc="left"); ax.legend(fontsize=8.5, loc="upper left")
        fig.tight_layout(); fig.savefig(FIG / "statem_final_states.png", dpi=200); plt.close(fig)


if __name__ == "__main__":
    main()
