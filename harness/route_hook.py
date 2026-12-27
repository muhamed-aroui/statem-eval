#!/usr/bin/env python3
"""Claude Code PreToolUse hook used by ALL arms.

Routes every Bash command the agent issues into the task container via
`docker exec`, so the agent operates inside the Terminal-Bench environment
while the Claude Code process itself runs on the host (same split as a
host-side bridge). The only exception is a bare `statem ...` invocation,
which runs on the host where the StateM runtime and its state dir live.

Env: TB_CONTAINER (required), TB_WORKDIR (default /app).
"""
import json
import os
import re
import shlex
import sys

try:
    d = json.load(sys.stdin)
    cmd = d.get("tool_input", {}).get("command", "")
    ctr = os.environ["TB_CONTAINER"]
except Exception as e:  # fail closed: never let an unrouted command reach the host
    print(f"route_hook error: {e!r}", file=sys.stderr)
    sys.exit(2)
wd = os.environ.get("TB_WORKDIR", "/app")


def out(decision, reason=None, new=None):
    h = {"hookEventName": "PreToolUse", "permissionDecision": decision}
    if reason:
        h["permissionDecisionReason"] = reason
    if new is not None:
        h["updatedInput"] = {**d["tool_input"], "command": new}
    print(json.dumps({"hookSpecificOutput": h}))
    sys.exit(0)


s = cmd.strip()
m = re.match(r"^((\S*/)?)statem(\s|$)", s, re.I)
if m:  # bare or absolute-path statem binary (stop-hook messages use the absolute path); "StateM" spelling accepted
    if re.search(r"[;&|`$<>\n]", s):
        out("deny", "Run each `statem` command on its own line with no pipes, chaining, or redirection.")
    # v2 (2026-12-13): StateM exists only in StateM arms. Before v2 the soft-plan arm could reach the host CLI
    # and four soft-plan trials started their own runs (see analysis/deepseek_appendix_findings.md).
    if os.environ.get("TB_STATEM_ENABLED") != "1":
        out("deny", "There is no StateM runtime in this environment; `statem` is not available.")
    try:
        args = shlex.split(s)[1:]
    except ValueError:
        out("deny", "Could not parse the statem command (unbalanced quotes?).")
    value_opts = {"--state-dir", "--run-id", "--agent-id", "--agent-role", "--role"}
    pos, skip = [], False
    for a in args:
        if skip:
            skip = False
        elif a in value_opts:
            skip = True
        elif not a.startswith("-"):
            pos.append(a)
    is_help = "-h" in args or "--help" in args
    # The harness starts the run; an agent-authored spec could carry `command` checks that run on the host.
    if pos[:1] == ["start"] and not is_help:
        out("deny", "The StateM run for this task is already started and managed by the environment; "
                    "`statem start` is disabled. Use `statem cur --run-id trial`.")
    # StateM runs on the controller host. Dynamic checks of type `command`/`llm_review` would execute there,
    # outside the task sandbox, so they are refused (added 2026-12-13 for the paper-appendix runbook;
    # v2 parses options properly so `--help` and `--run-id X file` are no longer misread as the file).
    if pos[:2] == ["dynamic", "write"] and len(pos) >= 3 and not is_help:
        try:
            body = open(os.path.expanduser(pos[2]), encoding="utf-8").read()
        except OSError as e:
            out("deny", f"StateM cannot read {pos[2]!r} on the controller ({e.strerror}). Write the checks file "
                        "inside the shared project directory and pass its absolute path.")
        if re.search(r"(type\"?\s*[:=]\s*[\"']?)(command|llm_review)\b", body):
            out("deny", "Dynamic checks of type `command` or `llm_review` are disabled in this environment "
                        "(StateM runs outside the task sandbox). Use `predicate`, `checklist` or `manual` checks; "
                        "predicate paths must be inside the shared project directory.")
    norm = s[:m.end(1)] + "statem" + s[m.end(1) + len("statem"):]
    out("allow", None, norm if norm != s else None)
if re.search(r"(^|[\s;&|(])statem(\s|$)", s, re.I):
    out("deny", "`statem` must be run as a standalone command, not combined with other commands.")
out("allow", None, f"docker exec -i -w {shlex.quote(wd)} {shlex.quote(ctr)} bash -lc {shlex.quote(cmd)}")
