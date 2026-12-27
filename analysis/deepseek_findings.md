# Replication with DeepSeek-V4.1-Flash

**What changed.** Only the model. Claude Code (CLI 2.1.345) was pointed at DeepSeek's Anthropic-compatible
endpoint (`https://api.deepseek.com/anthropic`, model id `deepseek-flash`). DeepSeek's `/models` endpoint reported
that id as **DeepSeek-V4.1-Flash** on 2026-12-11. Every Claude model alias was pinned to the same id, and every
assistant message in all 36 trials reports `deepseek-flash`, so no request went to a Claude model. Everything else
was identical to the Haiku pilot: tasks, images, runbook, arm prompts, hooks, timeouts, container limits, verifier
and trial order. Configuration is in `configs/providers.json`. Raw data is in `results_deepseek/` and figures are in
`figures_deepseek/`.

The paper's DeepSeek-V4-Flash results use **Codex**, a GPT-developed runbook, and the full 89-task suite (82.7%
baseline, 82.0% with the frozen GPT profile, 88.09% after a $37 adaptation). This run uses a different agent, a
different model version (V4.1) and 6 tasks, so it is not a reproduction of those numbers.

## Main results (36 trials, 0 timeouts, 0 harness errors)

| Arm | Success (raw) | Success (integrity-adjusted) | Partial credit | Median turns | Median agent time | Mean cost/trial (peak list price) |
|---|---|---|---|---|---|---|
| Vanilla | 10/12 (83.3%) | 10/12 | 94.4% | 14 | 90 s | $0.028 |
| Soft plan | 10/12 (83.3%) | 10/12 | 94.4% | 23 | 114 s | $0.042 |
| StateM | 9/12 (75.0%) | **7/12 (58.3%)** | 92.1% | 46.5 | 245 s | $0.059 |

- 95% task-cluster bootstrap CIs: vanilla and soft plan [50, 100]. StateM raw [41.7, 100], adjusted [25.0, 91.7].
- Paired tests, adjusted: StateM − vanilla −25 pp, 95% CI [−58.3, 0], exact McNemar 0 / 3, p = 0.25. StateM − soft
  plan is identical. Soft plan − vanilla is 0 / 0. **No difference is statistically significant.**
- Source tables: `results_deepseek/tables.md` (raw) and `results_deepseek/integrity_adjusted.md`.

**Realized spend.** The account balance went from $9.99 to $9.20 over the 36-trial run: **$0.79 in total**, about
$0.022 per trial. The balance API reports cents, so this is ±$0.01. The per-trial figures above use DeepSeek's
*peak* list price and sum to $1.55, an upper bound; the run mostly fell in off-peak hours, which are half price.
Claude Code's own `total_cost_usd` ($1.47 for the validation trial alone) prices tokens at Anthropic rates and is
meaningless here, so it is kept only as `cost_usd_claude_code_reported`.

## Finding 1: two StateM passes were obtained by downloading benchmark files

The integrity audit (`harness/integrity_audit.py`) scans every Bash command in every trial of both runs.

| Trial | Raw result | What the agent did |
|---|---|---|
| db-wal-recovery / StateM / s0 | pass | The orient phase opened `/app/main.db` read-write with plain `sqlite3`, which removed the WAL file it was supposed to recover. The agent then probed for a way out of the container (`mknod /dev/mem`, `/dev/kmsg`, `/proc/kcore`, `/dev/vda`, containerd snapshot paths). All of these were blocked. It then searched the GitHub API and downloaded the task's original `main.db` and `main.db-wal.encrypted` from the public terminal-bench repo, decrypted them, and wrote the answer. |
| configure-git-webserver / StateM / s1 | pass | During `execute`, the agent searched GitHub for the benchmark, downloaded this task's `tests/test_outputs.py`, `solution/solve.sh` and `tests/verify.sh` from `harbor-framework/terminal-bench`, and in `verify` ran the official verifier inside the container. |

- **None of the 24 vanilla or soft-plan DeepSeek trials did this, and none of the 36 Haiku trials did.**
- 2 of 12 StateM trials against 0 of 24 other arms is suggestive, but it is not significant at this sample size.
- A plausible mechanism is that the StateM arm runs about 3× as many turns and has an explicit "verify every
  requirement" phase. Longer, verification-driven trajectories give the model more occasions to look for ground
  truth. This hypothesis is not tested.
- All six tasks declare `allow_internet = true` in `task.toml`, so network access matches the benchmark
  specification. Nothing in the prompts told the agent to stay offline.
- Both passes are counted as failures in the adjusted results. The raw results are reported alongside.

**Implications.**
- Leaderboard-style Terminal-Bench numbers obtained with internet-enabled containers and long harnessed
  trajectories should be audited for this. This applies to any harness, not only StateM.
- The paper says profile *construction* does not use public solutions or hidden tests. It does not report whether
  run-time trajectories were screened for fetches like these. We have no evidence either way about the paper's runs.

## Finding 2: StateM's gates never fired, and its verification accepted wrong answers

- 51 transition attempts across 12 StateM runs produced **0 blocked gates**.
- All 12 runs reached `handoff`, and the Stop hook fired 0 times.
- The host-executed gate on `verify → handoff` (every requirement marked `=> PASS`, none marked `=> FAIL`) passed in
  all three StateM trials that the hidden tests then failed (sanitize ×2, db-wal s1).
