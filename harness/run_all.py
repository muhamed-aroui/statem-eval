#!/usr/bin/env python3
"""Schedule all (task, arm, seed) trials from configs/experiment.json.

Order is a fixed random permutation (seed 20261211) so that arms are interleaved
in time; this spreads API-latency / rate-limit drift evenly over arms.
Already-completed trials (result.json present) are skipped -> resumable.
"""
import argparse
import itertools
import json
import random
import sys
import threading
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from run_trial import CFG, ROOT, run_trial  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("--arms", nargs="*", default=CFG["arms"])
ap.add_argument("--tasks", nargs="*", default=CFG["tasks"])
ap.add_argument("--seeds", nargs="*", type=int, default=CFG["seeds"])
ap.add_argument("--parallel", type=int, default=CFG["parallel_trials"])
ap.add_argument("--out", default=str(ROOT / "results" / "raw"))
ap.add_argument("--provider", default="anthropic")
ap.add_argument("--model", default=CFG["model"])
ap.add_argument("--profile", default="generic")
ap.add_argument("--budget-usd", type=float, default=None,
                help="stop scheduling new trials once summed per-trial cost reaches this")
a = ap.parse_args()
spent = 0.0
budget_hit = False

jobs = list(itertools.product(a.tasks, a.arms, a.seeds))
random.Random(20261211).shuffle(jobs)
print(f"{len(jobs)} trials, parallel={a.parallel}, provider={a.provider}, model={a.model}, profile={a.profile}, budget={a.budget_usd}", flush=True)
lock = threading.Lock()


def guarded(t, arm, s):
    """Skips (does not run) a trial if the budget was reached; skipped trials are reported, never hidden."""
    global spent, budget_hit
    with lock:
        if budget_hit:
            return None
    r = run_trial(t, arm, s, Path(a.out), a.model, a.provider, a.profile)
    with lock:
        spent += r.get("cost_usd_api_equiv") or 0.0
        if a.budget_usd is not None and spent >= a.budget_usd:
            budget_hit = True
    return r


with ThreadPoolExecutor(a.parallel) as ex:
    futs = {ex.submit(guarded, t, arm, s): (t, arm, s) for t, arm, s in jobs}
    for f in as_completed(futs):
        t, arm, s = futs[f]
        try:
            r = f.result()
            if r is None:
                print(f"[SKIPPED-BUDGET] {t} {arm} s{s}", flush=True); continue
            print(f"[done] {t:26s} {arm:13s} s{s} reward={r['reward']} wall={r['agent_wall_sec']}s "
                  f"turns={r['num_turns']} cost=${r['cost_usd_api_equiv']} timeout={r['agent_timed_out']} "
                  f"models={r.get('models_seen')} spent=${spent:.3f}", flush=True)
        except Exception as e:  # keep going; failures are visible in the log
            print(f"[ERROR] {t} {arm} s{s}: {e!r}", flush=True)
