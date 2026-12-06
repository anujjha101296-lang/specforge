# 5-minute live demo

| Time | Show | Say |
|---|---|---|
| 0:00–0:40 | Slide 1 | Benchmarks need fresh, fair, gradeable feature tasks. Handwritten ones drift: spec, tests and reference disagree. SpecForge renders all three from one knob set and only ships what passes the gate. |
| 0:40–1:30 | Slide 2, then `python -m specforge catalog` | Six stages. Mining proves the base is green, the anchors are unique, and the feature is not already upstream. |
| 1:30–2:30 | `python -m specforge run --seed 1` (~2.5 min; start it at 0:40 in a second terminal) | Each task: oracle 1.0 three times, nop 0.0, all 2,434 existing tests as pass_to_pass, mutation ≥ 0.8. |
| 2:30–3:15 | `tasks/click-exclusive-options-s1/instruction.md` and the test file | **How a task is graded:** the reference gets full reward; feature tests fail at base; existing tests stay green. The `envvar_counts` knob flips one spec sentence, one line of the reference and one test together. |
| 3:15–4:00 | `bash scripts/tamper_check.sh` and slide 4 | A cheating agent scores 0. Mutation scores, contract matrix, lint, byte-identical re-run. |
| 4:00–5:00 | Slide 5 | The gate rejected 4/5 on run 1; every fix went into a blueprint. Limitation: resolve@5 needs the event key (`scripts/resolve_at_5.sh`, one command). Next: an LLM blueprint proposer behind the same gate. |