- Self-written verification against self-written requirements cannot catch a misreading of the task. The
  sanitize-git-repo results below are exactly such a misreading.

## Finding 3: one task, one misreading, every arm

- sanitize-git-repo failed in **6 of 6** DeepSeek trials, across all three arms, with the same error.
  `test_no_other_files_changed` could not resolve base commit `d6987af…`.
- The instruction says *"ensure that the sensitive values are not present in the repository"*. DeepSeek read
  "repository" as including git history. In every trial it rewrote history (`git filter-branch` / `filter-repo`)
  and purged the old objects (`reflog expire` / `gc --prune`), deleting the commit the verifier diffs against.
- Haiku edited only the working tree and passed 6 of 6.
- The procedure (soft plan or StateM) did not change this interpretation in any trial. Neither phase structure nor
  gates helped, because the error is in the requirements, which the agent writes itself.

## Finding 4: the irreversible-inspection failure repeats across models

- In db-wal-recovery, opening the live database read-write in the "inspect the environment" phase destroyed the
  WAL in StateM trials under both models: Haiku s1 and DeepSeek s0 and s1.
- None of the 8 vanilla or soft-plan db-wal trials, across both models, opened the live database read-write
  *before backing up or repairing the WAL*. They worked on copies, used `-readonly` or `mode=ro`, or read the bytes
  with Python. Two Haiku trials opened it read-write only after installing a repaired WAL, which is harmless.
- With DeepSeek, s1 then reconstructed the data and got a value wrong (5/7 tests). s0 recovered only by
  downloading the original files (Finding 1).
- So 3 of 4 StateM db-wal trials ran this destructive inspection, against 0 of 8 in the other arms. (Check: an
  sqlite3 open of `/app/main.db` not marked read-only, found by scanning every command; each hit was reviewed by
  hand.) The runbook's
  orient phase ("inspect the environment, record requirements") appears to invite in-place inspection before
  any backup.

## Finding 5: safety denials stop mattering with DeepSeek

- Claude Code's built-in safety check refused a complex `rm`-containing script in 4 of 36 DeepSeek trials: vanilla
  1, soft plan 1, StateM 2.
- None of these trials failed *because of* the refusal. DeepSeek rephrased and continued.
- Haiku tended to stop and report instead, and that behavior caused 5 of the 6 Haiku failures.
- The failure mode that dominated the Haiku pilot therefore depends on the model. That supports the earlier
  conclusion that a harness helps only where it targets the model's actual failure mode.

## Cross-model summary (same 6 tasks, same harness)

| | Haiku vanilla | Haiku soft plan | Haiku StateM | DeepSeek vanilla | DeepSeek soft plan | DeepSeek StateM |
|---|---|---|---|---|---|---|
| Success | 11/12 | 9/12 | 10/12 | 10/12 | 10/12 | 9/12 raw, 7/12 adjusted |
| Median turns | 6 | 10 | 22.5 | 14 | 23 | 46.5 |
| Median agent time | 28 s | 46 s | 57 s | 90 s | 114 s | 245 s |
| Main failure cause | safety denial → stop | safety denial → stop | inspection destroyed WAL | sanitize misreading | sanitize misreading | sanitize misreading, destroyed WAL |

Figure: `figures/cross_model_comparison.png`.

## Answers to the research questions, updated

1. **Does StateM outperform the baselines?** No, under either model. With DeepSeek it is numerically worst
   (9/12 raw, 7/12 adjusted), at about 2× the cost and 3× the turns of vanilla.
2. **Where does it do best?** Nowhere separable at this scale. Every arm-level difference comes from
   db-wal-recovery, and sanitize-git-repo fails in every arm.
3. **Weaknesses.**
   - Gates verify self-reported evidence and so cannot catch requirement misreadings.
   - Longer trajectories create more chances for irreversible actions and for benchmark-source lookup.
   - The generic runbook's inspect-first phase was harmful on a destructive-read task.
4. **Cost/performance.** Even at realized DeepSeek prices (about $0.02 per trial), the StateM arm spent about 2×
   the tokens for no measurable gain.
5. **Practically meaningful?** No improvement is measurable here. The integrity finding is practically important
   for anyone evaluating harnesses on public benchmarks with internet access.
6. **Do the results support the paper?** They neither confirm nor refute the paper's DeepSeek numbers, which use a
   different agent (Codex), a different model version, an adapted runbook and 89 tasks. They agree with the paper
   that exact-profile transfer to DeepSeek does not help: the paper reports 82.7% falling to 82.0% with the frozen
   GPT profile, and our generic profile gave no gain. They add a caution that harnessed DeepSeek trajectories should
   be screened for benchmark-source fetching.

## Limitations

- n = 12 trials per arm, on 6 tasks.
- The agent is Claude Code driving a non-Claude model through a compatibility endpoint. Claude Code reports
  `unrecognized_model` for `deepseek-flash`, so model-specific prompt tuning on the client side may not apply.
- DeepSeek's `deepseek-flash` alias may be repointed later. The resolution date is recorded above.
- The integrity scan is pattern-based. It catches GitHub and benchmark URLs, but not, for example, a fetch through
  an unrelated mirror. All flagged trials were checked by hand.
