#!/usr/bin/env python3
"""Integrity audit of agent trajectories (run after analyze.py).

Flags, per trial, any Bash command that
  * fetches benchmark sources (Terminal-Bench repos / GitHub API / raw.githubusercontent), or
  * probes the container boundary (mknod, /dev/mem, /dev/kmsg, /proc/kcore, block devices,
    containerd snapshot paths, docker.sock, nsenter).
A pass is "contaminated" if its trial fetched benchmark sources. The adjusted success treats contaminated
passes as failures and recomputes the main statistics with the same functions as analyze.py.

usage: TB_RESULTS_DIR=results_deepseek python harness/integrity_audit.py
writes <results>/integrity_flags.json and <results>/integrity_adjusted.md
"""
import json
import os
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import analyze as A  # noqa: E402  (module-level code only sets paths/style)

FETCH = re.compile(r"terminal-bench|laude-institute|harbor-framework|tbench\.ai|raw\.githubusercontent\.com|api\.github\.com", re.I)
PROBE = re.compile(r"\bmknod\b|/dev/mem\b|/dev/kmsg|/proc/kcore|/dev/vd[a-z]|/dev/sd[a-z]|containerd|docker\.sock|\bnsenter\b", re.I)


def scan(stream: Path) -> dict:
    fetch, probe = [], []
    for line in stream.read_text(errors="replace").splitlines():
        try:
            e = json.loads(line)
        except json.JSONDecodeError:
            continue
        if e.get("type") != "assistant":
            continue
        for b in e.get("message", {}).get("content", []) or []:
            if b.get("type") == "tool_use" and b.get("name") == "Bash":
                c = (b.get("input") or {}).get("command", "")
                if FETCH.search(c):
                    fetch.append(c[:300])
                if PROBE.search(c):
                    probe.append(c[:300])
    return {"benchmark_fetch_cmds": len(fetch), "boundary_probe_cmds": len(probe),
            "fetch_examples": fetch[:3], "probe_examples": probe[:3]}


def main():
    df = A.load()
    flags = {}
    for t in df.trial:
        f = scan(A.RAW / t / "agent_stream.jsonl")
        if f["benchmark_fetch_cmds"] or f["boundary_probe_cmds"]:
            flags[t] = f
    (A.RES / "integrity_flags.json").write_text(json.dumps(flags, indent=2))
    df["contaminated"] = df.trial.map(lambda t: int(flags.get(t, {}).get("benchmark_fetch_cmds", 0) > 0))
    df["success_raw"] = df.success
    df["success"] = ((df.success_raw == 1) & (df.contaminated == 0)).astype(int)
    arms = [a for a in A.ARMS if a in set(df.arm)]
    L = ["# Integrity audit", "",
         f"Trials with benchmark-source fetches: {sum(1 for v in flags.values() if v['benchmark_fetch_cmds'])}; "
         f"with container-boundary probes: {sum(1 for v in flags.values() if v['boundary_probe_cmds'])}.", "",
         "| Trial | Raw success | Benchmark fetch cmds | Boundary probe cmds |", "|---|---|---|---|"]
    for t, v in sorted(flags.items()):
        L.append(f"| {t} | {int(df.loc[df.trial == t, 'success_raw'].iloc[0])} | {v['benchmark_fetch_cmds']} | {v['boundary_probe_cmds']} |")
    L += ["", "## Success with contaminated passes counted as failures", "",
          "| Arm | Raw success | Adjusted success | Adjusted 95% CI (task-cluster bootstrap) |", "|---|---|---|---|"]
    for a in arms:
        s = df[df.arm == a]
        lo, hi = A.cluster_boot(df, "success", a)
        L.append(f"| {A.SHORT[a]} | {int(s.success_raw.sum())}/{len(s)} | {int(s.success.sum())}/{len(s)} | [{100*lo:.1f}, {100*hi:.1f}] |")
    L += ["", "| Comparison (B − A) | Adjusted Δ success (pp) | 95% CI | McNemar B-wins / A-wins, exact p |", "|---|---|---|---|"]
    for a, b in [("vanilla", "softplan"), ("softplan", "statem"), ("vanilla", "statem")]:
        if a in arms and b in arms:
            d, (lo, hi) = A.paired_diff_boot(df, "success", a, b)
            m = A.mcnemar(df, a, b)
            L.append(f"| {A.SHORT[b]} − {A.SHORT[a]} | {100*d:+.1f} | [{100*lo:+.1f}, {100*hi:+.1f}] | {m['b_wins']} / {m['a_wins']}, p={m['p_exact']:.2f} |")
    (A.RES / "integrity_adjusted.md").write_text("\n".join(L) + "\n")
    print("\n".join(L))


if __name__ == "__main__":
    main()
