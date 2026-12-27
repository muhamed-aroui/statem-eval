#!/usr/bin/env bash
# Create the Python env, fetch StateM at the evaluated commit, install it (unmodified).
set -euo pipefail
R="$(cd "$(dirname "$0")/.." && pwd)"
STATEM_COMMIT=51e4ae52b552d7e7fdd4383bc7377e421ea19967
[ -d "$R/../.venv" ] || uv venv -p 3.12 "$R/../.venv"
if [ ! -d "$R/third_party/statem/.git" ]; then git clone https://github.com/henryqin1997/statem "$R/third_party/statem"; fi
git -C "$R/third_party/statem" checkout -q "$STATEM_COMMIT"
VIRTUAL_ENV="$R/../.venv" uv pip install -q -e "$R/third_party/statem" pytest pandas numpy scipy matplotlib
"$R/data/fetch_tasks.sh"
echo "env ready; statem at $STATEM_COMMIT"
