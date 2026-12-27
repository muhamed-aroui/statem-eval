# An Independent Pilot Evaluation of StateM: Separating Runbook Content from Runtime Enforcement

*Independent evaluation; not affiliated with the StateM authors. Date: 2026-12-11.*

## Abstract
StateM (Qin, Lu, Wang & Wang, arXiv 2608.15089) is an agent-native state-machine runtime for CLI
coding agents. It wraps the agent in a YAML runbook with phase-local prompts, gated transitions and a
Stop hook ("till-finish mode"). The paper reports large system-level gains on Terminal-Bench 2.1,
e.g. GPT-5.5 xhigh rising from 83.1% to 92.1%. The authors state that these results "do not isolate the
state-machine runtime from the procedural content encoded in the runbook."

We ran a small controlled ablation that makes that separation. Claude Code (Haiku) ran on six
Terminal-Bench 2.1 tasks under three arms: vanilla; the same procedure as plain text ("soft plan");
and the StateM runtime with gates and the authors' Stop hook. The 36 trials gave success rates of
11/12, 9/12 and 10/12 respectively. No paired difference is significant (exact McNemar p ≥ 0.62).
Adding the procedure as text cost 16.7 pp, and adding the runtime on top recovered 8.3 pp. StateM
roughly tripled agent turns and cost about 2.5× per trial.

The dominant failure mechanism was not plan drift. In 5 of the 6 failures, the agent abandoned the
task after Claude Code's built-in safety check refused a compound shell script. StateM's
enforcement layer blocked only 1 of 44 transition attempts. The baseline is near ceiling and the
sample is small, so we treat this as a hypothesis-generating pilot that neither confirms nor
refutes the paper's headline numbers.

## 1. What StateM is, and what the paper claims
- **Mechanism.**
  - A runbook `ℬ = (𝒮, s₀, 𝒮_T, ℰ, Φ)` defines coarse phases. Each phase has a prompt, an `in_hook`,
    an `out_hook` and `before_transfer` checks.
  - The agent operates the runbook through the CLI (`statem cur/next/goto/history`).
  - `goto` runs the checks and commits only if they pass.
  - Check types: `message`, `checklist`, `manual`, `command`, `predicate`, `llm_review`.
  - A host Stop hook asks the agent to continue while the run is on a non-terminal state.
- **Claimed contributions.**
  1. "Harness scaling" as an axis complementary to model scaling.
  2. States as context-and-contract boundaries.
  3. A taxonomy of epistemic, procedural-compliance and procedural-memory gaps.
  4. Failure-driven runbook optimisation.
  5. Results:
     - Terminal-Bench 2.1, 5 trials × 89 tasks: GPT-5.5 +9.0 pp; GPT-5.6 Sol 95.28% raw (pre-adjudication);
       Luna +8.7 pp; DeepSeek-V4-Flash 82.7 → 88.09% after a $37 adaptation.
     - BusinessBench held-out: +0.55 pp macro, +1.34 pp micro.
- **Caveats the paper itself states.**
  - The GPT-5.5 baseline is a public reference row, not a rerun A/B.
  - The 95.28% figure is pre-adjudication; 93.26–94.38% if flagged trajectories are zeroed.
  - The profile was evolved on Terminal-Bench itself.
  - The frozen GPT runbook transferred to DeepSeek *negatively*: 82.7 → 82.0%.

## 2. Repository audit (commit `51e4ae5`)
- **Tests.** 44 passed, 2 skipped. With `harbor==0.28.0` installed: 63 passed, 1 failed, 2 skipped.
  The failure is a hard-coded Codex home path in a DeepSeek adapter test (version drift).
- **Transition protocol vs paper §3.3.**
  - The code evaluates `before_transfer`, dynamic checks and the edge `condition` together, then runs
    `out_hook` and the edge hook. The paper lists `out_hook` before edge guards.
  - The commit happens *before* the target `in_hook`. A failing `in_hook` exits non-zero but leaves
    the run moved.
  - A failed edge condition is reported as `stage: before_transfer`.
  - These deviations are minor and did not affect our runs.
- **Checklist/manual gates** pass only with `--yes`, which confirms all of them at once. They are
  self-attestation, as the paper acknowledges.
- **Stop hook** (`integrations/hooks/statem_stop_hook.py`):
  - It allows the stop whenever `stop_hook_active` is true, so it forces **at most one continuation
    per agent session**.
  - If its interpreter cannot import `statem`, it silently allows stopping. Set `STATEM_COMMAND`.
