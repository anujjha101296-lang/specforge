#!/usr/bin/env python3
"""Shared Harbor verifier for SpecForge tasks.

The same file is shipped in every task's tests/ folder AND used by the local
validator, so local evidence and container grading follow one code path.

Reward rule (Innodata Track 1 participant guide):
  * any pass_to_pass (existing regression) test not passing -> 0.0
  * otherwise share of fail_to_pass (feature) tests passing  -> 1.0 when all pass
Paths default to the Harbor container layout and can be overridden for local runs.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

APP = Path(os.environ.get("SF_APP", "/app"))
TESTS = Path(os.environ.get("SF_TESTS", "/tests"))
LOGS = Path(os.environ.get("SF_LOGS", "/logs/verifier"))

LINE = re.compile(r"^(PASSED|FAILED|ERROR|XPASS|XFAIL) (.+?)(?: - .*)?$")


def restore_tests() -> list[str]:
    """Anti-tamper: put the repository's own tests back to the base commit and drop
    files the agent added under tests/ (e.g. a conftest.py that forces passes)."""
    meta = TESTS / "task_meta.json"
    if not meta.exists() or not (APP / ".git").exists():
        return []
    base = json.loads(meta.read_text())["base_commit"]
    actions = []
    for cmd in (["git", "checkout", base, "--", "tests"], ["git", "clean", "-fdqx", "--", "tests"]):
        proc = subprocess.run(cmd, cwd=APP, capture_output=True, text=True)
        actions.append(f"{' '.join(cmd)} -> {proc.returncode}")
    root_conftest = APP / "conftest.py"
    tracked = subprocess.run(["git", "ls-files", "--error-unmatch", "conftest.py"], cwd=APP,
                             capture_output=True).returncode == 0
    if root_conftest.exists() and not tracked:
        root_conftest.unlink()
        actions.append("removed untracked conftest.py")
    return actions


def run_suite() -> tuple[dict[str, str], str]:
    for feature_file in sorted(TESTS.glob("test_feature_*.py")):
        shutil.copy2(feature_file, APP / "tests" / feature_file.name)

    env = dict(os.environ)
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    env["PYTHONPATH"] = str(APP / "src") + os.pathsep + env.get("PYTHONPATH", "")
    cmd = [
        sys.executable, "-m", "pytest", "tests",
        "-p", "no:cacheprovider", "-q", "--tb=short", "-rA", "--color=no",
        "--continue-on-collection-errors",
    ]
    proc = subprocess.run(cmd, cwd=APP, env=env, capture_output=True, text=True)
    status: dict[str, str] = {}
    for line in proc.stdout.splitlines():
        match = LINE.match(line)
        if match:
            status.setdefault(match.group(2), match.group(1))
    return status, proc.stdout + proc.stderr


def main() -> int:
    LOGS.mkdir(parents=True, exist_ok=True)
    f2p = json.loads((TESTS / "fail_to_pass.json").read_text())
    p2p = json.loads((TESTS / "pass_to_pass.json").read_text())

    restored = restore_tests()
    status, log = run_suite()
    (LOGS / "pytest.log").write_text(log)

    regressions = [t for t in p2p if status.get(t) != "PASSED"]
    feature_pass = [t for t in f2p if status.get(t) == "PASSED"]

    if not status:
        reward = 0.0  # nothing ran: environment problem, never a pass
    elif regressions:
        reward = 0.0
    else:
        reward = round(len(feature_pass) / len(f2p), 4) if f2p else 0.0

    report = {
        "reward": reward,
        "fail_to_pass_total": len(f2p),
        "fail_to_pass_passed": len(feature_pass),
        "pass_to_pass_total": len(p2p),
        "pass_to_pass_failed": len(regressions),
        "failed_regressions": regressions[:50],
        "failed_features": [t for t in f2p if t not in feature_pass],
        "anti_tamper": restored,
    }
    (LOGS / "grade.json").write_text(json.dumps(report, indent=2))
    (LOGS / "reward.txt").write_text(f"{reward}\n")
    print(json.dumps({k: v for k, v in report.items() if not k.startswith("failed_")}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
