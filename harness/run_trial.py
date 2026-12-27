#!/usr/bin/env python3
"""Run one Terminal-Bench 2.1 trial: (task, arm, seed) -> results/raw/<trial>/result.json

Protocol (mirrors Harbor's semantics, without Harbor):
  1. Start a fresh container from the natively built task image (tbeval/<task>).
  2. Run headless Claude Code on the host. A PreToolUse hook routes every Bash
     command into the container (harness/route_hook.py). Tools = Bash only.
     User settings, plugins, MCP servers and auto-memory are excluded.
  3. Agent wall-clock limit = task agent timeout (900 s).
  4. Upload tests/ to /tests only AFTER the agent finishes, clear stale rewards,
     run `bash /tests/test.sh` from the image WORKDIR, read /logs/verifier/reward.txt.
  5. Remove the container.

Arms:
  vanilla  : task instruction + common environment note.
  softplan : + the same phases/checklists as the StateM runbook, as plain text
             (no runtime, no gates, no stop hook) -> controls for "more instructions".
  statem   : + StateM runtime (runbook started before the agent), CLI usage
             instructions, and the authors' Claude Code Stop hook (till-finish mode).
  statem_nohook : statem without the Stop hook (ablation; optional).

`seed` is a repetition index: Claude Code exposes no sampling seed, so trials
are independent stochastic draws. Trial order is randomised by the scheduler.
"""
from __future__ import annotations

import argparse
import re
import json
import os
import shlex
import signal
import subprocess
import sys
import threading
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CFG = json.loads((ROOT / "configs" / "experiment.json").read_text())
TASKS_DIR = ROOT / "data" / "terminal-bench-2-1" / "tasks"
VENV_BIN = Path(os.environ.get("STATEM_VENV_BIN", ROOT.parent / ".venv" / "bin"))
DETAILED_LOG = os.environ.get("TB_DETAILED_LOG") == "1"   # passive logging only, see harness/io_log_hook.py
IO_LOG_HOOK = ROOT / "harness" / "io_log_hook.py"
STOP_HOOK = ROOT / "third_party" / "statem" / "integrations" / "hooks" / "statem_stop_hook.py"
ARMS_DIR = ROOT / "configs" / "arms"
PROVIDERS = json.loads((ROOT / "configs" / "providers.json").read_text())


def provider_env(provider: str) -> dict:
    """Extra env for the agent process. Secrets are read from a file outside research/ and never logged."""
    if provider == "anthropic":
        return {}
    p = PROVIDERS[provider]
    kv = dict(l.split("=", 1) for l in Path(p["key_file"]).expanduser().read_text().split() if "=" in l)
    m = p["model"]
    return {"ANTHROPIC_BASE_URL": p["base_url"], "ANTHROPIC_AUTH_TOKEN": kv[p["key_var"]].strip(),
            "ANTHROPIC_MODEL": m, "ANTHROPIC_SMALL_FAST_MODEL": m, "ANTHROPIC_DEFAULT_HAIKU_MODEL": m,
            "ANTHROPIC_DEFAULT_SONNET_MODEL": m, "ANTHROPIC_DEFAULT_OPUS_MODEL": m, "CLAUDE_CODE_SUBAGENT_MODEL": m,
            "CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC": "1"}


def provider_cost(provider: str, usage: dict) -> float | None:
    if provider == "anthropic":
        return None
    pr = PROVIDERS[provider]["price_usd_per_mtok_peak"]
    return round(((usage.get("input_tokens") or 0) * pr["input_cache_miss"]
                  + (usage.get("cache_read_input_tokens") or 0) * pr["input_cache_hit"]
                  + (usage.get("cache_creation_input_tokens") or 0) * pr["input_cache_miss"]
                  + (usage.get("output_tokens") or 0) * pr["output"]) / 1e6, 6)


def sh(cmd, check=True, timeout=None, **kw):
    return subprocess.run(cmd, shell=isinstance(cmd, str), check=check, timeout=timeout,
                          capture_output=True, text=True, **kw)


