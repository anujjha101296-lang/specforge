#!/bin/bash
# Official validation matrix from the participant guide, run with Harbor 0.25 in Docker.
#   nop    -> expected reward 0.0 (feature tests fail, regression tests pass)
#   oracle -> expected reward 1.0 (reference patch applied, everything passes)
set -euo pipefail
TASKS=${1:-tasks}
OUT=${2:-jobs/matrix}
mkdir -p "$OUT"
for task in "$TASKS"/*/; do
  id=$(basename "$task")
  for agent in nop oracle; do
    harbor run -p "$task" -a "$agent" -k 1 -o "$OUT/$id-$agent" --no-delete -y
  done
done
python3 scripts/summarize_jobs.py "$OUT"