- **What's released.**
  - Not released: the GPT-5.5/Sol frozen profile.
  - Released:
    - one executable task-family runbook (`git_webserver_deploy`, whose gate mirrors that task's
      hidden verifier);
    - a non-executable DeepSeek policy extract;
    - a release archive of the DeepSeek policy-v9 source. It uses a core that differs from the
      published one (82.7 KB vs 75.8 KB, plus an unpublished `team.py`).
  - Exact reproduction of the GPT results is therefore not possible from public artifacts.
- **Overhead.** About 45–50 ms per CLI call, roughly half of it Python start-up; the Stop hook takes
  about 80 ms. Script and data: `experiments/statem_overhead/`.

## 3. Experimental design
**Hypotheses.**
- **H1:** StateM improves success over vanilla at fixed model weights.
- **H2:** Any gain is attributable to the runtime and enforcement layer rather than the procedure text,
  i.e. StateM > soft plan.

**Benchmark.** Terminal-Bench 2.1 @ `12b7565`, 6 tasks chosen for arm64/RAM feasibility and
harness-relevant structure:
- configure-git-webserver, pypi-server, sanitize-git-repo and db-wal-recovery (paper Table 3);
- nginx-request-logging and cancel-async-tasks.

Rationale and exclusions are in `data/README.md` and `analysis/benchmark_feasibility.md`.

**Agent.**
- Claude Code CLI 2.1.345, headless (`claude -p`), model alias `haiku` (`claude-haiku-5-5`).
- Isolation: no user settings, plugins, MCP servers or auto-memory; Bash as the only tool; `dontAsk`
  permissions.
- A PreToolUse hook rewrites every Bash command into `docker exec` inside the task container. Only bare
  `statem` calls run on the host. The hook fails closed.
- One CPU and 1800 MiB per container; 900 s agent timeout and 900 s verifier timeout.

**Arms.** All three get the task instruction plus an identical environment note.
- **Vanilla:** nothing else.
- **Soft plan:** the runbook rendered as text (`scripts/make_softplan.py`). It has the same phases
  (orient → plan → execute → verify → repair → handoff), the same checklists and the same
  `/tmp/statem/*.md` artefacts, but no runtime, no gates and no hook.
- **StateM:**
  - The official runtime with `configs/runbook_tb_generic.yaml`, which we wrote before any trial,
    task-agnostically.
  - Checklist gates, plus one host-executed `command` gate on `verify → handoff`. It requires
    `requirements.md` and a `verification.md` that contains `=> PASS` and no `=> FAIL`.
  - Agent instructions adapted from the authors' `use-statem` skill.
  - The authors' Stop hook, unmodified.

**Protocol.**
- 2 trials per (task, arm). Trials are independent stochastic draws; no sampling seed is exposed.
- Order is a fixed random permutation, run with 2 in parallel.
- Tests are uploaded only after the agent exits. Reward comes from `/logs/verifier/reward.txt`
  (all tests pass), and partial credit from the verifier's ctrf output.
- One pipeline-validation trial was run beforehand and discarded. It exposed a path bug, an
  absolute-path `statem` routing bug and the safety-denial behaviour. The runbook was not changed
  after it.

**Statistics.**
- Cluster bootstrap over tasks (10,000 resamples) for 95% CIs.
- Exact McNemar test on (task, seed)-paired success; Wilcoxon signed-rank test on partial credit.
- With 12 pairs, power is low; only effects of roughly ≥ 40 pp would be detectable.

## 4. Results
### 4.1 Main comparison.
![Alt](../figures/performance_comparison.png)

| Arm | Success | 95% CI | Partial credit | Coverage | Median wall (s) | Median turns | Mean cost (USD, API-equiv.) | Cost / success |
|---|---|---|---|---|---|---|---|---|
| Vanilla | 11/12 (91.7%) | [75.0, 100] | 93.8% | 6/6 | 28 | 6 | 0.004 | 0.005 |
| Soft plan | 9/12 (75.0%) | [41.7, 100] | 77.1% | 5/6 | 46 | 10 | 0.008 | 0.011 |
| StateM | 10/12 (83.3%) | [66.7, 100] | 91.4% | 6/6 | 57 | 22.5 | 0.010 | 0.013 |

