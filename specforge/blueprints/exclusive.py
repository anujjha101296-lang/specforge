"""Family: mutually exclusive options (core parameter processing, cross-parameter rule)."""

from __future__ import annotations

from ..blueprint import Blueprint, Edit


class ExclusiveBlueprint(Blueprint):
    def __init__(self) -> None:
        super().__init__(
            family="exclusive-options",
            title="Mutually exclusive options via Option(exclusive_with=...)",
            subsystem="click/core.py (Option, Command.parse_args)",
            interaction="cross-parameter validation using ParameterSource",
            absent_patterns=[r"exclusive_with", r"cannot be used together with"],
            knob_space={"envvar_counts": [True, False]},
        )

    def instruction(self, k: dict) -> str:
        if k["envvar_counts"]:
            explicit = ("given on the **command line** or taken from an **environment variable** "
                        "(`ParameterSource.COMMANDLINE` or `ParameterSource.ENVIRONMENT`)")
        else:
            explicit = ("given on the **command line** (`ParameterSource.COMMANDLINE`). Values that "
                        "come from an environment variable do **not** count")
        return f"""# Mutually exclusive options

Many CLIs have options that make no sense together (`--json` vs `--yaml`, `--stdin` vs a
`PATH` argument). Today every author writes the same post-parse check by hand. Add
first-class support to `click.Option`.

## API

* `click.Option` (and therefore `@click.option`) accepts a new keyword argument
  `exclusive_with`: either a single parameter **name** (a string) or a sequence of names.
  Names are the Python parameter names (`param.name`, e.g. `"yaml"` for `--yaml`),
  not option flags. Store it on the option as `option.exclusive_with`, always as a
  `tuple` of strings (empty tuple when not given).

## Behaviour

After **all** parameters of a command have been parsed and processed (i.e. at the end of
`Command.parse_args`), check every option that declares `exclusive_with`:

* An option is *explicitly provided* when its value was {explicit}.
  Defaults, `default_map` values and prompted values never count.
* If an option is explicitly provided and any parameter named in its `exclusive_with` is also
  explicitly provided, raise `click.UsageError` (exit code 2) with the message

  `Option '<this option>' cannot be used together with '<other>'.`

  where `<this option>` is the option's first declared flag (`opts[0]`, e.g. `--json`) and
  `<other>` is the other parameter's first declared flag if it is an option, or its
  `human_readable_name` if it is an argument (e.g. `PATH`).
* Declaring the relation on one side is enough. Options are checked in the order in which
  the command lists its parameters, and the names inside one `exclusive_with` are checked in
  the order given; report only the first conflict found.
* If a name in `exclusive_with` does not match any parameter of the command, raise
  `TypeError` when the command parses its arguments.
* Skip the check entirely during resilient parsing (`ctx.resilient_parsing`, used by shell
  completion).
"""

    def edits(self, k: dict) -> list[Edit]:
        sources = "ParameterSource.COMMANDLINE, ParameterSource.ENVIRONMENT" if k["envvar_counts"] \
            else "ParameterSource.COMMANDLINE"
        method = f'''
    def _check_exclusive_options(self, ctx: Context) -> None:
        """Fail if two options that exclude each other were both given
        explicitly.
        """
        if ctx.resilient_parsing:
            return

        explicit = {{{sources}}}
        params = self.get_params(ctx)
        by_name = {{param.name: param for param in params if param.name}}

        for param in params:
            names = getattr(param, "exclusive_with", ())

            if not names or param.name is None:
                continue

            for other_name in names:
                if other_name not in by_name:
                    raise TypeError(
                        f"{{param.opts[0]!r}} is declared exclusive with unknown"
                        f" parameter {{other_name!r}}."
                    )

            if ctx.get_parameter_source(param.name) not in explicit:
                continue

            for other_name in names:
                other = by_name[other_name]

                if ctx.get_parameter_source(other_name) in explicit:
                    if isinstance(other, Option):
                        other_label = other.opts[0]
                    else:
                        other_label = other.human_readable_name

                    raise UsageError(
                        _(
                            "Option {{first!r}} cannot be used together with {{second!r}}."
                        ).format(first=param.opts[0], second=other_label),
                        ctx=ctx,
                    )
'''
        return [
            Edit("src/click/core.py",
                 "        show_envvar: bool = False,\n        deprecated: bool | str = False,\n        **attrs: t.Any,\n    ) -> None:",
                 "replace",
                 "        show_envvar: bool = False,\n        deprecated: bool | str = False,\n"
                 "        exclusive_with: cabc.Sequence[str] | str | None = None,\n        **attrs: t.Any,\n    ) -> None:"),
            Edit("src/click/core.py",
                 "        self.hide_input = hide_input\n        self.hidden = hidden\n",
                 "after",
                 "\n        if exclusive_with is None:\n            exclusive_with = ()\n"
                 "        elif isinstance(exclusive_with, str):\n            exclusive_with = (exclusive_with,)\n\n"
                 "        #: Names of other parameters that may not be given together with\n"
                 "        #: this option.\n"
                 "        self.exclusive_with: tuple[str, ...] = tuple(exclusive_with)\n"),
            Edit("src/click/core.py",
                 "            if value is UNSET:\n                ctx.params[name] = None\n",
                 "after",
                 "\n        self._check_exclusive_options(ctx)\n"),
            Edit("src/click/core.py",
                 "        ctx.args = args\n        ctx._opt_prefixes.update(parser._opt_prefixes)\n        return args\n",
                 "after",
                 method),
        ]

    def tests(self, k: dict) -> str:
        env_expect = (
            '    assert result.exit_code == 2\n'
            '    assert "Option \'--json\' cannot be used together with \'--yaml\'." in result.output\n'
        ) if k["envvar_counts"] else (
            '    assert result.exit_code == 0, result.output\n'
            '    assert result.output == "json=True yaml=True\\n"\n'
        )
        return f'''import pytest

import click
from click.testing import CliRunner


def _cli(**json_kwargs):
    json_kwargs.setdefault("exclusive_with", ["yaml"])

    @click.command()
    @click.option("--json", "json_", is_flag=True, **json_kwargs)
    @click.option("--yaml", is_flag=True, envvar="APP_YAML")
    def cli(json_, yaml):
        click.echo(f"json={{json_}} yaml={{yaml}}")

    return cli


def test_both_given_is_usage_error():
    result = CliRunner().invoke(_cli(), ["--json", "--yaml"])
    assert result.exit_code == 2
    assert "Error: Option '--json' cannot be used together with '--yaml'." in result.output


def test_order_on_command_line_does_not_matter():
    result = CliRunner().invoke(_cli(), ["--yaml", "--json"])
    assert result.exit_code == 2
    assert "Option '--json' cannot be used together with '--yaml'." in result.output


def test_single_option_is_fine():
    runner = CliRunner()
    assert runner.invoke(_cli(), ["--json"]).output == "json=True yaml=False\\n"
    assert runner.invoke(_cli(), ["--yaml"]).output == "json=False yaml=True\\n"
    assert runner.invoke(_cli(), []).output == "json=False yaml=False\\n"


def test_defaults_and_default_map_do_not_count():
    @click.command()
    @click.option("--json", "json_", is_flag=True, exclusive_with="yaml")
    @click.option("--yaml", default="on")
    def cli(json_, yaml):
        click.echo(f"{{json_}} {{yaml}}")

    runner = CliRunner()
    result = runner.invoke(cli, ["--json"])
    assert result.exit_code == 0, result.output
    assert result.output == "True on\\n"
    result = runner.invoke(cli, ["--json"], default_map={{"yaml": "mapped"}})
    assert result.exit_code == 0, result.output
    assert result.output == "True mapped\\n"


def test_environment_variable_source():
    result = CliRunner().invoke(_cli(), ["--json"], env={{"APP_YAML": "1"}})
{env_expect}

def test_string_and_sequence_forms_are_normalised():
    opt = click.Option(["--a"], exclusive_with="b")
    assert opt.exclusive_with == ("b",)
    opt = click.Option(["--a"], exclusive_with=["b", "c"])
    assert opt.exclusive_with == ("b", "c")
    assert click.Option(["--a"]).exclusive_with == ()


def test_first_conflict_in_declared_order_is_reported():
    @click.command()
    @click.option("--json", "json_", is_flag=True, exclusive_with=["yaml", "toml"])
    @click.option("--yaml", is_flag=True)
    @click.option("--toml", is_flag=True)
    def cli(json_, yaml, toml):
        pass

    runner = CliRunner()
    result = runner.invoke(cli, ["--json", "--toml"])
    assert result.exit_code == 2
    assert "Option '--json' cannot be used together with '--toml'." in result.output
    result = runner.invoke(cli, ["--toml", "--yaml", "--json"])
    assert "Option '--json' cannot be used together with '--yaml'." in result.output


def test_both_sides_declared_reports_first_listed_option():
    @click.command()
    @click.option("--json", "json_", is_flag=True, exclusive_with="yaml")
    @click.option("--yaml", is_flag=True, exclusive_with="json_")
    def cli(json_, yaml):
        pass

    result = CliRunner().invoke(cli, ["--yaml", "--json"])
    assert result.exit_code == 2
    assert "Option '--json' cannot be used together with '--yaml'." in result.output


def test_declared_only_on_other_side():
    @click.command()
    @click.option("--json", "json_", is_flag=True)
    @click.option("-y", "--yaml", is_flag=True, exclusive_with=["json_"])
    def cli(json_, yaml):
        pass

    result = CliRunner().invoke(cli, ["--json", "--yaml"])
    assert result.exit_code == 2
    assert "Option '-y' cannot be used together with '--json'." in result.output


def test_argument_uses_human_readable_name():
    @click.command()
    @click.option("--stdin", is_flag=True, exclusive_with="path")
    @click.argument("path", required=False)
    def cli(stdin, path):
        click.echo("ok")

    runner = CliRunner()
    result = runner.invoke(cli, ["--stdin", "data.txt"])
    assert result.exit_code == 2
    assert "Option '--stdin' cannot be used together with 'PATH'." in result.output
    assert runner.invoke(cli, ["--stdin"]).output == "ok\\n"


def test_unknown_name_raises_type_error():
    @click.command()
    @click.option("-j", "--json", "json_", is_flag=True, exclusive_with="nope")
    def cli(json_):
        pass

    runner = CliRunner()
    result = runner.invoke(cli, ["--json"])
    assert isinstance(result.exception, TypeError)
    assert "'-j'" in str(result.exception) and "'nope'" in str(result.exception)
    assert isinstance(runner.invoke(cli, []).exception, TypeError)


def test_resilient_parsing_skips_check():
    cli = _cli()
    ctx = cli.make_context("cli", ["--json", "--yaml"], resilient_parsing=True)
    assert ctx.params["json_"] is True
    assert ctx.params["yaml"] is True


def test_other_option_uses_first_declared_flag():
    @click.command()
    @click.option("--json", "json_", is_flag=True, exclusive_with="yaml")
    @click.option("-y", "--yaml", is_flag=True)
    def cli(json_, yaml):
        pass

    result = CliRunner().invoke(cli, ["--json", "--yaml"])
    assert result.exit_code == 2
    assert "Option '--json' cannot be used together with '-y'." in result.output


def test_non_explicit_declaring_option_does_not_trigger():
    @click.command()
    @click.option("--json", "json_", is_flag=True, exclusive_with="yaml")
    @click.option("--yaml", is_flag=True)
    @click.option("--toml", is_flag=True, exclusive_with="json_")
    def cli(json_, yaml, toml):
        click.echo("ok")

    runner = CliRunner()
    assert runner.invoke(cli, ["--yaml"]).output == "ok\\n"
    assert runner.invoke(cli, ["--json"]).output == "ok\\n"
'''
