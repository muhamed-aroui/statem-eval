"""Measure StateM CLI wall-time overhead with time.perf_counter."""
import json, os, shutil, statistics, subprocess, sys, tempfile, time
from pathlib import Path

STATEM = shutil.which("statem") or sys.exit("statem not on PATH")
HERE = Path(__file__).resolve().parent
SPEC = HERE / "bench.yaml"
N = int(os.environ.get("N", "30"))

def run(args, check_codes=(0,)):
    t0 = time.perf_counter()
    p = subprocess.run([STATEM, *args], capture_output=True, text=True, stdin=subprocess.DEVNULL)
    dt = (time.perf_counter() - t0) * 1000
    if p.returncode not in check_codes:
        raise SystemExit(f"{args} -> {p.returncode}: {p.stdout}{p.stderr}")
    return dt

def summary(name, xs):
    return {"op": name, "n": len(xs), "mean_ms": round(statistics.mean(xs), 1),
            "median_ms": round(statistics.median(xs), 1), "min_ms": round(min(xs), 1),
            "max_ms": round(max(xs), 1), "stdev_ms": round(statistics.stdev(xs), 1)}

def main():
    state = Path(tempfile.mkdtemp(prefix="statem-bench-"))
    sd = ["--state-dir", str(state)]
    res = {k: [] for k in ["python_startup_baseline", "start", "cur", "next",
                           "goto_checklist(--yes)", "goto_command(true)", "history_tail10"]}
    # warmup
    run(["start", str(SPEC), "--run-id", "warm", *sd])
    for i in range(N):
        t0 = time.perf_counter(); subprocess.run([sys.executable, "-c", "pass"]); res["python_startup_baseline"].append((time.perf_counter()-t0)*1000)
        rid = f"r{i}"
        res["start"].append(run(["start", str(SPEC), "--run-id", rid, *sd]))
        res["cur"].append(run(["cur", "--run-id", rid, *sd]))
        res["next"].append(run(["next", "--run-id", rid, *sd]))
        res["goto_checklist(--yes)"].append(run(["goto", "b", "--yes", "--run-id", rid, *sd]))
        res["goto_command(true)"].append(run(["goto", "a", "--run-id", rid, *sd]))
        res["history_tail10"].append(run(["history", "--tail", "10", "--run-id", rid, *sd]))
    rows = [summary(k, v) for k, v in res.items()]
    print(json.dumps({"python": sys.version.split()[0], "platform": sys.platform, "N": N, "results": rows}, indent=2))
    shutil.rmtree(state)

if __name__ == "__main__":
    main()