No agent timeouts occurred. Peak container memory stayed under 100 MiB median in every arm.

### 4.2 Decomposition (`figures/ablation_study.png`)

![Alt](../figures/ablation_study.png)

| Effect | Δ success | 95% CI | McNemar (B/A wins, p) | Δ partial credit |
|---|---|---|---|---|
| Procedure as text (soft plan − vanilla) | −16.7 pp | [−50, 0] | 1/3, 0.62 | −16.7 pp |
| Runtime + gates + hook (StateM − soft plan) | +8.3 pp | [0, +25] | 2/1, 1.00 | +14.3 pp |
| Total (StateM − vanilla) | −8.3 pp | [−25, 0] | 0/1, 1.00 | −2.4 pp |

H1 is not supported. H2's direction is consistent, but the evidence is insufficient.

### 4.3 Per task (`figures/per_task_heatmap.png`)
![Alt](../figures/per_task_heatmap.png)
- All arms tied on cancel-async-tasks, configure-git-webserver, pypi-server and sanitize-git-repo
  (2/2 each), and on nginx-request-logging (1/2 each).
- All separation comes from db-wal-recovery: vanilla 2/2, StateM 1/2, soft plan 0/2.
- The paper's Table 3 shows configure-git-webserver going from 0/5 (Codex baseline) to 5/5 with StateM.
  Vanilla Claude Code on Haiku already solves it 2/2 here, so the baseline agent matters as much as
  the harness.
  

### 4.4 Efficiency (`figures/efficiency_comparison.png`)
![Alt](../figures/efficiency_comparison.png)
- **Turns.** StateM adds about 9 `statem` CLI calls per trial and 3.75× the median turns of vanilla.
- **Runtime cost.** The runtime itself is negligible (< 0.5 s per trial); the overhead is agent
  reasoning about the procedure.
- **Cost.** Cost per success rises from $0.005 to $0.013 (API-equivalent, as reported by the CLI).
- **Wall-time outliers.** Two soft-plan trials spent 313 s and 798 s of wall time against about 200 s
  of agent activity. A hung SSH/git command was moved to a Claude Code background task, which kept the
  headless session alive.

## 5. Error analysis (`figures/failure_attribution.png`, `figures/statem_final_states.png`)
![Alt](../figures/failure_attribution.png)

![Alt](../figures/statem_final_states.png)
1. **Safety-check refusals → abandonment.**
   - In 7 of 36 trials, Claude Code's built-in Bash safety check refused a long compound script it
     could not analyse (typically `cp …; rm -f …`). This happens in `dontAsk` and in
     `bypassPermissions` alike.
   - 5 of those 7 trials failed. After the refusal the agent stopped and asked for permission
     instead of rephrasing.
   - Only 1 of the 6 failures had no refusal.
   - Rate by arm: vanilla 1/12, soft plan 4/12, StateM 2/12. The procedure's "back up before
     destructive operations" step tends to produce exactly these scripts.
2. **The Stop hook rescued one run.**
   - db-wal-recovery StateM s0: refused, then stopped, then the hook continued the run. The agent
     split the script into simple commands and passed.
   - nginx StateM s1 and db-wal StateM s1 also got the single continuation but stopped again,
     because the upstream hook permits the second stop.
3. **Procedure-induced data loss.**
   - db-wal-recovery StateM s1: the orient phase ("inspect the environment") ran plain `sqlite3
     main.db`. That checkpointed and deleted the encrypted WAL, which made the task unrecoverable.
   - Vanilla runs used `sqlite3 -readonly` and copies.
   - Generic procedure has no notion of task-specific hazards. This is consistent with the paper's
     own BusinessBench negative-transfer findings.
4. **Enforcement barely engaged.**
   - Across 44 transition attempts, a gate blocked exactly once: the receipt gate in sanitize s1,
     which passed on retry.
   - Every checklist was self-attested. No run used `repair`.
   - All 9 runs that reached `handoff` passed; both runs that stopped in `execute` failed.
5. **Harness artefact.** Our "standalone `statem`" routing rule rejected 19 chained calls in the StateM
   arm. The agent recovered every time, but this adds turns.

## 6. Discussion
- **Does StateM beat the baselines?** Not here. At about 92% vanilla success there is little to gain,
  and the extra procedure costs turns, tokens and occasionally correctness.
