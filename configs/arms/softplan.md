## Working procedure
Follow these phases in order: orient -> plan -> execute -> verify -> (repair -> verify)* -> handoff.
Before leaving each phase, make sure its checklist is satisfied.

### Phase: orient
Read the task instruction again and inspect the environment (files, tools, running
services, versions) before changing anything. Write the explicit requirements as a
numbered list to /tmp/statem/requirements.md inside the task environment: every
deliverable, path, port, format, name, and constraint the instruction states.
Also note which requirements must still be true AFTER you stop (e.g. services that
must keep running, files that must persist).
Note: Each requirement must be checkable. Implicit requirements (long-running services, exact output formats, preserved data) are the ones most often missed.
Checklist before leaving this phase:
- The task instruction was re-read in full
- The environment was inspected before any modification
- /tmp/statem/requirements.md lists every explicit deliverable and constraint

### Phase: plan
Write a short plan to /tmp/statem/plan.md: the steps, and for each requirement in
/tmp/statem/requirements.md the concrete command you will use to verify it the way
the eventual consumer (a user, a client, a test) would exercise it.
Checklist before leaving this phase:
- Every requirement has a concrete consumer-facing verification command
- Destructive operations are preceded by a backup or a read-only inspection step

### Phase: execute
Implement the plan. Keep changes scoped to the task. If you discover a new
requirement, add it to /tmp/statem/requirements.md.
Checklist before leaving this phase:
- All planned steps were carried out
- Long-running processes were started detached so they survive the end of the session

### Phase: verify
Re-run EVERY verification command from /tmp/statem/plan.md from a fresh shell, against
the final state of the environment (not against earlier intermediate results).
Record each requirement, the command, and its actual output in
/tmp/statem/verification.md, ending each requirement's entry with a line that is
exactly `=> PASS` or `=> FAIL`. If anything fails, go to repair. Only go to handoff
when every requirement passes.
Checklist before leaving this phase:
- Every requirement was verified from a fresh shell against the final state
- /tmp/statem/verification.md records command output and a `=> PASS` / `=> FAIL` line per requirement

### Phase: repair
Fix the failing requirement(s) recorded in /tmp/statem/verification.md, then go back
to verify. Do not weaken or delete a requirement to make it pass.
Checklist before leaving this phase:
- The root cause of each failing requirement was addressed

### Phase: handoff
The task is complete. Give a brief final summary and stop.

Only finish (handoff) when /tmp/statem/requirements.md and /tmp/statem/verification.md exist, verification.md contains at least one `=> PASS` line and no `=> FAIL` line.
