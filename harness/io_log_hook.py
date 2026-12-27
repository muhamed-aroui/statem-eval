#!/usr/bin/env python3
"""Passive StateM logging hooks (enabled with TB_DETAILED_LOG=1). They never change what the agent sees.

stop <real_hook.py>  Runs the real Stop hook with the same stdin and passes its stdout/stderr/exit code through
                     unchanged; records input, output and duration. This also records *allowed* stops.
pre                  PreToolUse, prints nothing. Before `statem goto handoff` it records which clause of the
                     verify->handoff gate would fail (StateM's own record only has the exit code).
Both append to $TB_IO_LOG (JSONL). Logging errors are swallowed so they cannot affect the trial.
"""
import datetime
import json
import os
import re
import subprocess
import sys
import time


def log(rec):
    try:
        rec = {"ts": datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="milliseconds"), **rec}
        with open(os.environ["TB_IO_LOG"], "a") as f:
            f.write(json.dumps(rec) + "\n")
    except Exception:
        pass


def stop(real):
    raw, t = sys.stdin.read(), time.time()
    p = subprocess.run([sys.executable, real], input=raw, capture_output=True, text=True)
    sys.stdout.write(p.stdout); sys.stderr.write(p.stderr); sys.stdout.flush()
    try:
        inp = json.loads(raw)
    except ValueError:
        inp = {"raw": raw}
    blocked = '"decision": "block"' in p.stdout
    log({"kind": "stop_hook", "decision": "block" if blocked else "allow", "input": inp, "stdout": p.stdout,
         "stderr": p.stderr, "exit_code": p.returncode, "ms": round((time.time() - t) * 1000)})
    sys.exit(p.returncode)


GATE = {
    "verification.md exists and is not empty": "test -s /tmp/statem/verification.md",
    "requirements.md exists and is not empty": "test -s /tmp/statem/requirements.md",
    "verification.md has a '=> PASS' line": "grep -q '=> PASS' /tmp/statem/verification.md",
    "verification.md has no '=> FAIL' line": "! grep -q '=> FAIL' /tmp/statem/verification.md",
}


def pre():
    try:
        d = json.load(sys.stdin)
        cmd = d["tool_input"]["command"].strip()
        if re.match(r"^(\S*/)?statem\s+goto\b.*\bhandoff\b", cmd) and "\n" not in cmd:
            script = "; ".join(f"if {c} 2>/dev/null; then echo 1; else echo 0; fi" for c in GATE.values())
            r = subprocess.run(["docker", "exec", os.environ["TB_CONTAINER"], "bash", "-c", script],
                               capture_output=True, text=True, timeout=8)
            log({"kind": "gate_probe", "tool_use_id": d.get("tool_use_id"), "command": cmd,
                 "clauses": dict(zip(GATE, [x == "1" for x in r.stdout.split()]))})
    except Exception as e:
        log({"kind": "probe_error", "error": repr(e)})
    sys.exit(0)


if __name__ == "__main__":
    stop(sys.argv[2]) if sys.argv[1] == "stop" else pre()
