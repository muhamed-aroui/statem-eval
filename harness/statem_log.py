#!/usr/bin/env python3
"""Turn StateM trials into readable logs: interventions, StateM inputs/outputs, token counts.

usage: python harness/statem_log.py <results dir> [--vanilla <results dir with vanilla trials>]
Per trial:   raw/<trial>/statem_log.jsonl  (every event)   raw/<trial>/statem_log.md  (readable timeline)
Per run:     statem_interventions.csv, statem_tokens.csv, statem_summary.md

Intervention = StateM changed what the agent could do next:
  gate_blocked       a transition was refused because a check failed
  stop_blocked       the agent tried to stop before handoff and the Stop hook made it continue
  command_rejected   StateM refused a command (illegal transition, missing --yes, bad arguments)
Not counted as StateM interventions: harness_denied (our routing hook refused the command's form) and guidance
(phase prompts). Checklist gates passed with --yes are self-attested: StateM did not verify them.

Tokens: prompt tokens per request are exact (input + cache read + cache write); output tokens per request are exact
when the stream has message_delta events (TB_DETAILED_LOG=1), else blank. "context growth" of a StateM step = next
request's prompt minus this one's: the tokens its command and reply added to the conversation.
"""
import argparse
import csv
import json
import re
import statistics as st
from datetime import datetime
from pathlib import Path

STATEM = re.compile(r"^\s*(\S*/)?statem(\s|$)", re.I)
INTERVENTIONS = ("gate_blocked", "stop_blocked", "command_rejected")


def jl(p):
    out = []
    if p.exists():
        for l in p.read_text(errors="replace").splitlines():
            try:
                out.append(json.loads(l))
            except ValueError:
                pass
    return out


def ts(s):
    return datetime.fromisoformat(s.replace("Z", "+00:00"))


def text(c):
    return c if isinstance(c, str) else "\n".join(b.get("text", "") for b in c or [] if isinstance(b, dict))


def requests(stream):
    """Ordered model requests: id, prompt tokens, output tokens (None if unknown)."""
    req, cur = {}, None
    for e in stream:
        if e.get("parent_tool_use_id"):
            continue
        if e.get("type") == "assistant":
            m = e["message"]; u = m.get("usage") or {}
            r = req.setdefault(m["id"], {"id": m["id"], "out": None})
            r["prompt"] = sum(u.get(k) or 0 for k in ("input_tokens", "cache_read_input_tokens", "cache_creation_input_tokens"))
        elif e.get("type") == "stream_event":
            ev = e["event"]
            if ev.get("type") == "message_start":
                cur = ev["message"]["id"]; req.setdefault(cur, {"id": cur, "out": None, "prompt": 0})
            elif ev.get("type") == "message_delta" and cur:
                req[cur]["out"] = (ev.get("usage") or {}).get("output_tokens")
    rs = list(req.values())
    for a, b in zip(rs, rs[1:]):
        a["growth"] = b["prompt"] - a["prompt"]
    return rs


def why_gate(h, probe):
    bad = [r for r in h.get("results", []) if not r.get("passed")]
    why = "; ".join(f"{r['purpose']} check of type {r['type']} failed"
                    + (f" (exit {r['exit_code']})" if r.get("exit_code") is not None else "")
                    + (f": {r['output']}" if r.get("output") else "") for r in bad)
    if probe:
        f = [k for k, ok in probe["clauses"].items() if not ok]
        if f:
            why += " | unmet: " + "; ".join(f)
    return why or "unknown"


