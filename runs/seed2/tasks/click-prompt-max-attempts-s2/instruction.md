<!-- SpecForge 1.0.0 | family=prompt-max-attempts | seed=2 -->
You are working in a checkout of `pallets/click` (release 8.5.1, commit `cf19179e8e2fd54c601378cec9e0d21bb12b6fb1`) located at `/app`. The package source is in `src/click/`. Implement the feature described below. Keep all existing behaviour and the existing test-suite passing; do not edit existing tests.

# Bounded retries for `click.prompt`

`click.prompt` re-asks forever when the input does not convert. In scripted or semi-interactive
use (CI, piped input) that is an infinite loop. Add an opt-in limit.

## `click.prompt(..., max_attempts=None)`

* New keyword argument `max_attempts` (default `None` = unlimited, current behaviour). Add it to
  the function and to its typing overloads.
* If it is not `None` and is less than 1, raise `ValueError` before prompting.
* A *failed attempt* is an input whose conversion fails (the value processor raises
  `UsageError`, which already prints `Error: <message>`). In addition, a confirmation mismatch (the second entry differs from the first) does **not** count as a failed attempt; only conversion failures count.
* An empty input that is re-asked because there is no default is **not** a failed attempt.
* When the number of failed attempts reaches `max_attempts`, after the usual error line for that
  attempt, echo `Error: Maximum number of attempts (<max_attempts>) exceeded.` to the same stream
  the prompt uses (`err=` argument) and raise `click.Abort` (inside a command this prints
  `Aborted!` and exits with code 1).
* A valid input before the limit is reached is returned normally.

## Options

* `click.Option` accepts a new keyword argument `prompt_max_attempts` (default `None`), stored on
  the option as `option.prompt_max_attempts`. When the option prompts for a value (non-flag
  prompt), it passes this value to `click.prompt` as `max_attempts`.
