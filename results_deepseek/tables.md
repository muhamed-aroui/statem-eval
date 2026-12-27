| Arm | Success (trials) | 95% CI (task-cluster bootstrap) | Partial credit | Task coverage | Median agent time (s) | Mean cost/trial (USD, API-equiv.) | Cost per success (USD) | Timeouts |
|---|---|---|---|---|---|---|---|---|
| Vanilla Claude Code | 10/12 (83.3%) | [50.0, 100.0] | 94.4% | 5/6 | 90 | 0.028 | 0.033 | 0 |
| Soft plan (same procedure, text only) | 10/12 (83.3%) | [50.0, 100.0] | 94.4% | 5/6 | 114 | 0.042 | 0.051 | 0 |
| StateM runtime + stop hook | 9/12 (75.0%) | [41.7, 100.0] | 92.1% | 5/6 | 245 | 0.059 | 0.079 | 0 |

| Comparison (B − A) | Δ success (pp) | 95% CI | McNemar B-wins / A-wins, exact p | Δ partial credit (pp) | 95% CI | Wilcoxon p | Δ mean cost (USD) | Δ median time (s) |
|---|---|---|---|---|---|---|---|---|
| Soft plan − Vanilla | +0.0 | [+0.0, +0.0] | 0 / 0, p=1.00 | +0.0 | [+0.0, +0.0] | 1.00 | +0.015 | +24 |
| StateM − Soft plan | -8.3 | [-25.0, +0.0] | 0 / 1, p=1.00 | -2.4 | [-7.1, +0.0] | 1.00 | +0.017 | +131 |
| StateM − Vanilla | -8.3 | [-25.0, +0.0] | 0 / 1, p=1.00 | -2.4 | [-7.1, +0.0] | 1.00 | +0.031 | +155 |

Per-task successes (out of 2 trials) and mean partial credit:

| Task | Vanilla | Soft plan | StateM |
|---|---|---|---|
| cancel-async-tasks | 2/2 (100%) | 2/2 (100%) | 2/2 (100%) |
| configure-git-webserver | 2/2 (100%) | 2/2 (100%) | 2/2 (100%) |
| db-wal-recovery | 2/2 (100%) | 2/2 (100%) | 1/2 (86%) |
| nginx-request-logging | 2/2 (100%) | 2/2 (100%) | 2/2 (100%) |
| pypi-server | 2/2 (100%) | 2/2 (100%) | 2/2 (100%) |
| sanitize-git-repo | 0/2 (67%) | 0/2 (67%) | 0/2 (67%) |