def image_workdir(image: str) -> str:
    wd = sh(["docker", "inspect", "-f", "{{.Config.WorkingDir}}", image]).stdout.strip()
    return wd or "/app"


class MemSampler(threading.Thread):
    """Samples container memory every 5 s; records peak MiB."""

    def __init__(self, ctr):
        super().__init__(daemon=True)
        self.ctr, self.peak, self.stop = ctr, 0.0, threading.Event()

    def run(self):
        units = {"B": 1 / 2**20, "KiB": 1 / 1024, "MiB": 1, "GiB": 1024}
        while not self.stop.wait(5):
            try:
                r = sh(["docker", "stats", "--no-stream", "--format", "{{.MemUsage}}", self.ctr], check=False, timeout=20)
                used = r.stdout.split("/")[0].strip()
                for u, f in sorted(units.items(), key=lambda x: -len(x[0])):
                    if used.endswith(u):
                        self.peak = max(self.peak, float(used[: -len(u)]) * f)
                        break
            except Exception:
                pass


# Runbook profiles. "generic" = our Terminal-Bench runbook (Haiku pilot + first DeepSeek run).
# "paper_appendix" = the paper's Appendix A coding-agent runbook, used VERBATIM. Its plan gate is a host-side
# predicate on `../progress.md` (relative to the runbook), so for softplan/statem arms a per-trial project
# directory is bind-mounted into the container at the SAME absolute path, with the runbook in a read-only
# `.statem/` subdirectory: `../progress.md` then resolves to <project>/progress.md on both sides.
PROFILES = {
    "generic": {"runbook": "runbook_tb_generic.yaml", "softplan": "softplan.md", "shared_project": False},
    "paper_appendix": {"runbook": "runbook_coding_agent_loop.yaml", "softplan": "softplan_paper_appendix.md",
                       "shared_project": True},
}


def build_prompt(arm: str, instruction: str, workdir: str, profile: str = "generic", project: Path | None = None) -> str:
    P = PROFILES[profile]
    common = (ARMS_DIR / "common_env_note.md").read_text().replace("{WORKDIR}", workdir)
    parts = [instruction.strip(), "", common.strip()]
    if P["shared_project"] and arm != "vanilla":
        parts += ["", (ARMS_DIR / "project_note.md").read_text().replace("{PROJECT}", str(project)).strip()]
    if arm == "softplan":
        parts += ["", (ARMS_DIR / P["softplan"]).read_text().strip()]
    elif arm in ("statem", "statem_nohook"):
        parts += ["", (ARMS_DIR / "statem.md").read_text().strip()]
    return "\n".join(parts) + "\n"


def write_settings(ws: Path, arm: str):
    hooks = {"PreToolUse": [{"matcher": "Bash", "hooks": [
        {"type": "command", "command": f"{shlex.quote(str(VENV_BIN / 'python'))} {shlex.quote(str(ROOT / 'harness' / 'route_hook.py'))}", "timeout": 15}]}]}
    if arm == "statem":
        hooks["Stop"] = [{"hooks": [{"type": "command",
                                     "command": f"{shlex.quote(str(VENV_BIN / 'python'))} {shlex.quote(str(STOP_HOOK))}",
                                     "timeout": 15}]}]
    if DETAILED_LOG and arm.startswith("statem"):
        py, lg = shlex.quote(str(VENV_BIN / "python")), shlex.quote(str(IO_LOG_HOOK))
        hooks["PreToolUse"][0]["hooks"].append({"type": "command", "command": f"{py} {lg} pre", "timeout": 15})
        if "Stop" in hooks:
            hooks["Stop"][0]["hooks"][0]["command"] = f"{py} {lg} stop {shlex.quote(str(STOP_HOOK))}"
    (ws / ".claude").mkdir(parents=True, exist_ok=True)
    (ws / ".claude" / "settings.json").write_text(json.dumps({"autoMemoryEnabled": False, "hooks": hooks}, indent=2))


