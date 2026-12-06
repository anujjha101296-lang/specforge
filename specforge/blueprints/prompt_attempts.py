"""Family: bounded retries for interactive prompts (termui + Option prompting)."""

from __future__ import annotations

from ..blueprint import Blueprint, Edit


class PromptAttemptsBlueprint(Blueprint):
    def __init__(self) -> None:
        super().__init__(
            family="prompt-max-attempts",
            title="Limit the number of failed prompt attempts",
            subsystem="click/termui.py (prompt loop) + click/core.py (Option.prompt_for_value)",
            interaction="interactive stdin loop, abort semantics, stderr routing",
            absent_patterns=[r"max_attempts", r"Maximum number of attempts"],
            knob_space={"count_mismatch": [True, False]},
        )

    def instruction(self, k: dict) -> str:
        mismatch = (
            "a confirmation mismatch (the second entry differs from the first) **also counts** as a "
            "failed attempt"
            if k["count_mismatch"]
            else "a confirmation mismatch (the second entry differs from the first) does **not** "
            "count as a failed attempt; only conversion failures count"
        )
        return f"""# Bounded retries for `click.prompt`

`click.prompt` re-asks forever when the input does not convert. In scripted or semi-interactive
use (CI, piped input) that is an infinite loop. Add an opt-in limit.

## `click.prompt(..., max_attempts=None)`

* New keyword argument `max_attempts` (default `None` = unlimited, current behaviour). Add it to
  the function and to its typing overloads.
* If it is not `None` and is less than 1, raise `ValueError` before prompting.
* A *failed attempt* is an input whose conversion fails (the value processor raises
  `UsageError`, which already prints `Error: <message>`). In addition, {mismatch}.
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
"""

    def edits(self, k: dict) -> list[Edit]:
        sigs = []
        for tail in ("\n) -> str: ...", "\n) -> V: ...", "\n) -> V:\n    \"\"\"Prompts a user"):
            sigs.append(Edit("src/click/termui.py",
                             "    show_choices: bool = True," + tail,
                             "replace",
                             "    show_choices: bool = True,\n    max_attempts: int | None = None," + tail))
        mismatch_hook = ("        echo(_(\"Error: The two entered values do not match.\"), err=err)\n"
                         "        _register_failure()\n") if k["count_mismatch"] else \
            "        echo(_(\"Error: The two entered values do not match.\"), err=err)\n"
        return sigs + [
            Edit("src/click/termui.py",
                 "    while True:\n        while True:\n            value = prompt_func(prompt)\n",
                 "before",
                 "    if max_attempts is not None and max_attempts < 1:\n"
                 "        raise ValueError(\"'max_attempts' must be at least 1.\")\n\n"
                 "    failed_attempts = 0\n\n"
                 "    def _register_failure() -> None:\n"
                 "        nonlocal failed_attempts\n"
                 "        failed_attempts += 1\n\n"
                 "        if max_attempts is not None and failed_attempts >= max_attempts:\n"
                 "            echo(\n"
                 "                _(\"Error: Maximum number of attempts ({count}) exceeded.\").format(\n"
                 "                    count=max_attempts\n"
                 "                ),\n"
                 "                err=err,\n"
                 "            )\n"
                 "            raise Abort()\n\n"),
            Edit("src/click/termui.py",
                 "            echo(_(\"Error: {message}\").format(message=message), err=err)\n            continue\n",
                 "replace",
                 "            echo(_(\"Error: {message}\").format(message=message), err=err)\n"
                 "            _register_failure()\n            continue\n"),
            Edit("src/click/termui.py",
                 "        echo(_(\"Error: The two entered values do not match.\"), err=err)\n",
                 "replace",
                 mismatch_hook),
            Edit("src/click/core.py",
                 "        show_envvar: bool = False,\n        deprecated: bool | str = False,\n        **attrs: t.Any,\n    ) -> None:",
                 "replace",
                 "        show_envvar: bool = False,\n        deprecated: bool | str = False,\n"
                 "        prompt_max_attempts: int | None = None,\n        **attrs: t.Any,\n    ) -> None:"),
            Edit("src/click/core.py",
                 "        self.hide_input = hide_input\n        self.hidden = hidden\n",
                 "after",
                 "        #: Forwarded to :func:`prompt` as ``max_attempts``.\n"
                 "        self.prompt_max_attempts = prompt_max_attempts\n"),
            Edit("src/click/core.py",
                 "            value_proc=lambda x: self.process_value(ctx, x),\n            **prompt_kwargs,\n",
                 "replace",
                 "            value_proc=lambda x: self.process_value(ctx, x),\n"
                 "            max_attempts=self.prompt_max_attempts,\n            **prompt_kwargs,\n"),
        ]

    def tests(self, k: dict) -> str:
        if k["count_mismatch"]:
            mismatch_test = '''def test_confirmation_mismatch_counts():
    @click.command()
    def cli():
        click.echo(click.prompt("Pin", confirmation_prompt=True, max_attempts=2))

    result = CliRunner().invoke(cli, input="a\\nb\\nc\\nd\\ne\\ne\\n")
    assert result.exit_code == 1
    assert result.output.count("Error: The two entered values do not match.") == 2
    assert "Error: Maximum number of attempts (2) exceeded." in result.output
'''
        else:
            mismatch_test = '''def test_confirmation_mismatch_does_not_count():
    @click.command()
    def cli():
        click.echo(click.prompt("Pin", confirmation_prompt=True, max_attempts=2))

    result = CliRunner().invoke(cli, input="a\\nb\\nc\\nd\\ne\\ne\\n")
    assert result.exit_code == 0, result.output
    assert result.output.count("Error: The two entered values do not match.") == 2
    assert result.output.endswith("e\\n")
    assert "Maximum number of attempts" not in result.output
'''
        return f'''import pytest

import click
from click.testing import CliRunner


def _age_cli(**kwargs):
    @click.command()
    def cli():
        click.echo(f"age={{click.prompt('Age', type=int, **kwargs)}}")

    return cli


def test_aborts_after_max_attempts():
    result = CliRunner().invoke(_age_cli(max_attempts=2), input="x\\ny\\n7\\n")
    assert result.exit_code == 1
    assert "Error: 'x' is not a valid integer." in result.output
    assert "Error: 'y' is not a valid integer." in result.output
    assert "\\nError: Maximum number of attempts (2) exceeded.\\nAborted!\\n" in result.output
    assert "age=" not in result.output
    assert result.output.index("'y' is not a valid") < result.output.index("Maximum number")


def test_success_before_limit():
    result = CliRunner().invoke(_age_cli(max_attempts=2), input="x\\n5\\n")
    assert result.exit_code == 0, result.output
    assert result.output.endswith("age=5\\n")
    assert "Maximum number of attempts" not in result.output


def test_single_attempt():
    result = CliRunner().invoke(_age_cli(max_attempts=1), input="x\\n5\\n")
    assert result.exit_code == 1
    assert "Error: Maximum number of attempts (1) exceeded." in result.output


def test_unlimited_by_default():
    result = CliRunner().invoke(_age_cli(), input="a\\nb\\nc\\nd\\ne\\n9\\n")
    assert result.exit_code == 0, result.output
    assert result.output.endswith("age=9\\n")


def test_empty_input_is_not_an_attempt():
    result = CliRunner().invoke(_age_cli(max_attempts=2), input="\\n\\n\\nx\\n7\\n")
    assert result.exit_code == 0, result.output
    assert result.output.endswith("age=7\\n")


@pytest.mark.parametrize("bad", [0, -1])
def test_invalid_max_attempts(bad):
    with pytest.raises(ValueError):
        click.prompt("Age", type=int, max_attempts=bad)


def test_message_goes_to_stderr_when_err():
    @click.command()
    def cli():
        click.prompt("Age", type=int, err=True, max_attempts=1)

    result = CliRunner().invoke(cli, input="x\\n")
    assert result.exit_code == 1
    assert "\\nError: Maximum number of attempts (1) exceeded.\\n" in result.stderr
    assert "Maximum number of attempts" not in result.stdout


{mismatch_test}

def test_option_prompt_max_attempts():
    @click.command()
    @click.option("--age", type=int, prompt=True, prompt_max_attempts=2)
    def cli(age):
        click.echo(f"age={{age}}")

    runner = CliRunner()
    result = runner.invoke(cli, input="x\\ny\\n3\\n")
    assert result.exit_code == 1
    assert "Error: Maximum number of attempts (2) exceeded." in result.output
    result = runner.invoke(cli, input="x\\n3\\n")
    assert result.exit_code == 0, result.output
    assert result.output.endswith("age=3\\n")
    assert click.Option(["--n"], prompt=True, prompt_max_attempts=4).prompt_max_attempts == 4
    assert click.Option(["--n"]).prompt_max_attempts is None
'''
