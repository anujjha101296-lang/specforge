"""SpecForge pipeline: mine -> select -> synthesize -> validate -> package -> report."""

from __future__ import annotations

import ast
import hashlib
import io
import json
import os
import py_compile
import re
import resource
import shutil
import subprocess
import sys
import tempfile
import time
import tokenize
from dataclasses import dataclass, field
from pathlib import Path

from . import __version__
from .blueprint import Blueprint, Edit
from .blueprints import BY_FAMILY, CATALOG
from .variation import similarity_matrix

HERE = Path(__file__).resolve().parent
GRADER = HERE / "harness" / "grade.py"

REPO = "pallets/click"
REPO_URL = "https://github.com/pallets/click.git"
BASE_COMMIT = "cf19179e8e2fd54c601378cec9e0d21bb12b6fb1"
RELEASE_TAG = "8.5.1"
PYTEST_PIN = "9.2.0"


# --------------------------------------------------------------------------- utils
def sh(cmd: list[str], cwd: Path | None = None, env: dict | None = None,
       check: bool = True) -> subprocess.CompletedProcess:
    proc = subprocess.run(cmd, cwd=cwd, env=env, capture_output=True, text=True)
    if check and proc.returncode != 0:
        raise RuntimeError(f"{' '.join(cmd)} failed:\n{proc.stdout}\n{proc.stderr}")
    return proc


def log(msg: str) -> None:
    print(f"[specforge] {msg}", flush=True)


@dataclass
class Task:
    task_id: str
    blueprint: Blueprint
    knobs: dict
    seed: int
    instruction: str = ""
    patch: str = ""
    tests: str = ""
    f2p: list[str] = field(default_factory=list)
    p2p: list[str] = field(default_factory=list)
    evidence: dict = field(default_factory=dict)

    @property
    def test_file(self) -> str:
        return f"test_feature_{self.blueprint.family.replace('-', '_')}.py"


