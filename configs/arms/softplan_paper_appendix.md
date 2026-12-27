## Working procedure
Follow these phases, starting at `start`. The allowed moves between phases are listed at the end; finish only in `handoff`.
Before leaving each phase, make sure its checklist is satisfied.

### Phase: start
Initialize the run context from durable project files. Read the task description,
progress.md, StateM history, architecture notes, and any project rules
before planning. It is fine to inspect the full runbook with
‘StateM state‘; use ‘cur‘, ‘next‘, and ‘goto‘ to execute the current step
with discipline. Do not use ‘/clear‘ as part of the normal loop; use the
session_refresh node and safe compaction when a later cycle needs cleaner
context.
On entering: Load the task brief, progress.md, StateM history, and any architecture notes before planning.
Checklist before leaving this phase:
- Task brief was read
- Relevant files were inspected
- Constraints were noted

### Phase: plan
Generate an implementation plan from the task context, current progress,
architecture notes, and project rules.
Checklist before leaving this phase:
- Plan has been reviewed and is concrete enough to execute.
- `progress.md` in the project directory exists and is non-empty

### Phase: execute
Execute the plan while keeping edits scoped. Update progress before
leaving this state. If the concrete task or implementation approach
creates state-specific review needs, register current-entry dynamic
checks before leaving execute.
On entering: Use ‘StateM dynamic path‘ and ‘StateM dynamic write‘ to register task-specific current-entry checks when the implementation needs them.
Before leaving: Update progress.md before moving on.
Checklist before leaving this phase:
- Implementation matches the plan
- Tests or verification were run
- No unrelated files were changed

### Phase: review
Review the implementation before handing work back to the user. Compare
the code against the plan, project docs, constraints, and golden rules.
If the implementation differs from the plan, decide whether the change is
justified and make sure the new consideration is recorded in progress.md
or the final handoff. Prefer returning to execute when the review finds a
fixable gap.
Before leaving: Record review notes, verification results, and any remaining risks before leaving review.
Checklist before leaving this phase:
- Implementation follows the task and current plan, or deviations are justified
- Relevant docs, architecture notes, and local conventions were followed
- Constraints and golden rules were checked explicitly
- Edited file scope is appropriate and unrelated changes were not reverted
- Tests, lint, or equivalent verification were run, or blockers are recorded
- Remaining risks and follow-ups are clear enough for the user handoff

### Phase: handoff
Hand the run back to the user. Summarize what changed, verification run,
current state, known risks, and the recommended next command if work will
continue later.
On entering: Before replying to the user, read progress.md and StateM history so the handoff is grounded in durable state.

### Phase: session_refresh
Use this node only after a complete review pass when another loop will
continue and the context contains stale attempts or noisy intermediate
output. Generate a safe compaction instruction with
‘StateM compact-prompt --run-id <id>‘, compact through the host UI, then
restore attention with ‘StateM cur‘ and ‘StateM history‘.
Checklist before leaving this phase:
- progress.md and StateM history contain the durable facts needed after compaction
- Safe compaction was applied, or the context was judged clean enough to skip it
- Current state and next transition were rechecked after compaction

### Allowed moves
- start -> plan: Initial context is loaded.
- plan -> execute: Plan is ready for execution.
- execute -> review: Implementation is ready for review.
- review -> execute: Review found changes that need another execution pass.
- review -> handoff: Review passed, or remaining issues and blockers are documented for the user.
- review -> session_refresh: Review passed and another loop will continue in a cleaner session.
- session_refresh -> plan: Session context is compacted or intentionally kept, and state was restored.
