import pytest

import click
from click.testing import CliRunner

HEADING = 'Usage examples'
PREFIX = '> '
GOLDEN = 'Usage: greet [OPTIONS] NAME\n\n  Greet someone.\n\nOptions:\n  --count INTEGER  Number of greetings.\n  --help           Show this message and exit.\n\nUsage examples:\n  > greet Alice          Greet Alice once.\n  > greet --count 3 Bob  Greet Bob three times.\n'


def _greet(**extra):
    @click.command(
        examples=[
            ("{prog} Alice", "Greet Alice once."),
            ["{prog} --count 3 Bob", "Greet Bob three times."],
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
    @click.command(examples=["{prog} --json '{\"a\": 1}'"])
    def dump():
        pass

    out = CliRunner().invoke(dump, ["--help"]).output
    assert out.endswith(HEADING + ":\n  " + PREFIX + "dump --json '{\"a\": 1}'\n")


def test_group_section_after_commands_and_prog_is_command_path():
    @click.group(examples=[("{prog} sub --fast", "Run sub quickly.")])
    def cli():
        pass

    @cli.command(examples=["{prog} --fast"])
    @click.option("--fast", is_flag=True)
    def sub(fast):
        pass

    runner = CliRunner()
    top = runner.invoke(cli, ["--help"]).output
    assert top.index("Commands:") < top.index(HEADING + ":")
    assert PREFIX + "cli sub --fast" in top
    nested = runner.invoke(cli, ["sub", "--help"]).output
    assert nested.rstrip("\n").endswith(PREFIX + "cli sub --fast")


def test_format_examples_method():
    cmd = _greet()
    ctx = click.Context(cmd, info_name="greet")
    formatter = ctx.make_formatter()
    cmd.format_examples(ctx, formatter)
    assert formatter.getvalue().startswith(HEADING + ":\n")
    assert PREFIX + "greet Alice" in formatter.getvalue()
