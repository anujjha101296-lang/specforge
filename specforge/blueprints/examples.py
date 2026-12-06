"""Family: an "Examples" section in generated help (formatting subsystem)."""

from __future__ import annotations

from ..blueprint import Blueprint, Edit

VARIANTS = {
    "dollar": ("Examples", "$ "),
    "angle": ("Usage examples", "> "),
}


class ExamplesBlueprint(Blueprint):
    def __init__(self) -> None:
        super().__init__(
            family="help-examples",
            title="Examples section in command help",
            subsystem="click/core.py (Command help rendering) + click/formatting.py",
            interaction="help-page rendering and section ordering",
            absent_patterns=[r"format_examples", r"self\.examples", r"examples:"],
            knob_space={"variant": list(VARIANTS)},
        )

    def instruction(self, k: dict) -> str:
        heading, prefix = VARIANTS[k["variant"]]
        return f"""# Usage examples in `--help`

Good CLIs show a few copy-pasteable examples in their help page. Today click users cram them
into the epilog and fight the text re-wrapping. Add a dedicated, structured examples section.

## API

* `click.Command` accepts a new keyword argument `examples`: a sequence whose items are either
  a string (a command line with no description) or a pair `(command_line, description)` given
  as a `tuple` or `list` of exactly two strings. The decorators forward it, so
  `@click.command(examples=[...])` and `@group.command(examples=[...])` work.
* Normalise and store it as `command.examples`: a `tuple` of `(command_line, description)`
  tuples, using `""` as the description for plain strings. Default: empty tuple.
* Any other item (non-string, wrong length, non-string parts) raises `TypeError` when the
  command is created.

## Rendering

* Add a method `Command.format_examples(ctx, formatter)` and call it from
  `Command.format_help` **after** `format_options` and **before** `format_epilog`. For groups this
  places the section after the `Commands:` section.
* If the command has no examples, nothing is written (no heading).
* Otherwise write a section titled `{heading}` (rendered as `{heading}:` like the other help
  sections) using the formatter's section and definition-list helpers, exactly like the
  `Options:` section is written. Each row's first column is the command line prefixed with
  the two characters `{prefix}` (`{prefix[0]}` followed by one space), and the second column is the description
  (empty description -> the row shows only the command line).
* Inside the command line, every occurrence of the placeholder `{{prog}}` is replaced by
  `ctx.command_path` (e.g. `cli sub`) at render time. No other placeholder processing happens;
  other braces are left untouched.
"""

    def edits(self, k: dict) -> list[Edit]:
        heading, prefix = VARIANTS[k["variant"]]
        method = f'''

    def format_examples(self, ctx: Context, formatter: HelpFormatter) -> None:
        """Writes the usage examples section if the command has examples."""
        if not self.examples:
            return

        rows = [
            ({prefix!r} + line.replace("{{prog}}", ctx.command_path), description)
            for line, description in self.examples
        ]

        with formatter.section(_({heading!r})):
            formatter.write_dl(rows)
'''
        return [
            Edit("src/click/core.py",
                 "        deprecated: bool | str = False,\n    ) -> None:\n        #: the name the command thinks it has.",
                 "replace",
                 "        deprecated: bool | str = False,\n"
                 "        examples: cabc.Sequence[str | cabc.Sequence[str]] | None = None,\n"
                 "    ) -> None:\n        #: the name the command thinks it has."),
            Edit("src/click/core.py",
                 "        self.hidden = hidden\n        self.deprecated = deprecated\n",
                 "after",
                 "\n        normalized: list[tuple[str, str]] = []\n\n"
                 "        for example in examples or ():\n"
                 "            if isinstance(example, str):\n"
                 "                normalized.append((example, \"\"))\n"
                 "            elif (\n"
                 "                isinstance(example, (tuple, list))\n"
                 "                and len(example) == 2\n"
                 "                and all(isinstance(part, str) for part in example)\n"
                 "            ):\n"
                 "                normalized.append((example[0], example[1]))\n"
                 "            else:\n"
                 "                raise TypeError(\n"
                 "                    \"Each example must be a string or a (command line,\"\n"
                 "                    \" description) pair of strings.\"\n"
                 "                )\n\n"
                 "        #: Usage examples shown in their own help section.\n"
                 "        self.examples: tuple[tuple[str, str], ...] = tuple(normalized)\n"),
            Edit("src/click/core.py",
                 "        self.format_options(ctx, formatter)\n        self.format_epilog(ctx, formatter)\n",
                 "replace",
                 "        self.format_options(ctx, formatter)\n"
                 "        self.format_examples(ctx, formatter)\n"
                 "        self.format_epilog(ctx, formatter)\n"),
            Edit("src/click/core.py",
                 "            with formatter.indentation():\n                formatter.write_text(epilog)\n",
                 "after",
                 method),
        ]

    def tests(self, k: dict) -> str:
        heading, prefix = VARIANTS[k["variant"]]
        p = prefix
        # golden help, computed from click's definition-list layout rules
        l1, l2 = f"{p}greet Alice", f"{p}greet --count 3 Bob"
        w = max(len(l1), len(l2)) + 2
        golden = (
            "Usage: greet [OPTIONS] NAME\n\n"
            "  Greet someone.\n\n"
            "Options:\n"
            "  --count INTEGER  Number of greetings.\n"
            "  --help           Show this message and exit.\n\n"
            f"{heading}:\n"
            f"  {l1.ljust(w)}Greet Alice once.\n"
            f"  {l2.ljust(w)}Greet Bob three times.\n"
        )
        return f'''import pytest

import click
from click.testing import CliRunner

HEADING = {heading!r}
PREFIX = {p!r}
GOLDEN = {golden!r}


def _greet(**extra):
    @click.command(
        examples=[
            ("{{prog}} Alice", "Greet Alice once."),
            ["{{prog}} --count 3 Bob", "Greet Bob three times."],
        ],
        **extra,
    )
    @click.option("--count", default=1, help="Number of greetings.")
    @click.argument("name")
    def greet(count, name):
        """Greet someone."""

    return greet


def test_golden_help_output():
    result = CliRunner().invoke(_greet(), ["--help"])
    assert result.exit_code == 0
    assert result.output == GOLDEN


def test_examples_attribute_is_normalised():
    cmd = click.Command("x", examples=["x run", ("x stop", "Stop it."), ["x go", "Go."]])
    assert cmd.examples == (("x run", ""), ("x stop", "Stop it."), ("x go", "Go."))
    assert click.Command("y").examples == ()


@pytest.mark.parametrize("bad", [[42], [("a", "b", "c")], [("a",)], [("a", 1)], [None]])
def test_invalid_examples_raise_type_error(bad):
    assert click.Command("ok", examples=["ok run"]).examples == (("ok run", ""),)
    with pytest.raises(TypeError):
        click.Command("x", examples=bad)


def test_section_sits_between_options_and_epilog():
    out = CliRunner().invoke(_greet(epilog="See the docs."), ["--help"]).output
    assert out.index("Options:") < out.index(HEADING + ":") < out.index("See the docs.")


def test_no_examples_no_section():
    @click.command()
    def plain():
        pass

    out = CliRunner().invoke(plain, ["--help"]).output
    assert HEADING + ":" not in out


def test_description_less_example_and_braces():
    @click.command(examples=["{{prog}} --json '{{\\"a\\": 1}}'"])
    def dump():
        pass

    out = CliRunner().invoke(dump, ["--help"]).output
    assert out.endswith(HEADING + ":\\n  " + PREFIX + "dump --json '{{\\"a\\": 1}}'\\n")


def test_group_section_after_commands_and_prog_is_command_path():
    @click.group(examples=[("{{prog}} sub --fast", "Run sub quickly.")])
    def cli():
        pass

    @cli.command(examples=["{{prog}} --fast"])
    @click.option("--fast", is_flag=True)
    def sub(fast):
        pass

    runner = CliRunner()
    top = runner.invoke(cli, ["--help"]).output
    assert top.index("Commands:") < top.index(HEADING + ":")
    assert PREFIX + "cli sub --fast" in top
    nested = runner.invoke(cli, ["sub", "--help"]).output
    assert nested.rstrip("\\n").endswith(PREFIX + "cli sub --fast")


def test_format_examples_method():
    cmd = _greet()
    ctx = click.Context(cmd, info_name="greet")
    formatter = ctx.make_formatter()
    cmd.format_examples(ctx, formatter)
    assert formatter.getvalue().startswith(HEADING + ":\\n")
    assert PREFIX + "greet Alice" in formatter.getvalue()
'''
