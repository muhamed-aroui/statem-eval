#!/usr/bin/env python3
"""Render a StateM runbook's phases + checks as plain text (the 'softplan' arm).
Same content the StateM arm sees, but no runtime, no gates, no stop hook.

  make_softplan.py                       -> configs/arms/softplan.md from runbook_tb_generic.yaml (original output)
  make_softplan.py --profile paper_appendix -> configs/arms/softplan_paper_appendix.md from runbook_coding_agent_loop.yaml
"""
import argparse
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "third_party" / "statem"))
from statem.miniyaml import loads as load  # noqa: E402  (the runtime's own YAML parser)
R = Path(__file__).resolve().parents[1]
ap = argparse.ArgumentParser()
ap.add_argument("--profile", default="generic", choices=["generic", "paper_appendix"])
a = ap.parse_args()


def items(bt):
    """Human-readable lines for before_transfer checks (dict or list form)."""
    out = []
    for c in (bt if isinstance(bt, list) else [bt]):
        t = c.get("type")
        if t == "checklist":
            out += c["items"]
        elif t == "manual":
            out.append(c["prompt"])
        elif t == "predicate":
            name = Path(c["path"]).name
            out.append(f"`{name}` in the project directory exists" + (" and is non-empty" if c.get("non_empty") else ""))
        elif t == "command":
            out.append(f"`{c['run']}` succeeds")
    return out


if a.profile == "generic":
    spec = load((R / "configs" / "runbook_tb_generic.yaml").read_text())
    out = ["## Working procedure",
           "Follow these phases in order: orient -> plan -> execute -> verify -> (repair -> verify)* -> handoff.",
           "Before leaving each phase, make sure its checklist is satisfied.", ""]
    for name, node in spec["nodes"].items():
        out.append(f"### Phase: {name}")
        out.append(node["prompt"].strip())
        hook = node.get("in_hook")
        if hook and hook.get("text"):
            out.append(f"Note: {hook['text']}")
        bt = node.get("before_transfer")
        if bt:
            out.append("Checklist before leaving this phase:")
            out += [f"- {i}" for i in bt["items"]]
        out.append("")
    out.append("Only finish (handoff) when /tmp/statem/requirements.md and /tmp/statem/verification.md exist, "
               "verification.md contains at least one `=> PASS` line and no `=> FAIL` line.")
    dest = R / "configs" / "arms" / "softplan.md"
else:
    spec = load((R / "configs" / "runbook_coding_agent_loop.yaml").read_text())
    out = ["## Working procedure",
           f"Follow these phases, starting at `{spec['initial']}`. The allowed moves between phases are listed at the end; "
           "finish only in `handoff`.",
           "Before leaving each phase, make sure its checklist is satisfied.", ""]
    for name, node in spec["nodes"].items():
        out.append(f"### Phase: {name}")
        out.append(node["prompt"].strip())
        for key, label in (("in_hook", "On entering"), ("out_hook", "Before leaving")):
            h = node.get(key)
            if h and h.get("text"):
                out.append(f"{label}: {h['text']}")
        if node.get("before_transfer"):
            out.append("Checklist before leaving this phase:")
            out += [f"- {i}" for i in items(node["before_transfer"])]
        out.append("")
    out.append("### Allowed moves")
    out += [f"- {e['from']} -> {e['to']}: {e.get('condition', '')}" for e in spec["edges"]]
    dest = R / "configs" / "arms" / "softplan_paper_appendix.md"
dest.write_text("\n".join(out) + "\n")
print("\n".join(out))
