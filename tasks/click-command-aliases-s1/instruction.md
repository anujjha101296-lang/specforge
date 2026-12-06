<!-- SpecForge 1.0.0 | family=command-aliases | seed=1 -->
You are working in a checkout of `pallets/click` (release 8.5.1, commit `cf19179e8e2fd54c601378cec9e0d21bb12b6fb1`) located at `/app`. The package source is in `src/click/`. Implement the feature described below. Keep all existing behaviour and the existing test-suite passing; do not edit existing tests.

# Command aliases for groups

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
formatted as `<name> (<alias1>, <alias2>)`, e.g. `list (ls, l)`. Commands without aliases are listed unchanged. The
column width is computed from these labels the same way it is computed from plain names today.
