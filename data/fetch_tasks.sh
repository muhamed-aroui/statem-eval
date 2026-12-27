#!/usr/bin/env bash
# Fetch Terminal-Bench 2.1 tasks at the exact commit used in this evaluation.
set -euo pipefail
DEST="$(cd "$(dirname "$0")" && pwd)/terminal-bench-2-1"
COMMIT=12b7565679ce5006230b820666353673a133db93
if [ ! -d "$DEST/.git" ]; then git clone https://github.com/harbor-framework/terminal-bench-2-1 "$DEST"; fi
git -C "$DEST" fetch --depth 1 origin "$COMMIT" 2>/dev/null || true
git -C "$DEST" checkout -q "$COMMIT"
echo "Terminal-Bench 2.1 tasks at $COMMIT -> $DEST/tasks"
