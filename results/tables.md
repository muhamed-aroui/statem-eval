| Arm | Success (trials) | 95% CI (task-cluster bootstrap) | Partial credit | Task coverage | Median agent time (s) | Mean cost/trial (USD, API-equiv.) | Cost per success (USD) | Timeouts |
|---|---|---|---|---|---|---|---|---|
| Vanilla Claude Code | 11/12 (91.7%) | [75.0, 100.0] | 93.8% | 6/6 | 28 | 0.004 | 0.005 | 0 |
| Soft plan (same procedure, text only) | 9/12 (75.0%) | [41.7, 100.0] | 77.1% | 5/6 | 46 | 0.008 | 0.011 | 0 |
| StateM runtime + stop hook | 10/12 (83.3%) | [66.7, 100.0] | 91.4% | 6/6 | 57 | 0.010 | 0.013 | 0 |

| Comparison (B − A) | Δ success (pp) | 95% CI | McNemar B-wins / A-wins, exact p | Δ partial credit (pp) | 95% CI | Wilcoxon p | Δ mean cost (USD) | Δ median time (s) |
|---|---|---|---|---|---|---|---|---|
| Soft plan − Vanilla | -16.7 | [-50.0, +0.0] | 1 / 3, p=0.62 | -16.7 | [-50.0, +0.0] | 0.38 | +0.004 | +18 |
| StateM − Soft plan | +8.3 | [+0.0, +25.0] | 2 / 1, p=1.00 | +14.3 | [+0.0, +42.9] | 0.50 | +0.002 | +11 |
| StateM − Vanilla | -8.3 | [-25.0, +0.0] | 0 / 1, p=1.00 | -2.4 | [-7.1, +0.0] | 1.00 | +0.006 | +28 |

Per-task successes (out of 2 trials) and mean partial credit:

| Task | Vanilla | Soft plan | StateM |
|---|---|---|---|
| cancel-async-tasks | 2/2 (100%) | 2/2 (100%) | 2/2 (100%) |
| configure-git-webserver | 2/2 (100%) | 2/2 (100%) | 2/2 (100%) |
| db-wal-recovery | 2/2 (100%) | 0/2 (0%) | 1/2 (86%) |
| nginx-request-logging | 1/2 (62%) | 1/2 (62%) | 1/2 (62%) |
| pypi-server | 2/2 (100%) | 2/2 (100%) | 2/2 (100%) |
| sanitize-git-repo | 2/2 (100%) | 2/2 (100%) | 2/2 (100%) |
