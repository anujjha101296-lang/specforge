#!/bin/bash
# Execute each Harbor package's OWN scripts at the exact container paths
# (/app, /tests, /solution, /logs/verifier) -- the same contract `harbor run`
# uses -- for the nop agent (repo untouched) and the oracle agent (solve.sh).
# Needs: git, a python with pytest on PATH as `python`. Run as root (writes /app ...).
set -euo pipefail
TASKS=${1:-tasks}
OUT=${2:-evidence/contract}
REPO_URL=https://github.com/pallets/click.git
mkdir -p "$OUT"
SRC=$(mktemp -d)/click
git clone -q "$REPO_URL" "$SRC"
echo "task,agent,reward" > "$OUT/contract_matrix.csv"
for task in "$TASKS"/*/; do
  id=$(basename "$task")
  base=$(python -c "import json;print(json.load(open('$task/tests/task_meta.json'))['base_commit'])")
  for agent in nop oracle; do
    rm -rf /app /tests /solution /logs/verifier
    git clone -q "$SRC" /app && git -C /app checkout -q --detach "$base"
    mkdir -p /logs/verifier
    if [ "$agent" = oracle ]; then cp -r "$task/solution" /solution && bash /solution/solve.sh; fi
    cp -r "$task/tests" /tests
    bash /tests/test.sh > "$OUT/$id.$agent.test_stdout.txt" 2>&1 || true
    reward=$(cat /logs/verifier/reward.txt)
    cp /logs/verifier/grade.json "$OUT/$id.$agent.grade.json"
    echo "$id,$agent,$reward" | tee -a "$OUT/contract_matrix.csv"
  done
done
rm -rf /app /tests /solution /logs/verifier
