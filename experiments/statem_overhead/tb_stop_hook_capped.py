#!/usr/bin/env python3
"""Capped wrapper around StateM's integrations/hooks/statem_stop_hook.py.

The upstream hook allows the stop whenever Claude Code reports
stop_hook_active=true, which in a single `claude -p` invocation means at most
ONE forced continuation. This wrapper allows up to STATEM_MAX_CONTINUATIONS
(default 5) continuations per state dir, counted in <state_dir>/stop_continuations.

Env: STATEM_STOP_HOOK (path to upstream hook, required), STATEM_STATE_DIR,
STATEM_COMMAND, STATEM_MAX_CONTINUATIONS.
"""
import json
import os
import subprocess
import sys
from pathlib import Path


def main() -> int:
    raw = sys.stdin.read()
    try:
        payload = json.loads(raw) if raw.strip() else {}
    except json.JSONDecodeError:
        payload = {}
    cwd = Path(str(payload.get("cwd") or os.getcwd()))
    state_dir = Path(os.environ.get("STATEM_STATE_DIR", cwd / ".statem"))
    counter = state_dir / "stop_continuations"
    limit = int(os.environ.get("STATEM_MAX_CONTINUATIONS", "5"))
    used = int(counter.read_text().strip() or 0) if counter.exists() else 0
    if used >= limit:
        return 0  # allow stop
    payload["stop_hook_active"] = False  # let the upstream hook decide on state alone
    hook = os.environ["STATEM_STOP_HOOK"]
    done = subprocess.run(
        [sys.executable, hook], input=json.dumps(payload), capture_output=True, text=True, timeout=20
    )
    out = done.stdout.strip()
    if out:
        try:
            if json.loads(out).get("decision") == "block" and state_dir.is_dir():
                counter.write_text(str(used + 1))
        except json.JSONDecodeError:
            return 0
        print(out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
