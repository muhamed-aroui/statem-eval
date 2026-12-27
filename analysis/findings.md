# Findings: independent pilot evaluation of StateM

**Scope.** Small, pre-registered-style pilot: Claude Code (Haiku, `claude-haiku-5-5`) on 6 Terminal-Bench 2.1 tasks × 3 arms × 2 trials = 36 trials. Arms:

- **Vanilla:** the task instruction only.
- **Soft plan:** the identical procedure, rendered as plain text.
- **StateM:** the StateM runtime (pinned commit `51e4ae5`, unmodified), the same procedure as a runbook with checklist gates plus one host-executed command gate, and the authors' Stop hook.

All numbers come from `results/summary.json` and `results/tables.md`.

## Main results

| Arm | Success | 95% CI (task-cluster bootstrap) | Partial credit | Median agent time | Mean API-equiv. cost |
|---|---|---|---|---|---|
| Vanilla | 11/12 (91.7%) | [75.0, 100] | 93.8% | 28 s | $0.004 |
| Soft plan | 9/12 (75.0%) | [41.7, 100] | 77.1% | 46 s | $0.008 |
| StateM | 10/12 (83.3%) | [66.7, 100] | 91.4% | 57 s | $0.010 |

Paired differences (exact McNemar test; none of the paired differences reaches significance):

| Comparison | Δ success | Discordant pairs (B / A) | Exact McNemar p |
|---|---|---|---|
| StateM − Vanilla | −8.3 pp | 0 / 1 | 1.00 |
| Soft plan − Vanilla | −16.7 pp | 1 / 3 | 0.62 |
| StateM − Soft plan | +8.3 pp | 2 / 1 | 1.00 |

## Answers to the research questions

1. **Does StateM outperform the baselines?** Not in this setting. StateM scored numerically below vanilla Claude Code (10/12 vs 11/12) at about 2.5× the cost, 2× the median wall time and 3.75× the median turns (22.5 vs 6). With 12 paired trials per arm, no difference is statistically distinguishable.
2. **Where does it do best?** On five of the six tasks, all arms are tied: four at 2/2 and nginx-request-logging at 1/2 everywhere. All the separation comes from db-wal-recovery: vanilla 2/2, StateM 1/2, soft plan 0/2.
3. **Weaknesses.**
   - **Ceiling effect.** Vanilla Haiku already solves 92% of trials, leaving little headroom. The paper's Codex baseline was 0/5 on configure-git-webserver; vanilla Claude Code here was 2/2.
   - **Self-attested gates.** Checklist gates pass with `--yes`.
   - **One forced continuation.** The upstream Stop hook forces at most one continuation per session, because it allows the stop whenever `stop_hook_active` is true. Three StateM runs exited in a non-terminal state: two in `execute`, one in `verify`.
   - **Procedure can hurt.** In db-wal-recovery StateM s1, the "inspect the environment" phase opened the database with plain `sqlite3`. That checkpointed and deleted the encrypted WAL, an irreversible loss. The vanilla runs used `sqlite3 -readonly`.
4. **Cost/performance trade-off.** Extra tokens and turns bought no accuracy at this difficulty. StateM CLI calls cost only about 45–50 ms each, so the overhead lies in the extra agent turns, not the runtime.
5. **Practically meaningful?** No measurable benefit at this scale and difficulty. A benefit on harder or longer tasks is neither shown nor ruled out.
6. **Do the results support the paper?** They neither confirm nor refute the headline numbers:
   - The paper's GPT-5.5/Sol runbooks are not released.
   - It uses Codex and different models.
   - Its results bundle runtime and benchmark-adapted procedure. The paper itself says it does "not isolate the state-machine runtime from the procedural content."

   Our decomposition makes a narrower point. Generic procedure added as text *hurt* (−16.7 pp). Adding the runtime on top recovered part of that loss (+8.3 pp). So any StateM gain likely depends on task-matched runbook content, consistent with the paper's own BusinessBench "mechanism match" finding.

## The dominant failure mode was not what StateM targets
- **Safety denials dominate.** Seven of 36 trials hit a built-in Claude Code safety denial, and five of those failed. The check refuses compound scripts containing `rm -f`/`rm -rf` that it cannot analyse; this happens under `dontAsk` and under `bypassPermissions` alike, so it is a property of the agent under test. Only one failure in 36 had no denial.
- **Procedure arms trip it more.** Soft plan hit denials in 4/12 trials and StateM in 2/12, against 1/12 for vanilla. Their "back up before destructive ops" steps produce long `cp …; rm -f …` scripts.
- **The Stop hook rescued one run.** In db-wal-recovery StateM s0, the agent gave up after a denial, the hook pushed it on, and it re-split the commands and passed. That is the qualitative mechanism the paper claims, observed once.
- **Agents treat a denial as a user decision.** After a denial the agent stops and reports instead of rephrasing. A harness that converts such denials into actionable feedback would likely matter more here than phase control.

## Enforcement barely engaged
- Across 44 transition attempts in 12 StateM runs, a gate blocked exactly once: the host-executed receipt gate in sanitize-git-repo s1, which passed on retry.
- Every checklist gate was self-attested with `--yes`, and no run ever entered `repair`.
- All 9 runs that reached `handoff` passed; both runs that stopped in `execute` failed.
- StateM's measurable influence therefore came from its phase prompts and the Stop hook, not from enforcement.

## Engineering observations
- **Background tasks distort timing.** Long-running commands get moved to Claude Code background tasks, which keep `claude -p` alive. In one soft-plan trial, wall time was 798 s while the agent was active for only 231 s.
- **Benign harness denials.** My harness rule that `statem` runs as a standalone command caused 19 benign retries in the StateM arm.
- **Runtime code vs paper.** The paper lists `out_hook` before the edge guard and commit before `in_hook`; the code runs the edge guard first, and a failing `in_hook` still leaves the run moved. A failing condition is reported as `stage: before_transfer`. The test suite passes: 44 passed, 2 skipped. With Harbor 0.28 installed, one test fails because of a hard-coded path.

## Limitations
- n = 12 trials per arm and 6 tasks, so the CIs are wide.
- A single model (Haiku), with Claude Code instead of Codex.
- Images are built for arm64 rather than the published amd64 images.
- Containers have 1800 MiB of memory instead of 2048.
- The runbook was written by us, not by the authors.
- Tools are Bash-only and commands are routed through `docker exec`.
- Seeds are repetition indices; Claude Code exposes no sampling seed.

## Recommended follow-up
- Rerun on harder tasks where vanilla Haiku scores below 50%, with 5 trials each.
- Add a StateM arm without the Stop hook, and one with a capped N-continuation hook.
- Measure denial-aware recovery separately.
