# StateM evaluation

An independent test of [StateM](https://github.com/henryqin1997/statem) (Qin et al., arXiv 2608.15089), a state-machine
harness that walks a CLI coding agent through a fixed procedure, called a *runbook*. Not affiliated with the authors.

**Question:** does StateM make the same agent solve more tasks, and if so, is it the runtime or just the written procedure?

**Answer so far:** StateM had more passes than the plain agent in the latest runs, but the samples are too small to call
it a real effect.

## How it works

Each trial runs Claude Code on one [Terminal-Bench 2.1](https://github.com/harbor-framework/terminal-bench-2-1) task in a
fresh Docker container. The task's hidden tests are copied in and run only after the agent finishes.

| Arm | What the agent gets |
|---|---|
| `vanilla` | The task only |
| `softplan` | The task + the runbook's procedure as plain text |
| `statem` | The task + the StateM runtime, with gates between steps and a hook that blocks stopping early |

There are six tasks: `configure-git-webserver`, `pypi-server`, `sanitize-git-repo`, `db-wal-recovery`,
`nginx-request-logging` and `cancel-async-tasks`. [data/README.md](data/README.md) explains why these were chosen.

## Latest results (December 2026)

Both runs use the coding-agent runbook from the paper's Appendix A (`--profile paper_appendix`).

**Claude Haiku 4.5**: the three tasks the plain agent mostly failed, 5 trials each

| Task | Vanilla | StateM |
|---|---|---|
| cancel-async-tasks | 1/5 | 3/5 |
| sanitize-git-repo | 1/5 | 1/5 |
| db-wal-recovery | 0/5 | 0/5 |
| **Total** | **2/15** | **4/15** |

StateM never blocked a step or an early stop in these trials, so any benefit either came from guidance or from the agent anticipating the gates, not from a gate correcting it, not enough evidence there. It cost 1.4 to 2.1 times as much per trial, depending on the task. There was no `softplan` arm.

**DeepSeek-V4.1-Flash**: all six tasks, 2 trials each

| | Vanilla | Soft plan | StateM |
|---|---|---|---|
| Passed | 8/12 | 10/12 (9/12 adjusted) | 11/12 |

*Adjusted* counts one pass as a failure because the agent fetched benchmark sources online. StateM vs vanilla: p = 0.25.

**Limits:** few trials and few tasks. The Haiku tasks were picked using the same vanilla trials shown above, which can make
the baseline look worse than it is.

## Repository map

| Path | Contents |
|---|---|
| [`harness/run_all.py`](harness/run_all.py) | **Start here.** Schedules trials; can resume |
| [`harness/run_trial.py`](harness/run_trial.py) | One trial: container → agent → tests → `result.json` |
| [`harness/route_hook.py`](harness/route_hook.py) | Sends the agent's Bash commands into the container |
| `harness/` (other files) | Analysis: `analyze.py` (statistics, figures), `statem_log.py` (StateM interventions), `integrity_audit.py` (cheating checks), `trace.py` (read one trial) |
| [`configs/`](configs) | Experiment settings, model providers, runbooks, and prompts for each arm (`arms/`) |
| [`scripts/`](scripts) | Environment setup and Docker image builds |
| [`data/`](data) | Task selection and download script |
| [`experiments/`](experiments/statem_overhead) | StateM command-latency benchmark |

**Latest results**
- `results_haiku45_screen/`: Haiku 4.5 vanilla (run log only)
- [`results_haiku45_statem_appendix/`](results_haiku45_statem_appendix/statem_summary.md): Haiku 4.5 StateM
- [`results_deepseek_appendix_v2/`](results_deepseek_appendix_v2/integrity_adjusted.md): DeepSeek, all arms

**Earlier runs:** the other `results*/` and `figures*/` folders, `analysis/` and `report/` cover previous runs, not the
results above. Raw trial logs (`results*/raw/`) are not in the repo because of their size.

## Reproduce

You need Docker, [`uv`](https://docs.astral.sh/uv/), and a logged-in Claude Code CLI. The original runs used an Apple M1
with 8 GB RAM ([versions](configs/environment.md)). Run everything from the repo root.

**1. Set up.** This creates `../.venv` (next to the repo), downloads StateM and the tasks at pinned commits, and builds
the images.
```bash
scripts/setup_env.sh
scripts/build_images.sh
```

**2. Run Haiku 4.5.** This uses your Claude quota, equivalent to about $6 at API prices.
```bash
TASKS="cancel-async-tasks sanitize-git-repo db-wal-recovery"
for ARM in vanilla statem; do
  TB_DETAILED_LOG=1 ../.venv/bin/python harness/run_all.py --model claude-haiku-4-5 --profile paper_appendix \
    --arms $ARM --tasks $(echo $TASKS) --seeds 0 1 2 3 4 --out results_repro_haiku_$ARM/raw --budget-usd 10
done
../.venv/bin/python harness/statem_log.py results_repro_haiku_statem --vanilla results_repro_haiku_vanilla
```
The pass table is written to `results_repro_haiku_statem/statem_summary.md`.

**3. Run DeepSeek (optional).** The original run cost $0.76. Put `DEEPSEEK_API_KEY=...` in `~/.config/statem-eval/deepseek.env` first.
```bash
../.venv/bin/python harness/run_all.py --provider deepseek --model deepseek-flash --profile paper_appendix \
  --out results_repro_deepseek/raw --budget-usd 5
export TB_RESULTS_DIR=results_repro_deepseek TB_FIGURES_DIR=figures_repro_deepseek
../.venv/bin/python harness/analyze.py          # tables.md, metrics.csv, figures
../.venv/bin/python harness/integrity_audit.py  # integrity_adjusted.md
```

Expect different pass counts: the agent is not deterministic, and there is no seed to fix (`--seeds` only numbers the
repeats). To rerun a trial, delete its folder under `raw/`.
