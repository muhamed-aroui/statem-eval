# Terminal-Bench 2.1 task feasibility on Apple M1 / 8 GB

Source: shallow clones of `harbor-framework/terminal-bench-2-1` @ `12b7565`, `harbor-framework/harbor`,
and Docker Hub manifests, read on 2026-12-11. Task metadata dump: `supporting/tb21_meta.txt`.

Key facts:
- Published `alexgshaw/*` task images are amd64-only, so every image was built natively for arm64
  from `environment/Dockerfile`. Harbor equivalent: `--force-build`.
- `tests/` and `solution/` sit outside the Docker build context. Harbor uploads `tests/` only at
  verification time, after the agent run.
- `test.sh` downloads uv, Python 3.13 and pytest at verification time, so the verifier needs internet.
- Harbor (PyPI `harbor` 0.28.0) has a built-in claude-code agent that runs inside the container. We
  did not use it. There was no API key, and we routed a host-side agent through `docker exec`
  instead; see `report/technical_report.md` §3.

Ranked candidates ("Hub MB" is the compressed amd64 image size, used as a proxy). ✔ = used in this study.

| # | Task | Difficulty | Category | Base image | Hub MB | Why it fits a harness study | Used |
|---|---|---|---|---|---|---|---|
| 1 | configure-git-webserver | hard | sysadmin | ubuntu:24.04 | 72 | git+ssh+hook+server must stay up; paper Table 3 | ✔ |
| 2 | pypi-server | medium | SWE | py3.13-slim | 84 | build + serve + keep alive; paper Table 3 | ✔ |
| 3 | git-multibranch | medium | sysadmin | ubuntu | 222 | ssh + nginx HTTPS, 2 branches | |
| 4 | nginx-request-logging | medium | sysadmin | py-slim | 67 | many exact config requirements | ✔ |
| 5 | kv-store-grpc | medium | SWE | py-slim | 44 | needs aarch64 grpcio wheel (unverified) | |
| 6 | sanitize-git-repo | medium | security | py-slim | 203 | exhaustive secret scrubbing; paper Table 3 | ✔ |
| 7 | db-wal-recovery | medium | file-ops | ubuntu | 175 | destructive-op risk; paper Table 3 | ✔ |
| 8 | dna-insert | medium | science | ubuntu | 30 | declares 4 GB RAM | |
| 9 | dna-assembly | hard | science | ubuntu | 30 | many coupled constraints; 4 GB | |
| 10 | protein-assembly | hard | science | py-slim | 44 | internet during run; 4 GB | |
| 11 | git-leak-recovery | medium | SWE | ubuntu | 96 | recover, then purge history | |
| 12 | openssl-selfsigned-cert | medium | security | py-slim | 44 | checklist-style requirements | |
| 13 | cancel-async-tasks | hard | SWE | py-slim | 44 | edge cases; early-stop risk | ✔ |
| 14 | headless-terminal | medium | SWE | py-slim | 62 | interactive tmux/expect | |
| 15 | mailman | medium | sysadmin | ubuntu | 162 | multi-service, RAM-heavy | |
| 16 | filter-js-from-html | medium | security | py-slim+chromium | 378 | declares 8 GB RAM; paper Table 3 | |
| 17 | sqlite-db-truncate | medium | debugging | py-slim | 44 | quick recovery task | |
| 18 | fix-git | easy | SWE | py-slim | 156 | calibration | |

Excluded:
- **Emulated VMs:** install-windows-3.11, qemu-alpine-ssh, qemu-startup.
- **Heavy ML (≥ 8 GB):** torch-*, hf-model-inference, mteb-*, pytorch-model-*, train-fasttext, sam-cell-seg,
  caffe-cifar-10, gpt2-codegolf, rstan-to-pystan, mcmc-sampling-stan.
- **Large or long builds:** reshard-c4-data, custom-memory-heap-crash, build-pov-ray, compile-compcert,
  fix-ocaml-gc.

Lesson for a follow-up: vanilla Claude Code on Haiku solved 11/12 trials on our six tasks, so harness
effects had no headroom. A follow-up should choose tasks where the baseline sits around 20–60%,
e.g. git-multibranch, dna-assembly, mailman or headless-terminal, if the RAM budget allows.
