#!/usr/bin/env bash
# Build task images natively (arm64) from each task's environment/Dockerfile.
set -uo pipefail
HERE="$(cd "$(dirname "$0")/.." && pwd)"
TASKS="${TASKS:-$(python3 -c "import json;print(' '.join(json.load(open('$HERE/configs/experiment.json'))['tasks']))")}"
for t in $TASKS; do
  echo "=== building tbeval/$t"; start=$(date +%s)
  docker build -q -t "tbeval/$t:latest" "$HERE/data/terminal-bench-2-1/tasks/$t/environment" && echo "ok $t $(( $(date +%s)-start ))s" || echo "FAILED $t"
done
docker images 'tbeval/*' --format '{{.Repository}} {{.Size}}'
