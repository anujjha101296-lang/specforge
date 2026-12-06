# SpecForge: a coding-task factory for `pallets/click`

**Innodata AI Hackathon 2026, Track 1 (Coding Task Factory)** by Anuj Kumar Jha (solo)

SpecForge reads a pinned commit of `pallets/click` and **automatically produces Harbor 0.25 feature-development task packages**. Each package has a self-contained spec, a reference patch, hidden feature tests, the full regression selection and a Dockerised environment. A task is emitted only after an automatic validation gate proves four things:

- it is **fair**: the reference scores 1.0 and the untouched repo scores 0.0;
- it is **regression-protected**: all 2,434 existing tests stay green;
- it is **discriminating**: the feature tests kill ≥ 80 % of deliberately broken references;
- it is **reproducible**: the same seed gives a byte-identical package.

```
repo@commit ──► MINE ──► SELECT ──► SYNTHESIZE ──► VALIDATE ──────────────► PACKAGE ──► REPORT
               AST index   diversity   anchored edits   nop=0 / oracle=1 ×3      Harbor 0.25   pipeline_run.json
               green base  over        → git diff       P2P=all 2,434 tests      dirs          variation audit
               anchors 1×  subsystems  spec + tests     mutation ≥ 0.8           lint-clean    resource usage
               not upstream            from 1 knob set  determinism, leak check
```

## Problem statement

Benchmarks for AI coding systems need a steady supply of new, realistic feature tasks. Each task must be clearly specified, actually solvable, reliably graded, and new: not memorised from upstream history. Writing them by hand is slow, and the hand-written ones drift. The spec says one thing, the tests check another, and the reference passes for the wrong reason.

SpecForge treats a task as **one parametric object**. The spec, the reference implementation and the tests are all rendered from the **same knob values**, so they cannot drift apart. Every emitted package has passed the validation matrix from the participant guide, plus mutation testing.

## Reported folders

