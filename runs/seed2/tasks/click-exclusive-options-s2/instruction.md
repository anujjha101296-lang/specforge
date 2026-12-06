<!-- SpecForge 1.0.0 | family=exclusive-options | seed=2 -->
You are working in a checkout of `pallets/click` (release 8.5.1, commit `cf19179e8e2fd54c601378cec9e0d21bb12b6fb1`) located at `/app`. The package source is in `src/click/`. Implement the feature described below. Keep all existing behaviour and the existing test-suite passing; do not edit existing tests.

# Mutually exclusive options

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

* An option is *explicitly provided* when its value was given on the **command line** or taken from an **environment variable** (`ParameterSource.COMMANDLINE` or `ParameterSource.ENVIRONMENT`).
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
