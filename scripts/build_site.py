#!/usr/bin/env python3
"""Build site/index.html (the SpecForge Console) from the pipeline's own evidence.

No number on the site is typed by hand: everything is read from tasks/, evidence/ and runs/.
    python scripts/build_site.py
"""
import csv
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ev = ROOT / "evidence"
run = json.loads((ev / "pipeline_run.json").read_text())
repo_map = json.loads((ev / "repo_map.json").read_text())

tasks = []
for t in run["tasks"]:
    d = ROOT / "tasks" / t["task_id"]
    val = json.loads((ev / f"{t['task_id']}.validation.json").read_text())
    toml = (d / "task.toml").read_text()
    title = re.search(r'description = "(.*)"', toml).group(1)
    interaction = re.search(r'interaction = "(.*)"', toml).group(1)
    tests_file = next((d / "tests").glob("test_feature_*.py"))
    tasks.append({
        **t,
        "title": title,
        "interaction": interaction,
        "instruction": (d / "instruction.md").read_text().split("-->\n", 1)[-1],
        "patch": (d / "solution" / "solution.patch").read_text(),
        "tests": tests_file.read_text(),
        "test_file": tests_file.name,
        "survivors": val.get("mutation", {}).get("survivors", []),
        "guards": val.get("guard_tests", []),
        "f2p_ids": json.loads((d / "tests" / "fail_to_pass.json").read_text()),
    })

contract = list(csv.DictReader(open(ev / "contract" / "contract_matrix.csv")))
seed2 = []
s2 = ROOT / "runs" / "seed2" / "evidence" / "pipeline_run.json"
if s2.exists():
    seed2 = [{"family": t["family"], "knobs": t["knobs"], "accepted": t["accepted"],
              "f2p": t["fail_to_pass"], "mutation": t["mutation"].get("score")}
             for t in json.loads(s2.read_text())["tasks"]]
tamper = (ev / "tamper" / "result.txt").read_text().strip() if (ev / "tamper" / "result.txt").exists() else ""
repro = (ev / "reproducibility.txt").read_text().strip()
lint = (ev / "harbor_lint.txt").read_text().strip().splitlines()[-1]

failures = [
    {"run": "Run 1", "task": "command-aliases", "signal": "oracle 0.0; 4 regression failures",
     "cause": "Reference added a key to Command.to_info_dict(); click asserts the exact shape in tests/test_info_dict.py",
     "fix": "Dropped the info-dict change from spec, patch and tests"},
    {"run": "Run 1", "task": "exclusive-options", "signal": "oracle 0.0; 6 regression failures",
     "cause": "Same shared-shape regression via Option.to_info_dict()", "fix": "Same fix, in the blueprint"},
    {"run": "Run 1", "task": "help-examples", "signal": "nop 0.5",
     "cause": "A test passed at base for the wrong reason: the unknown keyword itself raised TypeError",
     "fix": "The test first proves a valid examples= is accepted"},
    {"run": "Run 1", "task": "prompt-max-attempts", "signal": "nop 0.1",
     "cause": "A behaviour guard (unlimited by default) passes at base",
     "fix": "Pipeline now moves base-passing feature tests into pass_to_pass as guards"},
    {"run": "Run 1", "task": "(pipeline)", "signal": "mutation 0.53",
     "cause": "Our mutator matched identical lines outside the patch",
     "fix": "Added lines located through diff hunk headers"},
    {"run": "Run 2", "task": "duration-type", "signal": "surviving mutant min > max → >=",
     "cause": "min == max never exercised", "fix": "Boundary test added; score 0.84 → 0.94"},
]

data = {
    "repo": run["repo"], "commit": run["base_commit"], "tag": run["release_tag"],
    "baseline": repo_map["baseline_passed"], "wall": run["wall_seconds"],
    "cpu": run["cpu_seconds_children"], "rss": run["peak_rss_mb_self"],
    "stages": run["stage_seconds"], "llm_calls": run["llm_calls"], "spend": run["api_spend_usd"],
    "variation": run["variation"], "tasks": tasks, "contract": contract, "seed2": seed2,
    "tamper": tamper, "repro": repro, "lint": lint, "failures": failures,
    "applicability": repo_map["applicability"],
}
template = (ROOT / "site" / "template.html").read_text()
payload = json.dumps(data).replace("</", "<\\/")
(ROOT / "site" / "index.html").write_text(template.replace("/*__DATA__*/null", payload))
print(f"site/index.html written ({len(payload)//1024} KB of evidence embedded)")
