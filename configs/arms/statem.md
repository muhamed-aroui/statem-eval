## StateM runbook (required)
This task is managed by a StateM state-machine runbook (run id `trial`, already started). StateM keeps the authoritative current phase, the legal transitions, and the checks required before each transition. It runs on the controller side; invoke it with the Bash tool as a standalone command (no pipes or chaining):

1. Before working, and whenever you are unsure what to do next, run `statem cur --run-id trial` to see the current state, its instructions, and its exit checks. `statem next --run-id trial` lists legal transitions; `statem history --run-id trial --tail 10` shows what happened so far.
2. Do the work the current state asks for (all task work happens in the task environment through ordinary Bash commands).
3. When the state is complete, run `statem goto <next-state> --run-id trial --yes`. Pass `--yes` only after you have actually satisfied every checklist item; `--yes` does not bypass command checks.
4. A blocked transition is feedback: stay in the state, fix the reported problem, and retry.
5. Do not edit the runbook or the StateM state directory.
6. You are finished only when `statem cur --run-id trial` shows `handoff`. Do not stop before that.
