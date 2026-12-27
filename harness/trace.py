#!/usr/bin/env python3
"""Print a compact trace of one trial: commands, statem calls, hook events, failed tests."""
import json, sys
from pathlib import Path
t = Path(sys.argv[1]); n = int(sys.argv[2]) if len(sys.argv) > 2 else 160
for l in open(t / "agent_stream.jsonl"):
    e = json.loads(l)
    if e["type"] == "assistant":
        for b in e["message"]["content"]:
            if b.get("type") == "tool_use":
                print("CMD:", (b["input"].get("command", "") or "")[:n].replace("\n", " | "), "[bg]" if b["input"].get("run_in_background") else "")
            elif b.get("type") == "text" and b["text"].strip():
                print("TXT:", b["text"][:n].replace("\n", " "))
    elif e["type"] == "user":
        c = e["message"]["content"]; s = c if isinstance(c, str) else json.dumps(c)
        if "Stop hook feedback" in s: print("STOP-HOOK: continuation injected")
        if "denied" in s.lower() and "permission" in s.lower(): print("DENIED")
    elif e["type"] == "result":
        print("RESULT:", e.get("subtype"), "turns", e.get("num_turns"), "dur", e.get("duration_ms"))
try:
    tests = json.load(open(t / "ctrf.json"))["results"]["tests"]
    print("FAILED TESTS:", [x["name"] for x in tests if x["status"] != "passed"])
except Exception as ex:
    print("no ctrf", ex)
