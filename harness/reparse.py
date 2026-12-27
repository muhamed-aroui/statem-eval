#!/usr/bin/env python3
"""Re-derive agent-side fields of result.json from the saved agent_stream.jsonl (no re-run)."""
import json, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import os
from run_trial import parse_stream, provider_cost, ROOT  # noqa: E402
for d in sorted((Path(os.environ.get("TB_RESULTS_DIR", ROOT / "results")) / "raw").glob("*/result.json")):
    r = json.loads(d.read_text()); st = parse_stream(d.parent / "agent_stream.jsonl"); res = st.pop("result") or {}
    u = res.get("usage") or {}
    st["models_seen"] = sorted(st["models_seen"]); r.update(st)
    r.update({"num_turns": res.get("num_turns"), "agent_active_sec": round((res.get("agent_active_ms") or 0) / 1000, 1),
              "result_events": res.get("result_events"), "cost_usd_api_equiv": res.get("total_cost_usd") if r.get("provider", "anthropic") == "anthropic" else provider_cost(r["provider"], u),
              "cost_usd_claude_code_reported": res.get("total_cost_usd"),
              "permission_denials": len(res.get("permission_denials") or []),
              "input_tokens": u.get("input_tokens"), "output_tokens": u.get("output_tokens"),
              "cache_read_tokens": u.get("cache_read_input_tokens"), "cache_write_tokens": u.get("cache_creation_input_tokens")})
    d.write_text(json.dumps(r, indent=2))
print("reparsed")
