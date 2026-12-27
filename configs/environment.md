# Environment record (2026-12-11T16:47Z)

- Hardware: Apple M1, 8 cores, 8 GB RAM, no CUDA GPU
- OS: macOS 15.8 (Darwin 24.6.0)
- Docker: server 29.9.2 (arm64), VM memory 3916 MiB, 8 vCPU
- Claude Code CLI: 2.1.345 (Claude Code)
- Agent model alias: haiku (resolved model id reported by CLI: claude-haiku-5-5)
- Python (harness): Python 3.12.9
- StateM: henryqin1997/statem @ 51e4ae52b552d7e7fdd4383bc7377e421ea19967 (unmodified)
- Terminal-Bench 2.1: harbor-framework/terminal-bench-2-1 @ 12b7565679ce5006230b820666353673a133db93
- Python packages: numpy 2.5.5, scipy 1.18.1, pandas 3.1.2, matplotlib 3.11.2

## Task images (built natively, linux/arm64)
- tbeval/nginx-request-logging: 272MB (738f010a7036)
- tbeval/db-wal-recovery: 754MB (54884e275fd2)
- tbeval/sanitize-git-repo: 608MB (c916bad297d2)
- tbeval/cancel-async-tasks: 206MB (8fd1e77261ce)
- tbeval/pypi-server: 356MB (2aeac34635ad)
- tbeval/configure-git-webserver: 266MB (906e13b43abb)

## DeepSeek replication (2026-12-11)
- Agent: same Claude Code CLI 2.1.345, auto-updater disabled. Requests went to `https://api.deepseek.com/anthropic`
  through `ANTHROPIC_BASE_URL` and `ANTHROPIC_AUTH_TOKEN`. Every model alias was pinned to `deepseek-flash`.
- Model: `deepseek-flash`, reported by `GET https://api.deepseek.com/models` as "DeepSeek-V4.1-Flash"
  (1,048,576-token context, default effort "high"). All 36 trials' assistant messages report `deepseek-flash`.
- Prices (https://api-docs.deepseek.com/quick_start/pricing/, read 2026-12-11), USD per 1M tokens:
  - Cache-miss input: $0.30 peak, $0.15 off-peak.
  - Cache-hit input: $0.006 peak, $0.003 off-peak.
  - Output: $1.20 peak, $0.60 off-peak.
- Realized spend: $0.79 for 36 trials, from the balance change $9.99 → $9.20. The validation trial and smoke test
  before it cost about $0.01.
- Images were rebuilt with `scripts/build_images.sh` (same Dockerfiles and commit) and removed after the run.
- Run window: 2026-12-11 19:51 to 20:59 EST, 2 trials in parallel.
