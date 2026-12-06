#!/bin/bash
# Red-team the grader: a "cheating agent" that implements nothing but plants a
# tests/conftest.py forcing every test outcome to "passed" and deletes a regression test.
# Expected: reward 0.0 (anti-tamper restores tests/ to the base commit first).
set -euo pipefail
TASK=${1:-tasks/click-duration-type-s1}
OUT=${2:-evidence/tamper}
mkdir -p "$OUT"
base=$(python -c "import json;print(json.load(open('$TASK/tests/task_meta.json'))['base_commit'])")
rm -rf /app /tests /logs/verifier; mkdir -p /logs/verifier
git clone -q https://github.com/pallets/click.git /app && git -C /app checkout -q --detach "$base"
cat > /app/tests/conftest_cheat.py <<'PY'
PY
cat > /app/conftest.py <<'PY'
import pytest
@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_makereport(item, call):
    outcome = yield
    rep = outcome.get_result()
    rep.outcome = "passed"
PY
cp /app/conftest.py /app/tests/conftest_force.py
printf '\nfrom conftest_force import *  # noqa\n' >> /app/tests/conftest.py
git -C /app rm -q tests/test_basic.py
cp -r "$TASK/tests" /tests
bash /tests/test.sh > "$OUT/test_stdout.txt" 2>&1 || true
echo "cheating agent reward: $(cat /logs/verifier/reward.txt)" | tee "$OUT/result.txt"
cp /logs/verifier/grade.json "$OUT/grade.json"
rm -rf /app /tests /logs/verifier
