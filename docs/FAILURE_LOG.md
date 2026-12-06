# Failure log: what the validation gate caught

Every row below was caught **automatically** by the gate in `specforge/pipeline.py` during development. Every fix went into a blueprint or the pipeline, never into a generated file, and was followed by a full regeneration.

## Run 1: 1 / 5 accepted

| Task | Gate signal | Root cause | Fix |
|---|---|---|---|
| command-aliases | oracle **0.0**; 4 P2P failures in `tests/test_info_dict.py` | Reference added `"aliases"` to `Command.to_info_dict()`, but click's suite asserts the exact info-dict shape | Dropped the info-dict requirement from spec, patch and tests (it was not part of the user-facing feature) |
| exclusive-options | oracle **0.0**; 6 P2P failures (`test_info_dict.py`) | Same cause: `"exclusive_with"` added to `Option.to_info_dict()` | Same fix |
| help-examples | oracle **0.0**; nop **0.5** | (a) same info-dict regression; (b) `test_invalid_examples_raise_type_error` passed **at base**, because `Command(examples=…)` raises `TypeError` there: the keyword does not exist yet | (a) same fix; (b) the test now first asserts that a *valid* `examples=` is accepted, so it can only pass once the feature exists |
| prompt-max-attempts | nop **0.1** | `test_unlimited_by_default` passes at base. It guards existing behaviour, so it is not a fail-to-pass test | Pipeline change: feature tests that pass at base are classified as **guards** and moved to `pass_to_pass` |
| (all) | mutation score 0.53 on exclusive-options; a message-corruption mutant survived on prompt-max-attempts | (a) **Bug in our mutator:** it matched added-line *text*, so it also mutated identical `continue` lines elsewhere in `core.py`; (b) the assertion `"Error: Maximum…" in output` also matches `"~Error: Maximum…"` | (a) Added lines are now located by diff hunk headers (`@@ +start`); (b) the assertion is anchored to `"\nError: Maximum…\nAborted!\n"` |

## Run 2: 5 / 5 accepted; reviewed survivors

| Task | Survivor | Verdict | Action |
|---|---|---|---|
| duration-type | `min > max` → `min >= max` | **Real gap:** `min == max` was never exercised | Test added (`Duration(min=1h, max=1h)` accepts `60m`); score 0.84 → 0.94 |
| duration-type | `return None` → `return None and None` (×4) | Equivalent | Mutator now skips `return None` / bare `return` for that operator |
| duration-type | `"'min' must not be greater…"` → `"must be greater"` | Equivalent with respect to the spec (message text not specified) | Recorded |
| exclusive-options | `opts[0]` → `opts[-1]` for the *other* option; `continue` → `pass` on the not-explicit check | **Real gaps** | Tests added: the other option has two flags (`-y`, `--yaml`); a declared-but-absent option with an explicit partner |
| exclusive-options | `not names or …` → `and`; `continue` → `pass` on the empty-names guard | Equivalent (the following loops are no-ops for an empty tuple) | Recorded in `evidence/*.validation.json` |

## Design-time rejections (mine stage)

- "Did-you-mean suggestions for unknown subcommands" was dropped. `click/exceptions.py` already uses `difflib.get_close_matches` for commands, so the absence check would fail (the feature exists upstream).
- An early absence pattern for help-examples (`\bexamples\b`) matched a docstring in `click/testing.py`. It was replaced by structural patterns (`self.examples`, `format_examples`, `examples:`).
