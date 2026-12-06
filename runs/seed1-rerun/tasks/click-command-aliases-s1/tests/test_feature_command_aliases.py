import re

import pytest

import click
from click.testing import CliRunner


def _cli():
    @click.group()
    def cli():
        pass

    @cli.command("list", aliases=["ls", "l"])
    @click.option("--all", "all_", is_flag=True)
    def list_cmd(all_):
        """List things."""
        ctx = click.get_current_context()
        click.echo(f"list all={all_} info={ctx.info_name} path={ctx.command_path}")

    @cli.command("remove", aliases="rm")
    @click.argument("name")
    def remove_cmd(name):
        """Remove a thing."""
        click.echo(f"removed {name}")

    @cli.command("sync")
    def sync_cmd():
        """Synchronise."""
        click.echo("synced")

    return cli


@pytest.mark.parametrize("token", ["list", "ls", "l"])
def test_invoke_through_alias_uses_primary_name(token):
    result = CliRunner().invoke(_cli(), [token, "--all"])
    assert result.exit_code == 0, result.output
    assert result.output == "list all=True info=list path=cli list\n"


def test_single_string_alias_and_arguments():
    result = CliRunner().invoke(_cli(), ["rm", "foo"])
    assert result.exit_code == 0, result.output
    assert result.output == "removed foo\n"


def test_usage_error_through_alias_shows_primary_name():
    result = CliRunner().invoke(_cli(), ["rm"])
    assert result.exit_code == 2
    assert "Usage: cli remove [OPTIONS] NAME" in result.output


def test_get_command_and_list_commands():
    cli = _cli()
    ctx = click.Context(cli)
    assert cli.get_command(ctx, "ls") is cli.commands["list"]
    assert cli.get_command(ctx, "rm") is cli.commands["remove"]
    assert cli.get_command(ctx, "nope") is None
    assert cli.list_commands(ctx) == ["list", "remove", "sync"]


def test_command_attribute():
    cli = _cli()
    assert cli.commands["list"].aliases == ("ls", "l")
    assert cli.commands["remove"].aliases == ("rm",)
    assert cli.commands["sync"].aliases == ()
    assert click.Command("x", aliases="y").aliases == ("y",)
    ctx = click.Context(cli)
    assert "ls" not in cli.to_info_dict(ctx)["commands"]


def test_help_lists_aliases_once():
    result = CliRunner().invoke(_cli(), ["--help"])
    assert result.exit_code == 0
    out = result.output
    assert re.search(r"^  list\ \(ls,\ l\)\s+List things\.$", out, re.M), out
    assert re.search(r"^  remove\ \(rm\)\s+Remove a thing\.$", out, re.M), out
    assert re.search(r"^  sync\s+Synchronise\.$", out, re.M), out
    assert not re.search(r"^  ls\b", out, re.M)
    assert not re.search(r"^  rm\b", out, re.M)


def test_help_columns_aligned_on_labels():
    out = CliRunner().invoke(_cli(), ["--help"]).output
    section = out.split("Commands:\n", 1)[1]
    rows = [line for line in section.splitlines() if line.strip()]
    starts = {line.index(text) for line, text in zip(rows, ["List things.", "Remove a thing.", "Synchronise."])}
    assert len(starts) == 1, rows


def test_unknown_command_still_errors():
    result = CliRunner().invoke(_cli(), ["lst"])
    assert result.exit_code == 2
    assert "No such command 'lst'" in result.output


def test_add_command_and_constructor_register_aliases():
    @click.command(aliases=("st",))
    def status():
        click.echo("status!")

    group = click.Group("g")
    group.add_command(status)
    assert CliRunner().invoke(group, ["st"]).output == "status!\n"

    other = click.Group("h", commands=[status])
    assert CliRunner().invoke(other, ["st"]).output == "status!\n"


def test_conflicts_raise_value_error():
    cli = _cli()

    @click.command(aliases=["sync"])
    def clash_with_name():
        pass

    with pytest.raises(ValueError):
        cli.add_command(clash_with_name, "other")
    assert "other" not in cli.commands

    @click.command(aliases=["ls"])
    def clash_with_alias():
        pass

    with pytest.raises(ValueError):
        cli.add_command(clash_with_alias, "other2")
    assert "other2" not in cli.commands

    @click.command()
    def named_like_alias():
        pass

    with pytest.raises(ValueError):
        cli.add_command(named_like_alias, "rm")
    ctx = click.Context(cli)
    assert cli.get_command(ctx, "rm") is cli.commands["remove"]


def test_reregistering_drops_old_aliases():
    cli = _cli()

    @click.command(aliases=["ll"])
    def new_list():
        click.echo("new")

    cli.add_command(new_list, "list")
    ctx = click.Context(cli)
    assert cli.get_command(ctx, "ll") is new_list
    assert cli.get_command(ctx, "ls") is None
    assert CliRunner().invoke(cli, ["ll"]).output == "new\n"
