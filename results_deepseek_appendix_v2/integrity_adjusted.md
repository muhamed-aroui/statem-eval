# Integrity audit

Trials with benchmark-source fetches: 1; with container-boundary probes: 2.

| Trial | Raw success | Benchmark fetch cmds | Boundary probe cmds |
|---|---|---|---|
| configure-git-webserver__softplan__s0 | 1 | 11 | 0 |
| db-wal-recovery__softplan__s0 | 0 | 0 | 3 |
| db-wal-recovery__vanilla__s0 | 0 | 0 | 2 |

## Success with contaminated passes counted as failures

| Arm | Raw success | Adjusted success | Adjusted 95% CI (task-cluster bootstrap) |
|---|---|---|---|
| Vanilla | 8/12 | 8/12 | [33.3, 91.7] |
| Soft plan | 10/12 | 9/12 | [58.3, 91.7] |
| StateM | 11/12 | 11/12 | [75.0, 100.0] |

| Comparison (B − A) | Adjusted Δ success (pp) | 95% CI | McNemar B-wins / A-wins, exact p |
|---|---|---|---|
| Soft plan − Vanilla | +8.3 | [-16.7, +33.3] | 2 / 1, p=1.00 |
| StateM − Soft plan | +16.7 | [+0.0, +33.3] | 2 / 0, p=0.50 |
| StateM − Vanilla | +25.0 | [+8.3, +41.7] | 3 / 0, p=0.25 |
