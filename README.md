# StateM: independent pilot evaluation

This folder is a controlled ablation of **StateM**, a state-machine harness for CLI coding agents
(Qin et al., arXiv 2608.15089; github.com/henryqin1997/statem). It runs on Terminal-Bench 2.1
and is not affiliated with the authors.

**Question.** Does StateM improve a fixed agent? If it does, is the gain from the runtime and its
enforcement, or from the procedure written into the runbook?

**Answer (pilot, n = 36).** Not measurably, at this difficulty level. All arms used Claude Code on Haiku,
6 tasks, 2 trials per arm.

| Arm | Success | Mean cost/trial |
|---|---|---|
| Vanilla | 11/12 | $0.004 |
| Soft plan (same procedure as text) | 9/12 | $0.008 |
| StateM runtime + gates + Stop hook | 10/12 | $0.010 |

None of the differences is significant. The main failure mode was the agent giving up after a
built-in safety-check refusal (5 of the 6 failures), not plan drift. StateM gates blocked only 1 of
44 transitions. See `analysis/findings.md`.

**DeepSeek-V4.1-Flash replication (n = 36, only the model changed).** Vanilla 10/12, soft plan 10/12, StateM 9/12
raw. StateM is **7/12 after an integrity adjustment**: two StateM passes came from trials that downloaded the task's
data, or its hidden tests and solution, from the public Terminal-Bench repos. No difference is significant. The run
cost $0.79 in realized API spend. See `analysis/deepseek_findings.md` and `figures/cross_model_comparison.png`.

## Layout
```
research/
├── README.md                     this file
├── report/technical_report.md    full report (method, results, error analysis, limitations)
├── analysis/
│   ├── findings.md               answers to the research questions (Haiku pilot)
│   ├── deepseek_findings.md      DeepSeek-V4.1-Flash replication + integrity audit
│   ├── benchmark_feasibility.md  task selection and exclusions
│   └── supporting/tb21_meta.txt  per-task metadata dump
├── linkedin/posts.md             two LinkedIn drafts + recommended visuals
├── configs/
│   ├── experiment.json           tasks, arms, seeds, model, timeouts, limits
│   ├── providers.json            DeepSeek endpoint, model id, prices (key read from ~/.config, never stored)
│   ├── runbook_tb_generic.yaml   StateM runbook used in the StateM arm
│   ├── arms/                     prompt add-ons (common note, soft plan, StateM instructions)
│   └── environment.md            hardware / software versions
├── data/
│   ├── README.md                 dataset documentation, splits, leakage controls
│   └── fetch_tasks.sh            fetches TB 2.1 @ 12b7565 (not shipped)
├── harness/
│   ├── run_trial.py              one trial: container → agent → verifier → result.json
│   ├── run_all.py                randomized, resumable scheduler
│   ├── route_hook.py             PreToolUse hook: routes Bash into the container (fails closed)
│   ├── analyze.py                metrics, bootstrap CIs, McNemar/Wilcoxon, figures
│   ├── reparse.py                re-derives agent metrics from saved streams
│   ├── trace.py                  human-readable trajectory of one trial
│   ├── integrity_audit.py        flags benchmark-source fetches / container-boundary probes; adjusted stats
│   ├── cross_model.py            figures/cross_model_comparison.png
│   └── ds_balance.py             DeepSeek balance snapshots (realized cost)
├── scripts/
│   ├── setup_env.sh              venv + StateM @51e4ae5 + TB tasks
│   ├── build_images.sh           native arm64 task images
│   └── make_softplan.py          renders the runbook as the soft-plan text
├── experiments/statem_overhead/  CLI latency benchmark + StateM test-suite output
├── results/
│   ├── metrics.csv               one row per trial
│   ├── summary.json              aggregates, CIs, paired tests
│   ├── tables.md                 comparison tables
│   ├── denials_by_trial.json     safety vs harness denials per trial
│   ├── raw/<task>__<arm>__s<k>/  prompt, agent stream, StateM history, verifier log, ctrf
│   └── experiment_logs/          build / run / analysis logs
├── results_deepseek/             same layout as results/, DeepSeek run (+ integrity_flags.json, integrity_adjusted.md)
├── figures/                      performance, ablation, per-task, efficiency, failures, final states, cross-model
└── figures_deepseek/             the same figure set for the DeepSeek run
```

## Reproduce
Requirements: macOS or Linux, Docker, `uv`, and a logged-in Claude Code CLI. Each trial uses your
Claude quota. The full run took about 30 minutes on an M1 with 2 trials in parallel.
```bash
cd research
scripts/setup_env.sh
scripts/build_images.sh
../.venv/bin/python harness/run_all.py        # resumable; skips trials with result.json
../.venv/bin/python harness/analyze.py
```
DeepSeek run (needs `DEEPSEEK_API_KEY=...` in `~/.config/statem-eval/deepseek.env`, chmod 600):
```bash
../.venv/bin/python harness/ds_balance.py before results_deepseek/experiment_logs/balance.jsonl
../.venv/bin/python harness/run_all.py --provider deepseek --model deepseek-flash --out results_deepseek/raw --budget-usd 5
../.venv/bin/python harness/ds_balance.py after results_deepseek/experiment_logs/balance.jsonl
TB_RESULTS_DIR=results_deepseek TB_FIGURES_DIR=figures_deepseek ../.venv/bin/python harness/analyze.py
TB_RESULTS_DIR=results_deepseek ../.venv/bin/python harness/integrity_audit.py
../.venv/bin/python harness/integrity_audit.py && ../.venv/bin/python harness/cross_model.py
```
To clean up afterwards, run `docker rmi $(docker images 'tbeval/*' -q)`.

## Integrity notes
- StateM and Terminal-Bench were used unmodified, at the pinned commits.
- The runbook was written before any trial ran and was not tuned on the results.
- One pipeline-validation trial was run first and discarded.
- Test files reach the container only after the agent exits.
- All reported numbers are computed from `results/raw/` and `results_deepseek/raw/` by the scripts in `harness/`.
- Every trajectory in both runs was scanned for benchmark-source fetches (`harness/integrity_audit.py`). Flagged
  passes are reported both raw and counted as failures.
- The DeepSeek run also had one discarded pipeline-validation trial, kept outside `research/`.