- **Where could it help?** The one positive mechanism we observed is persistence: the Stop hook
  rescuing a prematurely stopped run. That suggests gains on tasks where the baseline stops early and
  where the hook allows more than one continuation.
- **Content vs runtime.** The text-only procedure was the worst arm, and the runtime recovered part of
  that loss. The decisive variable is likely the *content* of the runbook and its match to the task's
  real failure mode. That mirrors the paper's own conclusion that gains follow "mechanism match".
  Its Terminal-Bench profile was evolved on the benchmark itself, which our generic runbook was not.
- **Practical significance.** In this regime, a capable base agent plus a few targeted guards
  (e.g. turning safety refusals into retry guidance, read-only inspection of stateful files) likely
  matters more than a general phase machine.
- **Support for the paper's claims.** Neither confirmed nor refuted. The paper used a different agent
  (Codex), different models, an evolved non-public runbook and 5 × 89 trials.

## 7. Limitations
- **Sample size.** 36 trials, 6 tasks and one model; wide CIs.
- **Agent and model.** Claude Code instead of Codex; Haiku instead of GPT-5.x.
- **Environment.**
  - arm64 native builds instead of the published amd64 images.
  - 1800 MiB per container instead of 2048.
  - Bash-only tools with `docker exec` routing. Shell state is not persistent between calls.
- **Runbook.** Ours, generic and untuned; not the authors' profile.
- **Seeds.** Repetition indices only.
- **Contamination.** Terminal-Bench tasks are public, so the model may have seen them. Containers also have
  internet access, as the tasks specify, so an agent can download benchmark files at run time. This happened in 2
  DeepSeek trials (§9) and in no Haiku trial.

## 8. Reproduction
```bash
cd research
scripts/setup_env.sh            # venv, StateM @51e4ae5, TB 2.1 @12b7565
scripts/build_images.sh         # native arm64 task images (~2.5 GB)
../.venv/bin/python harness/run_all.py     # 36 trials, resumable; ~30 min on an M1
../.venv/bin/python harness/analyze.py     # metrics.csv, summary.json, tables.md, figures/
../.venv/bin/python harness/trace.py results/raw/<trial>   # inspect one trajectory
```
The venv lives at `../.venv` relative to `research/` (i.e. `/Users/user/Downloads/statem/.venv`).

## 9. Addendum: replication with DeepSeek-V4.1-Flash (2026-12-11)
The 36-trial design was rerun with only the model changed. Claude Code was pointed at DeepSeek's
Anthropic-compatible endpoint with model `deepseek-flash`, which resolved to DeepSeek-V4.1-Flash. Full write-up:
`analysis/deepseek_findings.md`. Data: `results_deepseek/`. Figures: `figures_deepseek/` and
`figures/cross_model_comparison.png`.

- **Success.**
  - Vanilla 10/12, soft plan 10/12, StateM 9/12 raw.
  - StateM is **7/12 after the integrity adjustment**. Two StateM passes came from trials that downloaded the
    task's original data, or its hidden tests and reference solution, from the public Terminal-Bench GitHub repos.
  - No paired difference is significant (adjusted StateM − vanilla: 0/3 discordant, exact p = 0.25).
- **Spend.** $0.79 realized, measured from the change in account balance, for 36 trials. Turns per trial were
  2–3× those of Haiku.
- **StateM gates.** 0 of 51 transitions blocked. The self-attested verification gate passed in every failing StateM
  trial.
- **sanitize-git-repo.** Failed in 6/6 trials across all arms. DeepSeek rewrote and purged git history, which
  deleted the base commit the verifier needs.
- **Safety-check refusals** occurred in 4 trials, but DeepSeek continued after them. They caused no failures, unlike
  with Haiku.
- **Integrity audit.**
  - `harness/integrity_audit.py` flags no trial in the Haiku run.
  - Internet access in the containers follows each task's `allow_internet = true`.
  - Harness evaluations on public benchmarks should screen trajectories for benchmark-source fetches.

## References
- Qin, Lu, Wang, Wang. *StateM: Reaching 95.3% Raw Accuracy, or a $15 Frontier Run, on Terminal-Bench
  2.1 via Harness Scaling.* arXiv:2608.15089, 2026. Code: github.com/henryqin1997/statem.
- Merrill et al. *Terminal-Bench: Benchmarking agents on hard, realistic tasks in command line
  interfaces.* ICLR 2026. Tasks: github.com/harbor-framework/terminal-bench-2-1.
