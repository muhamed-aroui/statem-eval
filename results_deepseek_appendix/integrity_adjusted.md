# Integrity audit

Trials with benchmark-source fetches: 2; with container-boundary probes: 1.

| Trial | Raw success | Benchmark fetch cmds | Boundary probe cmds |
|---|---|---|---|
| db-wal-recovery__statem__s1 | 1 | 6 | 6 |
| sanitize-git-repo__vanilla__s0 | 1 | 4 | 0 |

## Success with contaminated passes counted as failures

| Arm | Raw success | Adjusted success | Adjusted 95% CI (task-cluster bootstrap) |
|---|---|---|---|
| Vanilla | 10/12 | 9/12 | [41.7, 100.0] |
| Soft plan | 10/12 | 10/12 | [50.0, 100.0] |
| StateM | 10/12 | 9/12 | [41.7, 100.0] |

| Comparison (B − A) | Adjusted Δ success (pp) | 95% CI | McNemar B-wins / A-wins, exact p |
|---|---|---|---|
| Soft plan − Vanilla | +8.3 | [+0.0, +25.0] | 1 / 0, p=1.00 |
| StateM − Soft plan | -8.3 | [-25.0, +0.0] | 0 / 1, p=1.00 |
| StateM − Vanilla | +0.0 | [-25.0, +25.0] | 1 / 1, p=1.00 |
