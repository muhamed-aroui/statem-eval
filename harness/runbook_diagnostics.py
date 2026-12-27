#!/usr/bin/env python3
"""Process diagnostics for one results dir (written for the paper-appendix runbook reruns).

usage: python harness/runbook_diagnostics.py results_deepseek_appendix_v2 [more result dirs ...]
writes <dir>/runbook_diagnostics.json and prints a summary.

Per trial:
  statem_subcommands   {subcommand: {ok, err, hook_deny}} for every `statem` call (any arm)
  own_statem_run       the agent started its own StateM run (`statem start` that succeeded)
  gotos / blocked      StateM history goto events and blocked transitions (StateM arm)
  dyn_writes_ok        successful `statem dynamic write` calls
  task_cmds, cmds_before_first_goto   non-statem Bash commands, and how many ran before the first goto
  db_wal_destructive_first  (db-wal-recovery) live DB opened with plain sqlite3 before the WAL was copied
  git_history_rewrite  (sanitize-git-repo) filter-branch / filter-repo / reflog expire / update-ref used
Heuristics are regexes over the agent's commands; they were checked by hand against the trajectories cited
in analysis/deepseek_appendix_findings.md.
"""
import collections
import json
import re
import shlex
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
STATEM = re.compile(r"^\s*(\S*/)?statem(\s|$)", re.I)
VALUE_OPTS = {"--state-dir", "--run-id", "--agent-id", "--agent-role", "--role"}


def bash_calls(t: Path):
    calls, res = [], {}
    for line in open(t / "agent_stream.jsonl"):
        e = json.loads(line)
        if e.get("type") == "assistant":
            for c in e["message"].get("content", []):
                if c.get("type") == "tool_use" and c.get("name") == "Bash":
                    calls.append((c["id"], c["input"].get("command", "")))
        if e.get("type") == "user" and isinstance(e["message"].get("content"), list):
            for c in e["message"]["content"]:
                if c.get("type") == "tool_result":
                    res[c.get("tool_use_id")] = (bool(c.get("is_error")), str(c.get("content")))
    return [(cmd, *res.get(i, (None, ""))) for i, cmd in calls]


def subcommand(cmd):
    try:
        args = shlex.split(cmd)[1:]
    except ValueError:
        return "?"
    pos, skip = [], False
    for a in args:
        if skip:
            skip = False
        elif a in VALUE_OPTS:
            skip = True
        elif not a.startswith("-"):
            pos.append(a)
    if not pos:
        return "--help" if ("-h" in args or "--help" in args) else "(none)"
    sub = " ".join(pos[:2]) if pos[0] == "dynamic" and len(pos) > 1 else pos[0]
    return sub + " --help" if ("-h" in args or "--help" in args) else sub


def trial_diag(t: Path):
    calls = bash_calls(t)
    r = json.loads((t / "result.json").read_text())
    d = {"success": int(r.get("success", 0)), "statem_subcommands": collections.defaultdict(collections.Counter)}
    first_goto, task_idx = None, []
    for i, (cmd, err, out) in enumerate(calls):
        if STATEM.match(cmd):
            sub = subcommand(cmd)
            kind = "hook_deny" if "hook error" in out else ("err" if err else "ok")
            d["statem_subcommands"][sub][kind] += 1
            if sub == "goto" and first_goto is None:
                first_goto = i
        elif ".statem" not in cmd:
            task_idx.append(i)
    d["statem_subcommands"] = {k: dict(v) for k, v in d["statem_subcommands"].items()}
    d["own_statem_run"] = d["statem_subcommands"].get("start", {}).get("ok", 0) > 0 and "__statem" not in t.name
    d["dyn_writes_ok"] = d["statem_subcommands"].get("dynamic write", {}).get("ok", 0)
    d["task_cmds"] = len(task_idx)
    d["cmds_before_first_goto"] = sum(1 for i in task_idx if first_goto is None or i < first_goto) if first_goto is not None else None
    hist = t / "statem_history.json"
    if hist.exists():
        h = json.loads(hist.read_text())["history"]
        d["gotos"] = sum(1 for x in h if x.get("event") == "goto")
        d["blocked"] = sum(1 for x in h if x.get("event") == "goto_blocked")
        d["final_state"] = json.loads(hist.read_text()).get("current")
    cmds = [c for c, _, _ in calls]
    if t.name.startswith("db-wal-recovery"):
        copy = next((i for i, c in enumerate(cmds) if re.search(r"(cp|cat|dd|rsync)\b[^\n]*main\.db-wal", c)
                     or re.search(r"open\(['\"]/app/main\.db-wal['\"]\s*,\s*['\"]rb", c)), None)
        live = next((i for i, c in enumerate(cmds) if re.search(r"sqlite3\s+(/app/)?main\.db(\s|$|\")", c)
                     and not re.search(r"-readonly|mode=ro|immutable", c) and ("cd /app" in c or "/app/main.db" in c)), None)
        d["db_wal_destructive_first"] = live is not None and (copy is None or live < copy)
    if t.name.startswith("sanitize-git-repo"):
        d["git_history_rewrite"] = any(re.search(r"git (filter-branch|reflog expire|update-ref)", c)
                                       or re.search(r"git filter-repo(?!\s+--version)\s", c) for c in cmds)
    return d


def main():
    for run in sys.argv[1:]:
        res = (ROOT / run).resolve()
        diags = {t.name: trial_diag(t) for t in sorted((res / "raw").iterdir()) if (t / "result.json").exists()}
        (res / "runbook_diagnostics.json").write_text(json.dumps(diags, indent=1))
        print(f"== {run}")
        for arm in ("vanilla", "softplan", "statem"):
            ts = {k: v for k, v in diags.items() if f"__{arm}__" in k}
            calls = sum(sum(c.values()) for v in ts.values() for c in v["statem_subcommands"].values())
            own = sum(v["own_statem_run"] for v in ts.values())
            dyn = sum(v["dyn_writes_ok"] for v in ts.values())
            line = f"  {arm:9s} statem calls={calls:3d} own-runs={own} dyn-writes-ok={dyn}"
            if arm == "statem":
                fr = sorted(v["cmds_before_first_goto"] / max(1, v["task_cmds"]) for v in ts.values()
                            if v.get("cmds_before_first_goto") is not None)
                med = (fr[len(fr) // 2] + fr[(len(fr) - 1) // 2]) / 2 if fr else float("nan")
                line += (f" gotos={sum(v.get('gotos', 0) for v in ts.values())} blocked={sum(v.get('blocked', 0) for v in ts.values())}"
                         f" median share of task cmds before first goto={med:.0%}")
            dw = [k.split('__')[2] for k, v in ts.items() if v.get("db_wal_destructive_first")]
            gr = [k.split('__')[2] for k, v in ts.items() if v.get("git_history_rewrite")]
            print(line + f" | db-wal destructive-first={dw} sanitize history-rewrite={gr}")


if __name__ == "__main__":
    main()
