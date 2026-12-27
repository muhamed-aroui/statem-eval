# Integrity audit

Trials with benchmark-source fetches: 0; with container-boundary probes: 1.

| Trial | Raw success | Benchmark fetch cmds | Boundary probe cmds |
|---|---|---|---|
| db-wal-recovery__statem__s4 | 0 | 0 | 10 |

## Success with contaminated passes counted as failures

| Arm | Raw success | Adjusted success | Adjusted 95% CI (task-cluster bootstrap) |
|---|---|---|---|
| StateM | 4/15 | 4/15 | [0.0, 60.0] |

| Comparison (B − A) | Adjusted Δ success (pp) | 95% CI | McNemar B-wins / A-wins, exact p |
|---|---|---|---|