| What | Path |
|---|---|
| **5 submitted task packages** (Harbor 0.25, base commit `cf19179e8e2fd54c601378cec9e0d21bb12b6fb1` = click 8.5.1) | `tasks/` |
| Per-task validation evidence (oracle ×3, nop, F2P/P2P, mutation survivors) | `evidence/*.validation.json` |
| Auditable run record (stage timings, CPU, peak RSS, model spend, variation matrix) | `evidence/pipeline_run.json` (copy in `tasks/`) |
| Container-path contract matrix (each package's own `solve.sh`/`test.sh` at `/app`,`/tests`,`/solution`,`/logs/verifier`) | `evidence/contract/contract_matrix.csv` |
| `harbor lint` output | `evidence/harbor_lint.txt` |
| Reproducibility proof (seed 1 re-run, `diff -r`) + package hashes | `evidence/reproducibility.txt`, `evidence/task_sha256.txt` |
| Fresh batch from a different seed (same families, different knobs) | `runs/seed2/` |
| Repository map (AST index, baseline, applicability of every blueprint) | `evidence/repo_map.json` |
| Failure log: what the gate rejected during development and how it was fixed | `docs/FAILURE_LOG.md` |
| **SpecForge Console**: interactive 3D site built from the evidence (task explorer with spec/diff/tests, grading matrix, mutation, variation heatmap, gate log, seed comparison) | `site/index.html` (rebuild: `python scripts/build_site.py`) |
| The engineering prompt this submission was built against (rubric → targets) | `docs/MASTER_PROMPT.md` |

## Final results

| Task | Knobs (seed 1) | Files touched | +lines | F2P | P2P | nop | oracle (×3) | mutation killed/run | accepted |
|---|---|---|---|---|---|---|---|---|---|
| `click-command-aliases-s1` | style=parens | core.py | 69 | 13 | 2434 | 0.0 | 1.0 / 1.0 / 1.0 | 24/24 = **1.0** | ✅ |
| `click-duration-type-s1` | bound_wording=below-above, units=ms-to-d | __init__.py, types.py | 112 | 30 | 2434 | 0.0 | 1.0 / 1.0 / 1.0 | 32/34 = **0.941** | ✅ |
| `click-exclusive-options-s1` | envvar_counts=False | core.py | 55 | 14 | 2434 | 0.0 | 1.0 / 1.0 / 1.0 | 10/12 = **0.833** | ✅ |
| `click-help-examples-s1` | variant=angle | core.py | 36 | 11 | 2435 | 0.0 | 1.0 / 1.0 / 1.0 | 6/6 = **1.0** | ✅ |
| `click-prompt-max-attempts-s1` | count_mismatch=True | core.py, termui.py | 27 | 9 | 2435 | 0.0 | 1.0 / 1.0 / 1.0 | 12/12 = **1.0** | ✅ |

- Container-path contract matrix (`evidence/contract/contract_matrix.csv`): **10/10** as expected (nop 0.0, oracle 1.0 for all 5).
- `harbor lint`: **clean** on all 5 (`evidence/harbor_lint.txt`).
- Reproducibility: re-running seed 1 reproduced every package **byte-for-byte** (`evidence/reproducibility.txt`, hashes in `evidence/task_sha256.txt`).
- Red-team (`scripts/tamper_check.sh`): an agent that implements nothing but plants a pass-forcing `conftest.py` and deletes `tests/test_basic.py` scores **0.0** (`evidence/tamper/`).
- Seed 2 (`runs/seed2/`): **5/5 accepted** with different knobs in 4 of 5 families.
- Full run: 142.29 s wall, 140.11 CPU-s, peak RSS 34.6 MB, **0 LLM calls, $0.00**; validation is 97 % of the time.

**Variation.** We computed pairwise TF-IDF cosine similarity across the 5 tasks. The highest score is **instructions 0.324** and **patches 0.203**, where 1.0 means identical. Every task is a different user-facing behaviour in a different click subsystem:

| Task | Subsystem | What the model has to get right |
|---|---|---|
| `click-duration-type-s1` | `types.py` (new `ParamType`) | A small grammar (ordered unit segments, decimals, case/whitespace), inclusive bounds, exact error text, timedelta pass-through for defaults, export from `click` |
| `click-exclusive-options-s1` | `core.py` `Option` + `Command.parse_args` | A cross-parameter rule driven by `ParameterSource`: defaults, `default_map` and env vars do **not** count; deterministic first-conflict reporting; arguments shown by `human_readable_name`; skipped during completion |
| `click-command-aliases-s1` | `core.py` `Group` dispatch + help | Alias resolution while `ctx.info_name` stays canonical; atomic conflict detection; re-registration semantics; help labels that keep column alignment |
| `click-help-examples-s1` | `core.py` help rendering + `formatting.py` | A new help section in the right place, before the epilog and after `Commands:`; `{prog}` → `ctx.command_path`; strict input validation; byte-exact golden help |
| `click-prompt-max-attempts-s1` | `termui.py` prompt loop + `Option.prompt_for_value` | Stateful counting across the conversion / confirmation loop, where empty input does not count; abort semantics; stderr routing; wiring through `Option(prompt_max_attempts=)` |

## How the pipeline works

1. **Mine** (`specforge/pipeline.py: Forge.mine`)
   - Checks out the base commit.
   - Builds an AST index of `src/click` and runs the whole suite. The base must be fully green, and the passing node ids become the regression set.
   - Proves, for every blueprint and several seeds, that every edit anchor occurs **exactly once**.
   - Proves that the feature does **not** already exist upstream: the absence patterns must not match. This rule is what dropped "did-you-mean for unknown commands" during design, because click 8.5 already has it.
2. **Select**: picks applicable blueprints by greedy max-min diversity over their subsystem/interaction profiles. The seed then fixes each blueprint's knobs.
3. **Synthesize**
   - Applies the anchored edits in a fresh `git worktree`, byte-compiles every touched file, and takes `git diff` as the reference patch.
   - Renders `instruction.md` and the feature tests from the **same knob dict**. Example: `envvar_counts=False` changes the spec sentence, the `ParameterSource` set in the reference, and the expected exit code in the env-var test, all together.
4. **Validate**
   - **Oracle:** applies the patch and grades with the shipped `grade.py`, three times. All three runs must give 1.0, identically.
   - **Nop:** grades the untouched base, which must give 0.0.
   - **F2P/P2P split:** every F2P test must fail at base. Feature tests that already pass at base are behaviour *guards*; they are moved into `pass_to_pass` instead of inflating F2P.
   - **Regression protection:** P2P is the **entire** existing suite (2,434 tests) plus the guards.
   - **Mutation:** an operator set (comparison flips, boolean ops, `is None`, `in`, return/raise/continue removal, index, message-string corruption, `.lower()`/`strip()`) runs only on the *added code lines*. Lines are located through the diff hunk headers; docstrings, comments and known-equivalent mutants are skipped. Score ≥ 0.8 is required, and survivors are recorded for review.
   - **Leak check:** the instruction may not mention test files or F2P ids.
5. **Package**: writes the Harbor 0.25 layout shown below.
   ```
   instruction.md                 # the only thing the solver sees
   task.toml                      # schema 1.4, base_commit, release tag, license, family, knobs, seed, counts
   environment/Dockerfile         # python:3.12-slim, clones click, checks out the 40-char base commit, pytest==9.2.0, pip -e .
   solution/solution.patch, solve.sh
   tests/test.sh, grade.py, test_feature_<family>.py, fail_to_pass.json, pass_to_pass.json, task_meta.json
   ```
6. **Report**: writes `pipeline_run.json`, which includes the variation audit, per-stage timings, CPU, peak RSS, and the LLM call/token/spend counters (all 0).

**Grading** (`tests/grade.py`, the same file the local validator runs):
1. **Anti-tamper first:** restores `tests/` to the base commit and removes untracked files there and an untracked root `conftest.py`. An agent cannot edit or neutralise the regression suite.
2. Copies in the hidden feature tests and runs the full suite once with `-rA`.
3. Computes the reward:
   - **0.0** if any P2P test is not `PASSED`;
   - otherwise **F2P passed / F2P total**, which is 1.0 when all pass;
   - **0.0** if nothing ran.
4. Writes `/logs/verifier/reward.txt` plus `grade.json` on every path.

**Fresh tasks on demand.** `python -m specforge variants --family exclusive-options --seeds 1-8` shows the knob variants each seed produces. `python -m specforge run --seed N` builds, checks and packages a fresh batch end to end. `runs/seed2/` is one such batch, and four of its five tasks differ in behaviour from the seed-1 tasks.

## Hand check

I read each of the 5 packages in full: instruction, reference patch, tests, F2P and P2P lists.

- [x] **Duration:** the spec defines every accepted and rejected form the tests use (ordering, decimals, bare numbers, bounds wording). The `min == max` case was added after mutation testing showed it untested.
- [x] **Exclusive options:** the spec fixes ambiguous points that tests rely on: which sources count as explicit, the order of reporting, how an argument is labelled, and when `TypeError` fires (at parse time, even if the option is absent). The two surviving mutants are equivalent (see Key findings).
- [x] **Aliases:** the spec states that `ctx.info_name` stays canonical and that conflicts are atomic. The help-label format is defined by the knob and tested with column alignment, not exact widths.
- [x] **Examples:** the golden help test is byte-exact. The spec tells the solver to use the formatter's section and definition-list helpers "exactly like `Options:`", which is the only way to reproduce the layout.
- [x] **Prompt attempts:** the spec defines what counts as an attempt (empty input does not, confirmation mismatch per knob), the message, the stream (`err=`) and the abort behaviour that the tests check.

## Run in Docker

```bash
docker build -t specforge .
# generate + validate + package the 5 tasks (clones pallets/click itself; no API key needed)
docker run --rm -v "$PWD/out:/out" specforge
# a fresh batch with different knobs
docker run --rm -v "$PWD/out:/out" specforge run --seed 2 --repo /specforge/work/click --out /out/seed2 --evidence /out/seed2-evidence --work /specforge/work
```

Official Harbor validation matrix (Docker + `harbor==0.25.*` on PATH):

```bash
harbor run -p tasks/click-duration-type-s1 -a nop    -k 1 -o jobs/nop    --no-delete -y   # expect 0.0
harbor run -p tasks/click-duration-type-s1 -a oracle -k 1 -o jobs/oracle --no-delete -y   # expect 1.0
bash scripts/harbor_matrix.sh tasks           # all 5 tasks × {nop, oracle}, summarised
bash scripts/resolve_at_5.sh tasks            # difficulty: resolve@5 with a benchmark model (needs an API key in env)
```

Local, without Docker (Python 3.12+ and git):

```bash
python -m venv .venv && .venv/bin/pip install -r requirements.txt
git clone https://github.com/pallets/click.git work/click && .venv/bin/pip install -e work/click
.venv/bin/python -m specforge run --repo work/click --python .venv/bin/python
PY=.venv/bin/python bash scripts/reproduce_all.sh   # full evidence set incl. reproducibility + lint (+ contract check as root)
```

## Key findings

- **The gate pays for itself.** In the first end-to-end run it **rejected 4 of 5 tasks**. Three reference patches added keys to `to_info_dict()`, which broke click's exact-match `tests/test_info_dict.py` (oracle 0.0). Two feature tests passed at base for the wrong reason: `Command(examples=[42])` raised `TypeError` because the keyword did not exist yet. One exhaustion-message assertion was too weak to catch a corrupted message. Every fix was made in the blueprint, not in an output, and the run regenerated cleanly. See `docs/FAILURE_LOG.md`.
- **Mutation testing found test gaps that the nop/oracle matrix cannot see.** The examples include the `min == max` boundary, `opts[0]` vs `opts[-1]` when the *other* option has two flags, and an exclusive option that is declared but not given. It also found a bug in our own mutator: it matched identical lines *outside* the patch. Fixing that by mapping the diff hunk headers is why exclusive-options rose from 0.53 to 0.83.
- **Equivalent mutants are recorded, not hidden.** The exclusive-options survivors are `if not names or …` → `and` and `continue` → `pass` on the empty-names guard. Neither changes observable behaviour, because the following loops are no-ops for an empty tuple.
- **Hard but fair comes from cross-cutting behaviour, not obscurity.** Every task needs coordinated edits in 1–2 modules and reading click's internals: `ParameterSource`, `resolve_command`, `HelpFormatter.write_dl`, and the prompt loop. The spec still pins every observable that a test checks.

## Reused components

- `pallets/click` 8.5.1 (BSD-3-Clause), the task substrate.
- Harbor 0.25: task format, `harbor lint`, and the `nop`/`oracle` agents.
- The `pytest` `-rA` summary format for per-test status.
- Format reference: I read public Track 1 packages (for example `Aditya5-cloud/innodata-coding-task-factory`) to confirm the Harbor 0.25 `task.toml` and `test.sh` conventions. **No code was copied.** SpecForge's pipeline, blueprints, grader, mutation engine and variation audit were written for this submission.
- **Tools and models declared:** the pipeline makes **no LLM calls** (generation is deterministic; spend is $0.00). The blueprints and pipeline were written with help from an AI coding assistant (Claude), declared as the rules require.

## Manual interventions

- No generated task file was edited by hand. All fixes went into blueprints or pipeline code, followed by a full regeneration (`docs/FAILURE_LOG.md` lists each one).
- The blueprint families themselves (feature idea, knob space, edit anchors, test intent) are human-designed. That is the "strategy" the factory executes.

## Limitations

- **Difficulty is not yet measured.** `resolve@5` needs the event's model credits. `scripts/resolve_at_5.sh` runs it with one command and records infrastructure failures separately, but no benchmark-model numbers are included in this package.
- **Harbor-in-Docker runs were not executed here.** The build sandbox's egress policy blocked Docker Hub (`python:3.12-slim`). Instead, every package's own `solve.sh` and `test.sh` ran at the exact container paths (`evidence/contract/`), and all packages are `harbor lint`-clean. Judges can run `scripts/harbor_matrix.sh` unchanged.
- **The catalog is small:** 5 families with 2–4 knob variants each. The factory produces *variants* continuously, but new *families* still need a human-written blueprint. The next step is an LLM proposer that drafts blueprints which this same gate accepts or rejects.
- **Some tests are golden-text tests** (help output, error messages). The specs quote the exact strings, but solvers that reword messages will fail by design.

## Slides and demo

- `slides/SpecForge_Innodata_Submission.pdf` / `.pptx`: the official Innodata 11-slide submission template, filled in: idea, opportunity, features, process flow, product screens, architecture, technologies, cost, requirements map.
- `demo/SpecForge_demo.mp4`: an 83 s end-to-end walkthrough rendered from the real terminal output of this run (catalog, one-command run, a task spec, package layout, grading matrix, red-team, reproducibility, fresh variants and the 3D console).
- `docs/DEMO_SCRIPT.md`: the 5-minute live demo plan.
- `site/index.html`: the SpecForge Console. Open it in a browser; it needs internet access for Three.js and fonts from jsDelivr.
  - The hero is a WebGL scene (Three.js with bloom) that encodes the real run: the molten core is the factory, 5 clickable ingots are the tasks, and 2,434 points are the regression tests guarding every task.
  - Every number is injected from `evidence/` by `scripts/build_site.py`; none is typed by hand.

## Team contributions

Anuj Kumar Jha (solo): design of the factory and blueprint families, pipeline, grader, validation and mutation gate, packaging, evidence and documentation.
