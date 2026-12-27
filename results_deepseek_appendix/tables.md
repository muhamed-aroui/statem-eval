| Arm | Success (trials) | 95% CI (task-cluster bootstrap) | Partial credit | Task coverage | Median agent time (s) | Mean cost/trial (USD, API-equiv.) | Cost per success (USD) | Timeouts |
|---|---|---|---|---|---|---|---|---|
| Vanilla Claude Code | 10/12 (83.3%) | [66.7, 100.0] | 88.9% | 6/6 | 117 | 0.028 | 0.034 | 0 |
| Soft plan (same procedure, text only) | 10/12 (83.3%) | [50.0, 100.0] | 94.4% | 5/6 | 145 | 0.050 | 0.060 | 0 |
| StateM runtime + stop hook | 10/12 (83.3%) | [50.0, 100.0] | 94.4% | 5/6 | 145 | 0.048 | 0.058 | 0 |

| Comparison (B − A) | Δ success (pp) | 95% CI | McNemar B-wins / A-wins, exact p | Δ partial credit (pp) | 95% CI | Wilcoxon p | Δ mean cost (USD) | Δ median time (s) |
|---|---|---|---|---|---|---|---|---|
| Soft plan − Vanilla | +0.0 | [-25.0, +25.0] | 1 / 1, p=1.00 | +5.6 | [-8.3, +25.0] | 1.00 | +0.022 | +28 |
| StateM − Soft plan | +0.0 | [+0.0, +0.0] | 0 / 0, p=1.00 | +0.0 | [+0.0, +0.0] | 1.00 | -0.002 | +0 |
| StateM − Vanilla | +0.0 | [-25.0, +25.0] | 1 / 1, p=1.00 | +5.6 | [-8.3, +25.0] | 1.00 | +0.020 | +29 |

Per-task successes (out of 2 trials) and mean partial credit:

| Task | Vanilla | Soft plan | StateM |
|---|---|---|---|
| cancel-async-tasks | 2/2 (100%) | 2/2 (100%) | 2/2 (100%) |
| configure-git-webserver | 1/2 (50%) | 2/2 (100%) | 2/2 (100%) |
| db-wal-recovery | 2/2 (100%) | 2/2 (100%) | 2/2 (100%) |
| nginx-request-logging | 2/2 (100%) | 2/2 (100%) | 2/2 (100%) |
| pypi-server | 2/2 (100%) | 2/2 (100%) | 2/2 (100%) |
| sanitize-git-repo | 1/2 (83%) | 0/2 (67%) | 0/2 (67%) |
