#!/usr/bin/env python3
"""Collect rewards from Harbor job folders: per task, every trial's verifier reward.

Infrastructure failures (no reward file) are counted separately, never as model failures.
"""
import json
import sys
from collections import defaultdict
from pathlib import Path

root = Path(sys.argv[1] if len(sys.argv) > 1 else "jobs")
per_task = defaultdict(lambda: {"rewards": [], "infra_failures": 0})
for job in sorted(p for p in root.iterdir() if p.is_dir()):
    trials = [p for p in job.rglob("*") if p.is_dir() and (p / "verifier").is_dir()]
    for trial in trials:
        reward_file = trial / "verifier" / "reward.txt"
        if reward_file.exists():
            per_task[job.name]["rewards"].append(float(reward_file.read_text().strip() or 0))
        else:
            per_task[job.name]["infra_failures"] += 1
for name, d in per_task.items():
    graded = d["rewards"]
    d["resolved"] = sum(1 for r in graded if r == 1.0)
    d["resolve_rate"] = round(d["resolved"] / len(graded), 3) if graded else None
print(json.dumps(per_task, indent=2))
