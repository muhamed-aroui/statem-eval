#!/usr/bin/env python3
"""Append a DeepSeek account-balance snapshot to a JSON-lines file (realized-cost measurement).

usage: ds_balance.py <label> <out.jsonl>
Realized spend of a run = balance(before) - balance(after); valid only if nothing else uses the key meanwhile.
"""
import json
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
p = json.loads((ROOT / "configs" / "providers.json").read_text())["deepseek"]
kv = dict(l.split("=", 1) for l in Path(p["key_file"]).expanduser().read_text().split() if "=" in l)
req = urllib.request.Request("https://api.deepseek.com/user/balance",
                             headers={"Authorization": f"Bearer {kv[p['key_var']].strip()}"})
bal = json.load(urllib.request.urlopen(req, timeout=30))
rec = {"label": sys.argv[1], "time": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
       "balances": [{k: b[k] for k in ("currency", "total_balance")} for b in bal["balance_infos"]]}
with open(sys.argv[2], "a") as f:
    f.write(json.dumps(rec) + "\n")
print(json.dumps(rec))