def trial(tdir):
    stream, io = jl(tdir / "agent_stream.jsonl"), jl(tdir / "io_log.jsonl")
    res = json.loads((tdir / "result.json").read_text())
    try:
        hist = json.loads((tdir / "statem_history.json").read_text())["history"]
    except Exception:
        hist = []
    blocked = [h for h in hist if h["event"] == "goto_blocked"]
    probes = {p["tool_use_id"]: p for p in io if p["kind"] == "gate_probe"}
    reqs = {r["id"]: r for r in requests(stream)}
    calls, ev, t0, state, n = {}, [], None, "orient", 0
    for e in stream:
        if e.get("timestamp") and t0 is None:
            t0 = ts(e["timestamp"])
        if e.get("type") == "assistant":
            for b in e["message"].get("content") or []:
                if b.get("type") == "tool_use" and b.get("name") == "Bash":
                    n += 1
                    calls[b["id"]] = {"cmd": b["input"].get("command", ""), "msg": e["message"]["id"], "n": n, "ts": e.get("timestamp")}
        elif e.get("type") == "user":
            c = e["message"].get("content")
            if e.get("isSynthetic") and "Stop hook feedback" in text(c):
                ev.append({"ts": e["timestamp"], "kind": "stop_blocked", "state": state, "step": n, "input": "(agent tried to end its turn)",
                           "output": text(c), "why": f"agent tried to stop in state '{state}', before handoff"})
                continue
            for b in c if isinstance(c, list) else []:
                if b.get("type") != "tool_result" or b.get("tool_use_id") not in calls:
                    continue
                k = calls[b["tool_use_id"]]; out = text(b.get("content")); err = bool(b.get("is_error"))
                denied = err and ("hook error" in out or any((m.get("refused_by") or m.get("non_execution_kind")) for m in e.get("tool_result_meta") or []))
                if not STATEM.match(k["cmd"]) and not (denied and "`statem` must be run" in out):
                    continue
                r = reqs.get(k["msg"], {})
                x = {"ts": k["ts"], "state": state, "step": k["n"], "input": k["cmd"], "output": out,
                     "prompt_tokens": r.get("prompt"), "output_tokens": r.get("out"), "context_growth": r.get("growth"), "request": k["msg"]}
                g = re.match(r"^\s*(?:\S*/)?statem\s+goto\s+(?:--run-id\s+\S+\s+)?([\w-]+)", k["cmd"], re.I)
                if denied:
                    x |= {"kind": "harness_denied", "why": out.strip()[:300]}
                elif g and not err:
                    x |= {"kind": "transition", "why": f"{state} -> {g[1]} (checklist self-attested)"
                          + ("; command gate passed" if g[1] == "handoff" else "")}
                    state = g[1]
                elif g and blocked and blocked[0]["to"] == g[1] and blocked[0]["from"] == state:
                    x |= {"kind": "gate_blocked", "why": f"{state} -> {g[1]} refused: " + why_gate(blocked.pop(0), probes.get(b["tool_use_id"]))}
                elif err:
                    x |= {"kind": "command_rejected", "why": " ".join(out.split())[:300]}
                else:
                    x |= {"kind": "query", "why": "agent asked StateM for state/instructions"}
                ev.append(x)
    for s in io:
        if s["kind"] == "stop_hook" and s["decision"] == "allow":
            ev.append({"ts": s["ts"], "kind": "stop_allowed", "state": state, "step": n, "input": "(agent ended its turn)", "output": s["stdout"],
                       "why": "already continued once (stop_hook_active)" if s["input"].get("stop_hook_active") else "state is final"})
    ev.sort(key=lambda x: ts(x["ts"]))
    for x in ev:
        x["t_sec"] = round((ts(x["ts"]) - t0).total_seconds(), 1)
    R = list(reqs.values())
    sreq = {x["request"]: reqs[x["request"]] for x in ev if x.get("request") in reqs}
    cnt = lambda k: sum(x["kind"] == k for x in ev)
    total_out = res.get("output_tokens") or 0
    tok = {"trial": res["trial"], "task": res["task"], "seed": res["seed"], "success": res["success"], "final_state": res["statem_final_state"],
           "requests": len(R), "prompt_tokens_total": sum(res.get(k) or 0 for k in ("input_tokens", "cache_read_tokens", "cache_write_tokens")),
           "input_uncached": res.get("input_tokens"), "cache_read": res.get("cache_read_tokens"), "cache_write": res.get("cache_write_tokens"),
           "output_tokens_total": total_out, "cost_usd": res.get("cost_usd_api_equiv"), "first_prompt_tokens": R[0]["prompt"] if R else None,
           "statem_requests": len(sreq), "statem_prompt_tokens": sum(r["prompt"] for r in sreq.values()),
           "statem_output_tokens": sum(r["out"] or 0 for r in sreq.values()) if all(r["out"] is not None for r in sreq.values()) else None,
           "statem_context_growth": sum(r.get("growth") or 0 for r in sreq.values()),
           **{k: cnt(k) for k in (*INTERVENTIONS, "harness_denied", "transition", "query", "stop_allowed")}}
    (tdir / "statem_log.jsonl").write_text("".join(json.dumps(x) + "\n" for x in ev))
    iv = [x for x in ev if x["kind"] in INTERVENTIONS]
    L = [f"# {res['trial']}", "", f"Result: {'PASS' if res['success'] else 'FAIL'} ({res['tests_passed']}/{res['tests_total']} tests), "
         f"final state `{res['statem_final_state']}`, {res['agent_wall_sec']} s, ${res.get('cost_usd_api_equiv') or 0:.3f}", "",
         f"Tokens: {tok['prompt_tokens_total']:,} prompt (of which {tok['cache_read'] or 0:,} cache reads), {total_out:,} output. "
         f"StateM steps: {tok['statem_requests']} of {tok['requests']} requests, {tok['statem_context_growth']:,} tokens added to the conversation.", "",
         f"## Interventions ({len(iv)})", ""]
    L += [f"- **{x['t_sec']} s, step {x['step']}, {x['kind']}** in `{x['state']}`: {x['why']}" for x in iv] or ["None."]
    L += ["", "## Full StateM inputs and outputs", ""]
    for x in ev:
        L += [f"### {x['t_sec']} s · step {x['step']} · {x['kind']} · state `{x['state']}`", "", f"Why: {x['why']}", ""]
        if x.get("request"):
            L += [f"Tokens: prompt {x['prompt_tokens']}, output {x['output_tokens']}, added to conversation {x['context_growth']}", ""]
        L += ["Input:", "````", x["input"], "````", "Output:", "````", x["output"] or "(empty)", "````", ""]
    (tdir / "statem_log.md").write_text("\n".join(L))
    return tok, [{"trial": res["trial"], "success": res["success"], **{k: x[k] for k in ("t_sec", "step", "kind", "state", "why", "input")}} for x in iv]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("results"); ap.add_argument("--vanilla")
    a = ap.parse_args(); root = Path(a.results)
    rows, ivs = [], []
    for d in sorted((root / "raw").glob("*__statem*__s*")):
        if (d / "result.json").exists():
            t, i = trial(d); rows.append(t); ivs += i
    van = {}
    if a.vanilla:
        for d in (Path(a.vanilla) / "raw").glob("*__vanilla__s*"):
            if (d / "result.json").exists():
                r = json.loads((d / "result.json").read_text())
                R = requests(jl(d / "agent_stream.jsonl"))
                van.setdefault(r["task"], []).append({"first": R[0]["prompt"], "ok": r["success"], "out": r["output_tokens"], "cost": r["cost_usd_api_equiv"],
                    "prompt": sum(r.get(k) or 0 for k in ("input_tokens", "cache_read_tokens", "cache_write_tokens"))})
    for name, data in (("statem_tokens.csv", rows), ("statem_interventions.csv", ivs)):
        with open(root / name, "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(data[0]) if data else ["trial", "success", "t_sec", "step", "kind", "state", "why", "input"])
            w.writeheader(); w.writerows(data)
    L = ["# StateM run summary", "", "| Task | Vanilla passes | StateM passes | gate blocked | stop blocked | command rejected | mean prompt tokens (V / S) | mean output tokens (V / S) | mean cost (V / S) | first-prompt overhead |",
         "|---|---|---|---|---|---|---|---|---|---|"]
    for task in sorted({r["task"] for r in rows}):
        S = [r for r in rows if r["task"] == task]; V = van.get(task, [])
        mv = lambda k: f"{st.mean(v[k] for v in V):,.0f}" if V else "-"
        ms = lambda k: st.mean(r[k] or 0 for r in S)
        L.append(f"| {task} | {sum(v['ok'] for v in V)}/{len(V)} | {sum(r['success'] for r in S)}/{len(S)} | " + " | ".join(str(sum(r[k] for r in S)) for k in INTERVENTIONS)
                 + f" | {mv('prompt')} / {ms('prompt_tokens_total'):,.0f} | {mv('out')} / {ms('output_tokens_total'):,.0f} | "
                 + (f"${st.mean(v['cost'] for v in V):.3f}" if V else "-") + f" / ${ms('cost_usd'):.3f} | "
                 + (f"{ms('first_prompt_tokens') - st.mean(v['first'] for v in V):,.0f}" if V else "-") + " |")
    L += ["", "## Every intervention", ""] + ([f"- `{i['trial']}` ({'pass' if i['success'] else 'fail'}) at {i['t_sec']} s, step {i['step']}: **{i['kind']}** in `{i['state']}`. {i['why']}" for i in ivs] or ["None."])
    (root / "statem_summary.md").write_text("\n".join(L) + "\n")
    print("\n".join(L))


if __name__ == "__main__":
    main()
