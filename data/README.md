# Data: Terminal-Bench 2.1 (6-task subset)

## Source
- Repository: https://github.com/harbor-framework/terminal-bench-2-1 (Apache-2.0), pinned at commit
  `12b7565679ce5006230b820666353673a133db93`.
- Retrieve with `./fetch_tasks.sh` (clones into `data/terminal-bench-2-1/`; not shipped with these artifacts).
- This is the benchmark used for the StateM paper's headline results (89 tasks, 5 trials each).

## Why this dataset
StateM is an execution harness for CLI coding agents, so the relevant "dataset" is an agentic
benchmark rather than a training corpus. Terminal-Bench 2.1:
- is the paper's own primary benchmark, which allows a direct check of the claims;
- consists of long-horizon terminal tasks whose failures are often procedural: forgetting a
  requirement, leaving a service stopped, skipping verification, or stopping early. These are the
  failure modes StateM targets;
- grades the final state of the environment with hidden pytest verifiers, so the score doesn't
  depend on what the agent claims it did.

BusinessBench, the paper's second benchmark, was not used. It needs task-family-specific runbooks
developed on a development split, and our budget (36 agent episodes) can't cover a development
and held-out protocol.

## Task selection (6 of 89)
Constraints: Apple M1 (arm64), 8 GB RAM (3.9 GB Docker VM), ~18 GB free disk, 36-trial budget.
Criteria, applied in order:
1. Buildable natively on arm64 with no QEMU or amd64 emulation, no GPU, no multi-GB downloads,
   and ≤ 2 GB container RAM.
2. Multi-step tasks where harness-level control plausibly matters: service readiness or
   persistence, exhaustive requirement coverage, destructive-operation safety, or edge-case
   verification.
3. Prefer tasks named in the paper's Table 3 (task-level improvements).

| Task | Difficulty | Category | Why it was included | In paper's Table 3 |
|---|---|---|---|---|
| configure-git-webserver | hard | sysadmin | git + SSH + post-receive hook + HTTP server that must stay alive; paper reports 0/5 → 5/5 | yes |
| pypi-server | medium | SWE | build a package and serve it from a persistent server | yes |
| sanitize-git-repo | medium | security | scrub every secret occurrence consistently (coverage) | yes |
| db-wal-recovery | medium | file-ops | recovery where destructive steps can lose data | yes |
| nginx-request-logging | medium | sysadmin | many exact config requirements; service must run | no |
| cancel-async-tasks | hard | SWE | async cancellation edge cases; agents tend to stop early | no |

Candidates excluded for feasibility: QEMU/VM tasks (install-windows-3.11, qemu-*), PyTorch, HF
or MTEB tasks, filter-js-from-html (declares 8 GB RAM, chromium), dna-* and protein-assembly
(declare 4 GB RAM), and large compile tasks. The full ranked candidate list is in
`analysis/benchmark_feasibility.md`.

## Preprocessing / transformations
- No task content was modified. Images were built from each task's `environment/Dockerfile`
  natively for linux/arm64 (`scripts/build_images.sh`) instead of pulling the published
  amd64-only images. This is a platform deviation: a task could in principle behave differently
  on arm64, but it affects all arms equally.
- Container limits: 1 CPU and 1800 MiB RAM, down from the declared 2048 MiB to fit two
  concurrent trials in the 3.9 GB Docker VM.
- Agent and verifier timeouts are each task's declared 900 s.

## Splits
There is no training. All six tasks are evaluation tasks. The StateM runbook was written
before any trial was run, using only the paper's design principles and generic terminal-task
reasoning. It was not tuned on these tasks: there is no dev/test split because nothing is
fitted. One pipeline-validation trial (nginx-request-logging, StateM arm) was run before the
main experiment to debug the harness. Its result was discarded, and the runbook text was not
changed afterward.

## Leakage risks and mitigations
- `tests/` and `solution/` are outside the Docker build context and never enter the image.
  Tests are copied into `/tests` only after the agent finishes.
- The agent's host working directory is an empty per-trial folder. All Bash commands are routed
  into the container, so the agent can't read the task repository on the host.
- The runbook routes only on task-visible information: no task IDs, no verifier knowledge.
  This differs from the authors' released `git_webserver_deploy` family gate, which mirrors
  that task's hidden verifier (clone → push → curl).
- Training-data contamination: Terminal-Bench tasks are public and carry a canary string; the
  agent model may have seen them. This affects all arms equally.
