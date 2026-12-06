import pytest

import click
from click.testing import CliRunner


def _cli(**json_kwargs):
    json_kwargs.setdefault("exclusive_with", ["yaml"])

    @click.command()
    @click.option("--json", "json_", is_flag=True, **json_kwargs)
    @click.option("--yaml", is_flag=True, envvar="APP_YAML")
    def cli(json_, yaml):
        click.echo(f"json={json_} yaml={yaml}")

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
    assert runner.invoke(_cli(), ["--json"]).output == "json=True yaml=False\n"
    assert runner.invoke(_cli(), ["--yaml"]).output == "json=False yaml=True\n"
    assert runner.invoke(_cli(), []).output == "json=False yaml=False\n"


def test_defaults_and_default_map_do_not_count():
    @click.command()
    @click.option("--json", "json_", is_flag=True, exclusive_with="yaml")
    @click.option("--yaml", default="on")
    def cli(json_, yaml):
        click.echo(f"{json_} {yaml}")

    runner = CliRunner()
    result = runner.invoke(cli, ["--json"])
    assert result.exit_code == 0, result.output
    assert result.output == "True on\n"
    result = runner.invoke(cli, ["--json"], default_map={"yaml": "mapped"})
    assert result.exit_code == 0, result.output
    assert result.output == "True mapped\n"


def test_environment_variable_source():
    result = CliRunner().invoke(_cli(), ["--json"], env={"APP_YAML": "1"})
    assert result.exit_code == 2
    assert "Option '--json' cannot be used together with '--yaml'." in result.output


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
    assert runner.invoke(cli, ["--stdin"]).output == "ok\n"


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
    assert runner.invoke(cli, ["--yaml"]).output == "ok\n"
    assert runner.invoke(cli, ["--json"]).output == "ok\n"
