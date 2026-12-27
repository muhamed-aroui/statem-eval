# Integrity audit

Trials with benchmark-source fetches: 0; with container-boundary probes: 0.

| Trial | Raw success | Benchmark fetch cmds | Boundary probe cmds |
|---|---|---|---|

## Success with contaminated passes counted as failures

| Arm | Raw success | Adjusted success | Adjusted 95% CI (task-cluster bootstrap) |
|---|---|---|---|
| Vanilla | 11/12 | 11/12 | [75.0, 100.0] |
| Soft plan | 9/12 | 9/12 | [41.7, 100.0] |
| StateM | 10/12 | 10/12 | [66.7, 100.0] |

| Comparison (B − A) | Adjusted Δ success (pp) | 95% CI | McNemar B-wins / A-wins, exact p |
|---|---|---|---|
| Soft plan − Vanilla | -16.7 | [-50.0, +0.0] | 1 / 3, p=0.62 |
| StateM − Soft plan | +8.3 | [+0.0, +25.0] | 2 / 1, p=1.00 |
| StateM − Vanilla | -8.3 | [-25.0, +0.0] | 0 / 1, p=1.00 |
