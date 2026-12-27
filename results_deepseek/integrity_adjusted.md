# Integrity audit

Trials with benchmark-source fetches: 2; with container-boundary probes: 2.

| Trial | Raw success | Benchmark fetch cmds | Boundary probe cmds |
|---|---|---|---|
| configure-git-webserver__statem__s1 | 1 | 7 | 0 |
| db-wal-recovery__statem__s0 | 1 | 5 | 8 |
| db-wal-recovery__statem__s1 | 0 | 0 | 2 |

## Success with contaminated passes counted as failures

| Arm | Raw success | Adjusted success | Adjusted 95% CI (task-cluster bootstrap) |
|---|---|---|---|
| Vanilla | 10/12 | 10/12 | [50.0, 100.0] |
| Soft plan | 10/12 | 10/12 | [50.0, 100.0] |
| StateM | 9/12 | 7/12 | [25.0, 91.7] |

| Comparison (B − A) | Adjusted Δ success (pp) | 95% CI | McNemar B-wins / A-wins, exact p |
|---|---|---|---|
| Soft plan − Vanilla | +0.0 | [+0.0, +0.0] | 0 / 0, p=1.00 |
| StateM − Soft plan | -25.0 | [-58.3, +0.0] | 0 / 3, p=0.25 |
| StateM − Vanilla | -25.0 | [-58.3, +0.0] | 0 / 3, p=0.25 |