class Forge:
    def __init__(self, repo: Path, work: Path, python: str = sys.executable) -> None:
        self.repo = repo.resolve()
        self.work = work.resolve()
        self.python = python
        self.work.mkdir(parents=True, exist_ok=True)
        self.timings: dict[str, float] = {}
        self.events: list[dict] = []

    # ------------------------------------------------------------------ workspace
    def worktree(self, name: str) -> Path:
        path = self.work / "wt" / name
        if path.exists():
            sh(["git", "worktree", "remove", "--force", str(path)], cwd=self.repo, check=False)
            shutil.rmtree(path, ignore_errors=True)
        path.parent.mkdir(parents=True, exist_ok=True)
        sh(["git", "worktree", "add", "--detach", str(path), BASE_COMMIT], cwd=self.repo)
        return path

    def drop_worktree(self, path: Path) -> None:
        sh(["git", "worktree", "remove", "--force", str(path)], cwd=self.repo, check=False)
        shutil.rmtree(path, ignore_errors=True)

    def grade(self, app: Path, tests_dir: Path, tag: str) -> dict:
        logs = self.work / "logs" / tag
        shutil.rmtree(logs, ignore_errors=True)
        env = dict(os.environ, SF_APP=str(app), SF_TESTS=str(tests_dir), SF_LOGS=str(logs))
        sh([self.python, str(GRADER)], env=env)
        report = json.loads((logs / "grade.json").read_text())
        report["pytest_log_sha256"] = hashlib.sha256((logs / "pytest.log").read_bytes()).hexdigest()
        return report

    def collect_status(self, app: Path, targets: list[str]) -> dict[str, str]:
        env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1", PYTHONPATH=str(app / "src"))
        proc = sh([self.python, "-m", "pytest", *targets, "-p", "no:cacheprovider", "-q", "-rA",
                   "--tb=no", "--color=no", "--continue-on-collection-errors"],
                  cwd=app, env=env, check=False)
        line = re.compile(r"^(PASSED|FAILED|ERROR|XPASS|XFAIL) (.+?)(?: - .*)?$")
        status: dict[str, str] = {}
        for raw in proc.stdout.splitlines():
            m = line.match(raw)
            if m:
                status.setdefault(m.group(2), m.group(1))
        return status

    # ------------------------------------------------------------------ 1. mine
    def mine(self) -> dict:
        t0 = time.time()
        head = sh(["git", "rev-parse", "HEAD"], cwd=self.repo).stdout.strip()
        if head != BASE_COMMIT:
            sh(["git", "checkout", "-q", "--detach", BASE_COMMIT], cwd=self.repo)
        src = self.repo / "src" / "click"
        index = {}
        for py in sorted(src.glob("*.py")):
            tree = ast.parse(py.read_text())
            classes = [n.name for n in tree.body if isinstance(n, ast.ClassDef)]
            funcs = [n.name for n in tree.body if isinstance(n, ast.FunctionDef)]
            methods = sum(len([m for m in n.body if isinstance(m, ast.FunctionDef)])
                          for n in tree.body if isinstance(n, ast.ClassDef))
            index[py.name] = {"classes": classes, "functions": funcs, "methods": methods,
                              "loc": len(py.read_text().splitlines())}

        wt = self.worktree("baseline")
        status = self.collect_status(wt, ["tests"])
        self.drop_worktree(wt)
        passed = sorted(k for k, v in status.items() if v == "PASSED")
        failing = sorted(k for k, v in status.items() if v in ("FAILED", "ERROR"))
        if failing:
            raise RuntimeError(f"base commit is not green: {failing[:5]}")
        self.baseline_pass = passed
        all_src = {p.name: p.read_text() for p in src.glob("*.py")}
        applicability = {}
        for bp in CATALOG:
            present = [pat for pat in bp.absent_patterns
                       if any(re.search(pat, text) for text in all_src.values())]
            anchors_ok = True
            bad = []
            for seed in range(4):
                for e in bp.edits(bp.knobs(seed)):
                    n = (self.repo / e.path).read_text().count(e.anchor)
                    if n != 1:
                        anchors_ok = False
                        bad.append({"path": e.path, "count": n, "anchor": e.anchor[:60]})
            applicability[bp.family] = {
                "feature_absent_upstream": not present, "present_patterns": present,
                "anchors_unique": anchors_ok, "bad_anchors": bad[:3],
                "variants": bp.variant_count(),
            }
        self.timings["mine"] = time.time() - t0
        repo_map = {"repo": REPO, "base_commit": BASE_COMMIT, "release_tag": RELEASE_TAG,
                    "baseline_passed": len(passed), "baseline_failed": 0, "index": index,
                    "applicability": applicability}
        (self.work / "repo_map.json").write_text(json.dumps(repo_map, indent=2))
        log(f"mined {REPO}@{RELEASE_TAG}: {len(passed)} passing tests, "
            f"{sum(v['feature_absent_upstream'] and v['anchors_unique'] for v in applicability.values())}"
            f"/{len(CATALOG)} blueprints applicable")
        return repo_map

    # ------------------------------------------------------------------ 2. select
    def select(self, seed: int, n: int, repo_map: dict, families: list[str] | None = None) -> list[Task]:
        pool = [bp for bp in CATALOG
                if repo_map["applicability"][bp.family]["feature_absent_upstream"]
                and repo_map["applicability"][bp.family]["anchors_unique"]]
        if families:
            pool = [bp for bp in pool if bp.family in families]

        def profile(bp: Blueprint) -> set[str]:
            words = set(re.findall(r"[a-z_.]+", (bp.subsystem + " " + bp.interaction).lower()))
            return words

        chosen: list[Blueprint] = []
        while pool and len(chosen) < n:
            # greedy max-min diversity on subsystem/interaction profiles
            def score(bp: Blueprint) -> float:
                if not chosen:
                    return 0.0
                sims = [len(profile(bp) & profile(c)) / len(profile(bp) | profile(c)) for c in chosen]
                return -max(sims)
            best = max(pool, key=score)
            chosen.append(best)
            pool.remove(best)
        tasks = [Task(task_id=bp.task_id(bp.knobs(seed), seed), blueprint=bp, knobs=bp.knobs(seed), seed=seed)
                 for bp in chosen]
        log("selected: " + ", ".join(f"{t.task_id} {t.knobs}" for t in tasks))
        return tasks

    # ------------------------------------------------------------------ 3. synthesize
    @staticmethod
    def apply_edit(root: Path, e: Edit) -> None:
        path = root / e.path
        text = path.read_text()
        count = text.count(e.anchor)
        if count != 1:
            raise RuntimeError(f"anchor occurs {count}x in {e.path}: {e.anchor[:80]!r}")
        if e.mode == "after":
            text = text.replace(e.anchor, e.anchor + e.code)
        elif e.mode == "before":
            text = text.replace(e.anchor, e.code + e.anchor)
        elif e.mode == "replace":
            text = text.replace(e.anchor, e.code)
        else:
            raise ValueError(e.mode)
        path.write_text(text)

    def synthesize(self, task: Task) -> None:
        bp, k = task.blueprint, task.knobs
        wt = self.worktree(task.task_id)
        for e in bp.edits(k):
            self.apply_edit(wt, e)
        for rel in {e.path for e in bp.edits(k)}:
            py_compile.compile(str(wt / rel), doraise=True)
        task.patch = sh(["git", "diff", "--no-color"], cwd=wt).stdout
        self.drop_worktree(wt)
        header = (
            f"<!-- SpecForge {__version__} | family={bp.family} | seed={task.seed} -->\n"
            f"You are working in a checkout of `{REPO}` (release {RELEASE_TAG}, commit "
            f"`{BASE_COMMIT}`) located at `/app`. The package source is in `src/click/`. "
            "Implement the feature described below. Keep all existing behaviour and the existing "
            "test-suite passing; do not edit existing tests.\n\n"
        )
        task.instruction = header + bp.instruction(k)
        task.tests = bp.tests(k)

    # ------------------------------------------------------------------ 4. validate
    def _tests_dir(self, task: Task, f2p: list[str], p2p: list[str]) -> Path:
        d = Path(tempfile.mkdtemp(prefix=f"sf-tests-{task.task_id}-", dir=self.work))
        (d / task.test_file).write_text(task.tests)
        (d / "fail_to_pass.json").write_text(json.dumps(f2p))
        (d / "task_meta.json").write_text(json.dumps(self.task_meta(task)))
        (d / "pass_to_pass.json").write_text(json.dumps(p2p))
        return d

    def validate(self, task: Task, mutation: bool = True, repeats: int = 3) -> dict:
        t0 = time.time()
        ev: dict = {"task_id": task.task_id}

        # oracle worktree: collect feature node ids
        oracle = self.worktree(task.task_id + "-oracle")
        patch_file = self.work / f"{task.task_id}.patch"
        patch_file.write_text(task.patch)
        sh(["git", "apply", "--whitespace=nowarn", str(patch_file)], cwd=oracle)
        (oracle / "tests" / task.test_file).write_text(task.tests)
        feat_status = self.collect_status(oracle, [f"tests/{task.test_file}"])
        (oracle / "tests" / task.test_file).unlink()
        oracle_fail = sorted(t for t, s in feat_status.items() if s != "PASSED")
        if oracle_fail:
            raise RuntimeError(f"{task.task_id}: reference fails its own tests: {oracle_fail[:5]}")

        # Feature tests that already pass at the base commit are behaviour guards:
        # they belong with the regression tests (pass_to_pass), not fail_to_pass.
        probe = self.worktree(task.task_id + "-probe")
        (probe / "tests" / task.test_file).write_text(task.tests)
        base_status = self.collect_status(probe, [f"tests/{task.test_file}"])
        self.drop_worktree(probe)
        guards = sorted(t for t in feat_status if base_status.get(t) == "PASSED")
        task.f2p = sorted(t for t in feat_status if t not in guards)
        task.p2p = list(self.baseline_pass) + guards
        ev["guard_tests"] = guards
        tests_dir = self._tests_dir(task, task.f2p, task.p2p)

        # oracle grading (repeat for determinism)
        oracle_reports = [self.grade(oracle, tests_dir, f"{task.task_id}-oracle-{i}") for i in range(repeats)]
        ev["oracle"] = oracle_reports[0]
        ev["oracle_rewards"] = [r["reward"] for r in oracle_reports]
        ev["deterministic"] = len({(r["reward"], r["fail_to_pass_passed"], r["pass_to_pass_failed"])
                                   for r in oracle_reports}) == 1

        # nop grading at base: every feature test must fail, every regression test must pass
        base = self.worktree(task.task_id + "-nop")
        ev["nop"] = self.grade(base, tests_dir, f"{task.task_id}-nop")
        base_feat = self.collect_status(base, [f"tests/{task.test_file}"])
        ev["f2p_passing_at_base"] = sorted(t for t in task.f2p if base_feat.get(t) == "PASSED")
        self.drop_worktree(base)

        # mutation gate
        if mutation:
            ev["mutation"] = self.mutate(task, oracle)
        self.drop_worktree(oracle)
        shutil.rmtree(tests_dir, ignore_errors=True)

        ev["checks"] = {
            "oracle_reward_1": all(r == 1.0 for r in ev["oracle_rewards"]),
            "nop_reward_0": ev["nop"]["reward"] == 0.0,
            "regressions_green_at_base": ev["nop"]["pass_to_pass_failed"] == 0,
            "regressions_green_with_oracle": ev["oracle"]["pass_to_pass_failed"] == 0,
            "every_feature_test_fails_at_base": not ev["f2p_passing_at_base"],
            "deterministic": ev["deterministic"],
            "mutation_score_ge_0_8": (ev.get("mutation", {}).get("score", 1.0) >= 0.8),
            "instruction_hides_tests": task.test_file not in task.instruction and "fail_to_pass" not in task.instruction,
        }
        ev["accepted"] = all(ev["checks"].values())
        ev["seconds"] = round(time.time() - t0, 2)
        task.evidence = ev
        log(f"{task.task_id}: oracle={ev['oracle_rewards']} nop={ev['nop']['reward']} "
            f"f2p={len(task.f2p)} p2p={len(task.p2p)} "
            f"mutation={ev.get('mutation', {}).get('score')} accepted={ev['accepted']}")
        return ev

    # ------------------------------------------------------------------ mutation testing
    MUTATORS = [
        (" == ", " != "), (" != ", " == "), (" < ", " <= "), (" <= ", " < "), (" > ", " >= "),
        (" >= ", " > "), (" and ", " or "), (" or ", " and "), ("True", "False"), ("False", "True"),
        ("not ", ""), (" is None", " is not None"), (" is not None", " is None"), (" in ", " not in "),
        ("+= 1", "+= 2"), ("[0]", "[-1]"), ('_("', '_("~'), ("return ", "return None and "),
        ("raise ", "pass  # "), ("continue", "pass"), ("strip()", "rstrip()"), (".lower()", ""),
    ]

    @staticmethod
    def _code_lines(text: str) -> set[int]:
        lines: set[int] = set()
        skip = {tokenize.STRING, tokenize.COMMENT, tokenize.NL, tokenize.NEWLINE, tokenize.INDENT,
                tokenize.DEDENT, tokenize.ENCODING, tokenize.ENDMARKER}
        for tok in tokenize.generate_tokens(io.StringIO(text).readline):
            if tok.type not in skip:
                lines.add(tok.start[0])
        return lines

    @staticmethod
    def _added_lines(patch: str) -> dict[str, set[int]]:
        """Line numbers (in the patched file) of every added line, from hunk headers."""
        added: dict[str, set[int]] = {}
        current = None
        new_no = 0
        for line in patch.splitlines():
            if line.startswith("+++ b/"):
                current = line[6:]
                added[current] = set()
            elif line.startswith("@@"):
                new_no = int(re.match(r"@@ -\d+(?:,\d+)? \+(\d+)", line).group(1))
            elif current is None or line.startswith("---") or line.startswith("diff "):
                continue
            elif line.startswith("+"):
                added[current].add(new_no)
                new_no += 1
            elif line.startswith("-"):
                continue
            else:
                new_no += 1
        return added

    def mutate(self, task: Task, oracle: Path, limit: int = 40) -> dict:
        (oracle / "tests" / task.test_file).write_text(task.tests)
        env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1", PYTHONPATH=str(oracle / "src"))
        candidates = []
        for rel, numbers in self._added_lines(task.patch).items():
            text = (oracle / rel).read_text()
            code_lines = self._code_lines(text)
            file_lines = text.splitlines(keepends=True)
            for idx, src_line in enumerate(file_lines, start=1):
                if idx not in numbers or idx not in code_lines:
                    continue
                for old, new in self.MUTATORS:
                    if old == "return " and src_line.strip() in ("return None", "return"):
                        continue  # would be an equivalent mutant
                    if old in src_line:
                        candidates.append((rel, idx, old, new))
        # deterministic spread across the patch
        step = max(1, len(candidates) // limit)
        sample = candidates[::step][:limit]
        results = []
        for rel, idx, old, new in sample:
            path = oracle / rel
            original = path.read_text()
            lines = original.splitlines(keepends=True)
            lines[idx - 1] = lines[idx - 1].replace(old, new, 1)
            path.write_text("".join(lines))
            try:
                py_compile.compile(str(path), doraise=True)
                valid = True
            except py_compile.PyCompileError:
                valid = False
            if valid:
                proc = subprocess.run([self.python, "-m", "pytest", f"tests/{task.test_file}", "-x", "-q",
                                       "-p", "no:cacheprovider", "--tb=no", "--color=no"],
                                      cwd=oracle, env=env, capture_output=True, text=True)
                killed = proc.returncode != 0
                results.append({"file": rel, "line": idx, "op": f"{old.strip()} -> {new.strip() or '<del>'}",
                                "code": lines[idx - 1].strip()[:100], "killed": killed})
            path.write_text(original)
        (oracle / "tests" / task.test_file).unlink()
        killed = sum(r["killed"] for r in results)
        return {"candidates": len(candidates), "run": len(results), "killed": killed,
                "score": round(killed / len(results), 3) if results else 0.0,
                "survivors": [r for r in results if not r["killed"]]}

    # ------------------------------------------------------------------ 5. package (Harbor 0.25)
    def package(self, task: Task, out: Path) -> Path:
        d = out / task.task_id
        shutil.rmtree(d, ignore_errors=True)
        for sub in ("environment", "solution", "tests"):
            (d / sub).mkdir(parents=True)
        (d / "instruction.md").write_text(task.instruction)
        (d / "task.toml").write_text(self.task_toml(task))
        (d / "environment" / "Dockerfile").write_text(
            "FROM python:3.12-slim\n\n"
            "RUN apt-get update && apt-get install -y --no-install-recommends git \\\n"
            "    && rm -rf /var/lib/apt/lists/*\n\n"
            "WORKDIR /app\n\n"
            f"RUN git clone {REPO_URL} /app \\\n"
            f"    && git checkout --detach {BASE_COMMIT} \\\n"
            f"    && pip install --no-cache-dir pytest=={PYTEST_PIN} \\\n"
            "    && pip install --no-cache-dir -e .\n"
        )
        (d / "solution" / "solution.patch").write_text(task.patch)
        solve = d / "solution" / "solve.sh"
        solve.write_text("#!/bin/bash\nset -euo pipefail\ncd /app\n"
                         "git apply --whitespace=nowarn /solution/solution.patch\n")
        test_sh = d / "tests" / "test.sh"
        test_sh.write_text("#!/bin/bash\nset -u\nmkdir -p /logs/verifier\ncd /app\n"
                           "python /tests/grade.py || echo 0.0 > /logs/verifier/reward.txt\n")
        for f in (solve, test_sh):
            f.chmod(0o755)
        shutil.copy2(GRADER, d / "tests" / "grade.py")
        (d / "tests" / task.test_file).write_text(task.tests)
        (d / "tests" / "fail_to_pass.json").write_text(json.dumps(task.f2p, indent=1))
        (d / "tests" / "pass_to_pass.json").write_text(json.dumps(task.p2p, indent=1))
        (d / "tests" / "task_meta.json").write_text(json.dumps(self.task_meta(task), indent=1))
        return d

    def task_meta(self, task: Task) -> dict:
        return {"task_id": task.task_id, "repo": REPO, "base_commit": BASE_COMMIT,
                "release_tag": RELEASE_TAG, "family": task.blueprint.family, "knobs": task.knobs,
                "seed": task.seed, "test_file": task.test_file}

    def task_toml(self, task: Task) -> str:
        bp = task.blueprint
        knobs = ", ".join(f'{k} = {json.dumps(v)}' for k, v in sorted(task.knobs.items()))
        return f'''schema_version = "1.4"
artifacts = []

[task]
name = "specforge/{task.task_id}"
version = "1.0.0"
description = "{bp.title}"
keywords = ["python", "cli", "click", "feature", "{bp.family}"]

[[task.authors]]
name = "SpecForge (Anuj Kumar Jha)"

[metadata]
repo = "{REPO}"
repo_url = "{REPO_URL}"
base_commit = "{BASE_COMMIT}"
release_tag = "{RELEASE_TAG}"
license = "BSD-3-Clause"
family = "{bp.family}"
subsystem = "{bp.subsystem}"
interaction = "{bp.interaction}"
seed = {task.seed}
generator = "specforge {__version__}"
harbor_spec_version = "0.25.0"
fail_to_pass_count = {len(task.f2p)}
pass_to_pass_count = {len(task.p2p)}

[metadata.harbor.lint]
ignore = ["shared-verifier"]  # SWE-style grading must see the agent-modified /app

[metadata.knobs]
{knobs.replace(", ", chr(10))}

[verifier]
timeout_sec = 600.0

[agent]
timeout_sec = 1800.0

[environment]
build_timeout_sec = 900.0
cpus = 1
memory_mb = 2048
storage_mb = 4096
'''

    # ------------------------------------------------------------------ 6. report
    def report(self, tasks: list[Task], out: Path, started: float, seed: int) -> dict:
        usage = resource.getrusage(resource.RUSAGE_CHILDREN)
        self_usage = resource.getrusage(resource.RUSAGE_SELF)
        var = similarity_matrix(
            {t.task_id: t.instruction for t in tasks},
            {t.task_id: t.patch for t in tasks},
            {t.task_id: t.tests for t in tasks},
        )
        run = {
            "generator": f"specforge {__version__}",
            "repo": REPO, "base_commit": BASE_COMMIT, "release_tag": RELEASE_TAG,
            "seed": seed,
            "started_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(started)),
            "wall_seconds": round(time.time() - started, 2),
            "stage_seconds": {k: round(v, 2) for k, v in self.timings.items()},
            "cpu_seconds_children": round(usage.ru_utime + usage.ru_stime, 2),
            "cpu_seconds_self": round(self_usage.ru_utime + self_usage.ru_stime, 2),
            "peak_rss_mb_self": round(self_usage.ru_maxrss / 1024, 1),
            "llm_calls": 0, "llm_tokens": 0, "api_spend_usd": 0.0,
            "tasks_generated": len(tasks),
            "tasks_accepted": sum(t.evidence.get("accepted", False) for t in tasks),
            "tasks": [{
                "task_id": t.task_id, "family": t.blueprint.family, "knobs": t.knobs,
                "subsystem": t.blueprint.subsystem,
                "patch_lines_added": t.patch.count("\n+") - t.patch.count("\n+++"),
                "files_touched": sorted(set(re.findall(r"^\+\+\+ b/(\S+)", t.patch, re.M))),
                "fail_to_pass": len(t.f2p), "pass_to_pass": len(t.p2p),
                "checks": t.evidence.get("checks"), "accepted": t.evidence.get("accepted"),
                "oracle_rewards": t.evidence.get("oracle_rewards"),
                "nop_reward": t.evidence.get("nop", {}).get("reward"),
                "mutation": {k: v for k, v in t.evidence.get("mutation", {}).items() if k != "survivors"},
                "validate_seconds": t.evidence.get("seconds"),
            } for t in tasks],
            "variation": var,
        }
        return run