def parse_stream(path: Path) -> dict:
    """Extract tool-use statistics and the final result record from stream-json."""
    stats = {"bash_calls": 0, "statem_calls": 0, "statem_goto_calls": 0, "stop_hook_continuations": 0,
             "assistant_messages": 0, "background_tasks": 0, "result": None, "results": [], "models_seen": set()}
    if not path.exists():
        return stats
    for line in path.read_text(errors="replace").splitlines():
        try:
            ev = json.loads(line)
        except json.JSONDecodeError:
            continue
        t = ev.get("type")
        if t == "assistant":
            stats["assistant_messages"] += 1
            if ev.get("message", {}).get("model"):
                stats["models_seen"].add(ev["message"]["model"])
            for blk in ev.get("message", {}).get("content", []) or []:
                if blk.get("type") == "tool_use" and blk.get("name") == "Bash":
                    stats["bash_calls"] += 1
                    c = (blk.get("input") or {}).get("command", "").strip()
                    if re.match(r"^(\S*/)?statem(\s|$)", c, re.I):
                        stats["statem_calls"] += 1
                        if c.split()[1:2] == ["goto"]:
                            stats["statem_goto_calls"] += 1
        elif t == "user":
            # Stop-hook continuations are injected as user-visible text containing the hook reason.
            content = ev.get("message", {}).get("content")
            text = content if isinstance(content, str) else json.dumps(content)
            if "Stop hook" in text or "stop hook" in text:
                stats["stop_hook_continuations"] += 1
        elif t == "system" and ev.get("subtype") == "task_started":
            stats["background_tasks"] += 1
        elif t == "result":
            stats["results"].append(ev)
    if stats["results"]:
        # A session can emit several `result` events when Claude Code background tasks keep it
        # alive. total_cost_usd is cumulative; num_turns, usage and duration_ms are per segment.
        rs = stats["results"]
        agg = dict(rs[-1])
        agg["num_turns"] = sum(r.get("num_turns") or 0 for r in rs)
        agg["agent_active_ms"] = sum(r.get("duration_ms") or 0 for r in rs)
        agg["usage"] = {k: sum((r.get("usage") or {}).get(k) or 0 for r in rs)
                        for k in ("input_tokens", "output_tokens", "cache_read_input_tokens", "cache_creation_input_tokens")}
        agg["permission_denials"] = [d for r in rs for d in (r.get("permission_denials") or [])]
        agg["result_events"] = len(rs)
        stats["result"] = agg
    stats.pop("results")
    return stats


