<!-- SpecForge 1.0.0 | family=help-examples | seed=1 -->
You are working in a checkout of `pallets/click` (release 8.5.1, commit `cf19179e8e2fd54c601378cec9e0d21bb12b6fb1`) located at `/app`. The package source is in `src/click/`. Implement the feature described below. Keep all existing behaviour and the existing test-suite passing; do not edit existing tests.

# Usage examples in `--help`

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
* Otherwise write a section titled `Usage examples` (rendered as `Usage examples:` like the other help
  sections) using the formatter's section and definition-list helpers, exactly like the
  `Options:` section is written. Each row's first column is the command line prefixed with
  the two characters `> ` (`>` followed by one space), and the second column is the description
  (empty description -> the row shows only the command line).
* Inside the command line, every occurrence of the placeholder `{prog}` is replaced by
  `ctx.command_path` (e.g. `cli sub`) at render time. No other placeholder processing happens;
  other braces are left untouched.
