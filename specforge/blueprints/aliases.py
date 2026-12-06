"""Family: command aliases on groups (dispatch + help listing + registration rules)."""

from __future__ import annotations

import re

from ..blueprint import Blueprint, Edit

STYLES = {
    "parens": ("`<name> (<alias1>, <alias2>)`", "list (ls, l)", 'f"{name} ({", ".join(aliases)})"'),
    "comma": ("`<name>, <alias1>, <alias2>`", "list, ls, l", '", ".join([name, *aliases])'),
}


class AliasesBlueprint(Blueprint):
    def __init__(self) -> None:
        super().__init__(
            family="command-aliases",
            title="Command aliases for click.Group",
            subsystem="click/core.py (Command, Group dispatch/help)",
            interaction="subcommand dispatch, registration conflicts, help listing",
            absent_patterns=[r"\baliases\b", r"_aliases"],
            knob_space={"style": list(STYLES)},
        )

    def instruction(self, k: dict) -> str:
        fmt, example, _ = STYLES[k["style"]]
        return f"""# Command aliases for groups

Users of git-style CLIs expect short aliases (`tool ls` for `tool list`, `tool rm` for
`tool remove`). Add alias support to `click.Command` and `click.Group`.

## Command

* `click.Command` accepts a new keyword argument `aliases` (a sequence of strings, or a single
  string meaning one alias). It is stored as `command.aliases`, always a `tuple` of strings in
  the given order; the default is an empty tuple. Because the decorators pass extra keyword
  arguments to the command class, `@click.command(aliases=[...])` and
  `@group.command(aliases=[...])` work automatically.

## Group

* When a command is registered on a `Group` (via `add_command`, the `@group.command`
  decorator, or the `commands=` constructor argument), each of its aliases is registered too.
* `group.get_command(ctx, alias)` returns the aliased command. `group.list_commands(ctx)` is
  unchanged: it lists primary names only (aliases are not separate entries).
* Invoking a subcommand through an alias behaves exactly like using its primary name, and the
  sub-context uses the **primary** name: `ctx.info_name` is the primary name, so usage lines,
  error messages and `ctx.command_path` show it (e.g. `Usage: cli list [OPTIONS]` even when the
  user typed `cli ls`).
* Registration conflicts raise `ValueError` and leave the group unchanged:
  * an alias that equals the name of a *different* registered command,
  * an alias already used by a *different* command,
  * a new command whose name equals an alias already registered for another command.
* Re-registering a command under the same name keeps the existing replace semantics, and the
  aliases of the replaced command are dropped (only the new command's aliases resolve).

## Help output

In the group's `Commands:` section, a command that has aliases is listed once, with its label
formatted as {fmt}, e.g. `{example}`. Commands without aliases are listed unchanged. The
column width is computed from these labels the same way it is computed from plain names today.
"""

    def edits(self, k: dict) -> list[Edit]:
        _, _, label_expr = STYLES[k["style"]]
        group_methods = f'''        cmd = self.commands.get(cmd_name)

        if cmd is None:
            target = getattr(self, "_aliases", {{}}).get(cmd_name)

            if target is not None:
                cmd = self.commands.get(target)

        return cmd

    def _register_aliases(self, name: str, cmd: Command) -> None:
        """Validate and record the aliases of ``cmd`` registered as ``name``."""
        aliases = tuple(getattr(cmd, "aliases", ()))

        if name in self._aliases and self._aliases[name] != name:
            raise ValueError(
                f"Command name {{name!r}} conflicts with an existing alias."
            )

        for alias in aliases:
            owner = self._aliases.get(alias)

            if (alias in self.commands and alias != name) or (
                owner is not None and owner != name
            ):
                raise ValueError(
                    f"Alias {{alias!r}} for command {{name!r}} conflicts with an"
                    " existing command or alias."
                )

        for alias, owner in list(self._aliases.items()):
            if owner == name:
                del self._aliases[alias]

        for alias in aliases:
            if alias != name:
                self._aliases[alias] = name

    def _command_label(self, name: str) -> str:
        """The label shown for a command in the help listing."""
        aliases = [
            alias
            for alias, owner in getattr(self, "_aliases", {{}}).items()
            if owner == name
        ]

        if not aliases:
            return name

        return {label_expr}
'''
        return [
            Edit("src/click/core.py",
                 "        deprecated: bool | str = False,\n    ) -> None:\n        #: the name the command thinks it has.",
                 "replace",
                 "        deprecated: bool | str = False,\n        aliases: cabc.Sequence[str] | str | None = None,\n"
                 "    ) -> None:\n        #: the name the command thinks it has."),
            Edit("src/click/core.py",
                 "        self.hidden = hidden\n        self.deprecated = deprecated\n",
                 "after",
                 "\n        if isinstance(aliases, str):\n            aliases = (aliases,)\n\n"
                 "        #: Alternative names under which a :class:`Group` also resolves\n"
                 "        #: this command.\n"
                 "        self.aliases: tuple[str, ...] = tuple(aliases or ())\n"),
            Edit("src/click/core.py",
                 "        #: The registered subcommands by their exported names.\n        self.commands = commands\n",
                 "after",
                 "\n        #: Maps each registered alias to the primary name of its command.\n"
                 "        self._aliases: dict[str, str] = {}\n\n"
                 "        for cmd_name, cmd in commands.items():\n"
                 "            self._register_aliases(cmd_name, cmd)\n"),
            Edit("src/click/core.py",
                 "        _check_nested_chain(self, name, cmd, register=True)\n        self.commands[name] = cmd\n",
                 "replace",
                 "        _check_nested_chain(self, name, cmd, register=True)\n"
                 "        self._register_aliases(name, cmd)\n"
                 "        self.commands[name] = cmd\n"),
            Edit("src/click/core.py",
                 '        object if it exists or returns ``None``.\n        """\n        return self.commands.get(cmd_name)\n',
                 "replace",
                 '        object if it exists or returns ``None``.\n        """\n' + group_methods),
            Edit("src/click/core.py",
                 "            commands.append((subcommand, cmd))\n",
                 "replace",
                 "            commands.append((self._command_label(subcommand), cmd))\n"),
            Edit("src/click/core.py",
                 "        return cmd_name if cmd else None, cmd, args[1:]\n",
                 "replace",
                 "        if cmd is not None:\n"
                 "            cmd_name = getattr(self, \"_aliases\", {}).get(cmd_name, cmd_name)\n\n"
                 "        return cmd_name if cmd else None, cmd, args[1:]\n"),
        ]

    def tests(self, k: dict) -> str:
        _, example, _ = STYLES[k["style"]]
        rm_label = "remove (rm)" if k["style"] == "parens" else "remove, rm"
        return f'''import re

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
        click.echo(f"list all={{all_}} info={{ctx.info_name}} path={{ctx.command_path}}")

    @cli.command("remove", aliases="rm")
    @click.argument("name")
    def remove_cmd(name):
        """Remove a thing."""
        click.echo(f"removed {{name}}")

    @cli.command("sync")
    def sync_cmd():
        """Synchronise."""
        click.echo("synced")

    return cli


@pytest.mark.parametrize("token", ["list", "ls", "l"])
def test_invoke_through_alias_uses_primary_name(token):
    result = CliRunner().invoke(_cli(), [token, "--all"])
    assert result.exit_code == 0, result.output
    assert result.output == "list all=True info=list path=cli list\\n"


def test_single_string_alias_and_arguments():
    result = CliRunner().invoke(_cli(), ["rm", "foo"])
    assert result.exit_code == 0, result.output
    assert result.output == "removed foo\\n"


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
    assert re.search(r"^  {re.escape(example)}\\s+List things\\.$", out, re.M), out
    assert re.search(r"^  {re.escape(rm_label)}\\s+Remove a thing\\.$", out, re.M), out
    assert re.search(r"^  sync\\s+Synchronise\\.$", out, re.M), out
    assert not re.search(r"^  ls\\b", out, re.M)
    assert not re.search(r"^  rm\\b", out, re.M)


def test_help_columns_aligned_on_labels():
    out = CliRunner().invoke(_cli(), ["--help"]).output
    section = out.split("Commands:\\n", 1)[1]
    rows = [line for line in section.splitlines() if line.strip()]
    starts = {{line.index(text) for line, text in zip(rows, ["List things.", "Remove a thing.", "Synchronise."])}}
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
    assert CliRunner().invoke(group, ["st"]).output == "status!\\n"

    other = click.Group("h", commands=[status])
    assert CliRunner().invoke(other, ["st"]).output == "status!\\n"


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
    assert CliRunner().invoke(cli, ["ll"]).output == "new\\n"
'''
