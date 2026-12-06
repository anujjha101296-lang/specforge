#!/bin/bash
# End-to-end evidence run: reported tasks (seed 1), a fresh batch (seed 2),
# a byte-for-byte reproducibility re-run of seed 1, Harbor lint, and the
# container-path contract matrix. PY must have pytest installed.
set -uo pipefail
PY=${PY:-python3}
REPO=${REPO:-work/click}
rm -rf tasks evidence runs work/wt /tmp/sf-a /tmp/sf-b /tmp/sf-c
git -C "$REPO" worktree prune 2>/dev/null || true
$PY -m specforge run --repo "$REPO" --out tasks --evidence evidence --work /tmp/sf-a --seed 1 --python "$PY" 2>&1 | tee evidence.log
mkdir -p runs evidence
mv evidence.log evidence/pipeline_seed1.log
$PY -m specforge run --repo "$REPO" --out runs/seed2/tasks --evidence runs/seed2/evidence --work /tmp/sf-b --seed 2 --python "$PY" > runs/seed2.log 2>&1
$PY -m specforge run --repo "$REPO" --out runs/seed1-rerun/tasks --evidence runs/seed1-rerun/evidence --work /tmp/sf-c --seed 1 --python "$PY" --skip-mutation > runs/seed1-rerun.log 2>&1
if diff -r -x pipeline_run.json tasks runs/seed1-rerun/tasks > evidence/reproducibility.diff; then
  echo "IDENTICAL: seed-1 re-run reproduced all task packages byte-for-byte" > evidence/reproducibility.txt
else
  echo "DIFFERENT: see reproducibility.diff" > evidence/reproducibility.txt
fi
(for t in tasks/*/; do find "$t" -type f | sort | xargs sha256sum; done) > evidence/task_sha256.txt
harbor lint tasks/*/ > evidence/harbor_lint.txt 2>&1; echo "harbor lint exit=$?" >> evidence/harbor_lint.txt
if [ "$(id -u)" = 0 ]; then PATH=$(dirname "$PY"):$PATH bash scripts/contract_check.sh tasks evidence/contract > evidence/contract.log 2>&1; fi
$PY scripts/build_site.py
echo REPRODUCE_DONE
