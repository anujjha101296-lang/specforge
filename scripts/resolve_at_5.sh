#!/bin/bash
# Difficulty: resolve@5 = successful graded attempts / 5, per task, with a benchmark model.
# Keys are read from the environment only (never written to disk):
#   ANTHROPIC_API_KEY for -a claude-code, or OPENROUTER_API_KEY with an OpenRouter-backed agent.
set -euo pipefail
TASKS=${1:-tasks}
OUT=${2:-jobs/resolve5}
AGENT=${SF_BENCH_AGENT:-claude-code}
MODEL=${SF_BENCH_MODEL:-anthropic/claude-sonnet-5-5}
mkdir -p "$OUT"
for task in "$TASKS"/*/; do
  id=$(basename "$task")
  harbor run -p "$task" -a "$AGENT" -m "$MODEL" -k 5 -o "$OUT/$id" --no-delete -y || true
done
python3 scripts/summarize_jobs.py "$OUT" | tee "$OUT/resolve_at_5.json"