def run_trial(task: str, arm: str, seed: int, out_root: Path, model: str, provider: str = "anthropic",
              profile: str = "generic") -> dict:
    trial = f"{task}__{arm}__s{seed}"
    out_root = Path(out_root).resolve()
    tdir = out_root / trial
    if (tdir / "result.json").exists():
        return json.loads((tdir / "result.json").read_text())
    tdir.mkdir(parents=True, exist_ok=True)
    ws = tdir / "workspace"          # agent cwd on host; contains NO task files/tests/solution
    ws.mkdir(exist_ok=True)
    tdir_task = TASKS_DIR / task
    image = f"tbeval/{task}:latest"
    ctr = f"tbeval-{task}-{arm}-s{seed}"[:60]
    workdir = image_workdir(image)
    instruction = (tdir_task / "instruction.md").read_text()
    P = PROFILES[profile]
    shared = P["shared_project"] and arm != "vanilla"
    project = tdir / "project"
    mounts = []
    if shared:
        (project / ".statem").mkdir(parents=True, exist_ok=True)
        mounts = ["-v", f"{project}:{project}", "-v", f"{project / '.statem'}:{project / '.statem'}:ro"]
    prompt = build_prompt(arm, instruction, workdir, profile, project if shared else None)
    (tdir / "prompt.md").write_text(prompt)
    write_settings(ws, arm)

    sh(["docker", "rm", "-f", ctr], check=False)
    sh(["docker", "run", "-d", "--name", ctr, "--memory", CFG["container_memory"], "--cpus", str(CFG["container_cpus"]),
        "--init", *mounts, image, "sleep", "infinity"])

    env = {**os.environ, "TB_CONTAINER": ctr, "TB_WORKDIR": workdir, "DISABLE_AUTOUPDATER": "1",
           "PATH": f"{VENV_BIN}:{os.environ['PATH']}",
           # route_hook v2: StateM CLI reachable only in StateM arms (no effect on the generic profile, whose
           # soft-plan text never mentions StateM; earlier runs never invoked it outside the StateM arm).
           "TB_STATEM_ENABLED": "1" if arm.startswith("statem") else "0"}
    env["TB_IO_LOG"] = str(tdir / "io_log.jsonl")
    env.pop("CLAUDECODE", None)  # allow nested headless Claude Code
    if provider != "anthropic":
        env.pop("ANTHROPIC_API_KEY", None)
        env.update(provider_env(provider))
    statem_dir = tdir / "statem_state"
    if arm.startswith("statem"):
        runbook = (project / ".statem" / "runbook.yaml") if shared else (ws / "runbook.yaml")
        runbook.write_text((ROOT / "configs" / P["runbook"]).read_text())
        env["STATEM_STATE_DIR"] = str(statem_dir)
        env["STATEM_COMMAND"] = str(VENV_BIN / "statem")
        r = sh([str(VENV_BIN / "statem"), "start", str(runbook), "--run-id", "trial", "--strict"], env=env, cwd=ws, check=False)
        (tdir / "statem_start.log").write_text(r.stdout + r.stderr)
        if r.returncode != 0:
            sh(["docker", "rm", "-f", ctr], check=False)
            raise RuntimeError(f"statem start failed for {trial}: {r.stdout}{r.stderr}")

    cmd = ["claude", "-p", prompt, "--model", model,
           "--setting-sources", "project", "--strict-mcp-config", "--mcp-config", '{"mcpServers":{}}',
           "--tools", "Bash", "--permission-mode", "dontAsk",
           "--output-format", "stream-json", "--verbose", "--no-session-persistence"]
    if DETAILED_LOG:
        cmd.append("--include-partial-messages")  # adds per-request final output_tokens to the stream
    agent_timeout = float(CFG["agent_timeout_sec"])
    sampler = MemSampler(ctr); sampler.start()
    t0 = time.time(); timed_out = False
    with open(tdir / "agent_stream.jsonl", "w") as fo, open(tdir / "agent_stderr.log", "w") as fe:
        p = subprocess.Popen(cmd, cwd=ws, env=env, stdout=fo, stderr=fe, stdin=subprocess.DEVNULL, start_new_session=True)
        try:
            p.wait(timeout=agent_timeout)
        except subprocess.TimeoutExpired:
            timed_out = True
            os.killpg(p.pid, signal.SIGTERM)
            try:
                p.wait(timeout=20)
            except subprocess.TimeoutExpired:
                os.killpg(p.pid, signal.SIGKILL); p.wait()
    agent_sec = time.time() - t0
    sampler.stop.set()

    # statem final state (before verification)
    statem_final = None
    if arm.startswith("statem"):
        r = sh([str(VENV_BIN / "statem"), "cur", "--run-id", "trial", "--json"], env=env, cwd=ws, check=False)
        try:
            statem_final = json.loads(r.stdout).get("current")
        except Exception:
            statem_final = None
        h = sh([str(VENV_BIN / "statem"), "history", "--run-id", "trial", "--json"], env=env, cwd=ws, check=False)
        (tdir / "statem_history.json").write_text(h.stdout or h.stderr)

    if DETAILED_LOG and arm.startswith("statem"):  # keep the agent's requirements/plan/verification notes
        sh(["docker", "cp", f"{ctr}:/tmp/statem", str(tdir / "agent_notes")], check=False)

    # Verification: tests uploaded only now.
    t1 = time.time()
    sh(["docker", "exec", ctr, "bash", "-c", "mkdir -p /logs/verifier && rm -f /logs/verifier/reward.txt /logs/verifier/reward.json && rm -rf /tests"], check=False)
    sh(["docker", "cp", str(tdir_task / "tests"), f"{ctr}:/tests"])
    try:
        v = sh(["docker", "exec", "-w", workdir, ctr, "bash", "/tests/test.sh"], check=False, timeout=float(CFG["verifier_timeout_sec"]))
        vlog = v.stdout + "\n--- stderr ---\n" + v.stderr
    except subprocess.TimeoutExpired as e:
        vlog = f"VERIFIER TIMEOUT\n{e.stdout or ''}"
    verify_sec = time.time() - t1
    (tdir / "verifier.log").write_text(vlog)
    rr = sh(["docker", "exec", ctr, "cat", "/logs/verifier/reward.txt"], check=False)
    try:
        reward = float(rr.stdout.strip())
        verifier_error = None
    except ValueError:
        reward, verifier_error = 0.0, "missing reward.txt"
    ctrf = sh(["docker", "exec", ctr, "cat", "/logs/verifier/ctrf.json"], check=False).stdout
    tests_passed = tests_total = None
    try:
        summ = json.loads(ctrf)["results"]["summary"]
        tests_passed, tests_total = summ.get("passed"), summ.get("tests")
        (tdir / "ctrf.json").write_text(ctrf)
    except Exception:
        pass
    sh(["docker", "rm", "-f", ctr], check=False)

    st = parse_stream(tdir / "agent_stream.jsonl")
    res = st.pop("result") or {}
    usage = res.get("usage") or {}
    out = {
        "trial": trial, "task": task, "arm": arm, "seed": seed, "model": model, "provider": provider,
        "profile": profile, "runbook": P["runbook"] if arm.startswith("statem") else (P["softplan"] if arm == "softplan" else None),
        "models_seen": sorted(st.pop("models_seen")),
        "reward": reward, "success": int(reward >= 1.0), "tests_passed": tests_passed, "tests_total": tests_total,
        "verifier_error": verifier_error, "agent_timed_out": timed_out,
        "agent_wall_sec": round(agent_sec, 1), "verify_wall_sec": round(verify_sec, 1),
        "agent_exit_subtype": res.get("subtype"), "agent_is_error": res.get("is_error"),
        "num_turns": res.get("num_turns"), "agent_active_sec": round((res.get("agent_active_ms") or 0) / 1000, 1),
        "result_events": res.get("result_events"), "permission_denials": len(res.get("permission_denials") or []),
        "cost_usd_api_equiv": res.get("total_cost_usd") if provider == "anthropic" else provider_cost(provider, usage),
        "cost_usd_claude_code_reported": res.get("total_cost_usd"),
        "input_tokens": usage.get("input_tokens"), "output_tokens": usage.get("output_tokens"),
        "cache_read_tokens": usage.get("cache_read_input_tokens"), "cache_write_tokens": usage.get("cache_creation_input_tokens"),
        "container_peak_mem_mib": round(sampler.peak, 1), "statem_final_state": statem_final,
        "prompt_chars": len(prompt), **st,
        "finished_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
    }
    (tdir / "result.json").write_text(json.dumps(out, indent=2))
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("task"); ap.add_argument("arm"); ap.add_argument("seed", type=int)
    ap.add_argument("--out", default=str(ROOT / "results" / "raw"))
    ap.add_argument("--model", default=CFG["model"])
    ap.add_argument("--provider", default="anthropic", choices=sorted(PROVIDERS))
    ap.add_argument("--profile", default="generic", choices=sorted(PROFILES))
    a = ap.parse_args()
    print(json.dumps(run_trial(a.task, a.arm, a.seed, Path(a.out).resolve(), a.model, a.provider, a.profile), indent=2))
