"""Command line entry point.

    python -m specforge run --repo ./click --out tasks --seed 1
    python -m specforge variants --family duration-type --seeds 1-8
"""

from __future__ import annotations

import argparse
import json
import shutil
import sys
import time
from pathlib import Path

from .blueprints import BY_FAMILY, CATALOG
from .pipeline import BASE_COMMIT, REPO_URL, Forge, log, sh


def ensure_repo(repo: Path) -> Path:
    if not (repo / ".git").exists():
        log(f"cloning {REPO_URL} -> {repo}")
        sh(["git", "clone", "-q", REPO_URL, str(repo)])
    sh(["git", "checkout", "-q", "--detach", BASE_COMMIT], cwd=repo)
    return repo


def cmd_run(args: argparse.Namespace) -> int:
    started = time.time()
    repo = ensure_repo(Path(args.repo))
    out = Path(args.out)
    evidence = Path(args.evidence)
    out.mkdir(parents=True, exist_ok=True)
    evidence.mkdir(parents=True, exist_ok=True)
    forge = Forge(repo, Path(args.work), python=args.python)

    repo_map = forge.mine()
    shutil.copy2(Path(args.work) / "repo_map.json", evidence / "repo_map.json")

    t0 = time.time()
    tasks = forge.select(args.seed, args.n, repo_map, args.families)
    forge.timings["select"] = time.time() - t0

    t0 = time.time()
    for task in tasks:
        forge.synthesize(task)
    forge.timings["synthesize"] = time.time() - t0

    t0 = time.time()
    for task in tasks:
        forge.validate(task, mutation=not args.skip_mutation)
    forge.timings["validate"] = time.time() - t0

    t0 = time.time()
    accepted = [t for t in tasks if t.evidence.get("accepted")]
    for task in accepted:
        forge.package(task, out)
        (evidence / f"{task.task_id}.validation.json").write_text(json.dumps(task.evidence, indent=2))
    rejected = [t for t in tasks if not t.evidence.get("accepted")]
    for task in rejected:
        (evidence / f"REJECTED-{task.task_id}.validation.json").write_text(json.dumps(task.evidence, indent=2))
    forge.timings["package"] = time.time() - t0

    run = forge.report(tasks, out, started, args.seed)
    (evidence / "pipeline_run.json").write_text(json.dumps(run, indent=2))
    shutil.copy2(evidence / "pipeline_run.json", out / "pipeline_run.json")
    log(f"accepted {len(accepted)}/{len(tasks)} tasks -> {out}")
    log(f"instruction cosine max={run['variation']['instruction_cosine']['max']} "
        f"patch cosine max={run['variation']['patch_cosine']['max']}")
    return 0 if len(accepted) == len(tasks) else 1


def cmd_variants(args: argparse.Namespace) -> int:
    bp = BY_FAMILY[args.family]
    lo, hi = (int(x) for x in args.seeds.split("-"))
    seen = {}
    for seed in range(lo, hi + 1):
        k = bp.knobs(seed)
        seen.setdefault(json.dumps(k, sort_keys=True), []).append(seed)
    print(json.dumps({"family": bp.family, "variant_space": bp.variant_count(),
                      "variants_by_seed": seen}, indent=2))
    return 0


def cmd_catalog(args: argparse.Namespace) -> int:
    for bp in CATALOG:
        print(f"{bp.family:22} {bp.variant_count():>2} variants  {bp.subsystem}  [{bp.interaction}]")
    return 0


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="specforge", description="Coding-task factory for pallets/click")
    sub = p.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run", help="mine, generate, validate and package tasks")
    r.add_argument("--repo", default="work/click", help="local clone (cloned if missing)")
    r.add_argument("--out", default="tasks")
    r.add_argument("--evidence", default="evidence")
    r.add_argument("--work", default="work")
    r.add_argument("--seed", type=int, default=1)
    r.add_argument("-n", type=int, default=5)
    r.add_argument("--families", nargs="*")
    r.add_argument("--python", default=sys.executable, help="interpreter with pytest installed")
    r.add_argument("--skip-mutation", action="store_true")
    r.set_defaults(fn=cmd_run)
    v = sub.add_parser("variants", help="show the knob variants a family produces per seed")
    v.add_argument("--family", required=True, choices=sorted(BY_FAMILY))
    v.add_argument("--seeds", default="1-8")
    v.set_defaults(fn=cmd_variants)
    c = sub.add_parser("catalog", help="list blueprint families")
    c.set_defaults(fn=cmd_catalog)
    args = p.parse_args(argv)
    return args.fn(args)
