<!-- SpecForge 1.0.0 | family=duration-type | seed=2 -->
You are working in a checkout of `pallets/click` (release 8.5.1, commit `cf19179e8e2fd54c601378cec9e0d21bb12b6fb1`) located at `/app`. The package source is in `src/click/`. Implement the feature described below. Keep all existing behaviour and the existing test-suite passing; do not edit existing tests.

# Add a `click.Duration` parameter type

CLI authors keep re-implementing "timeout"-style options by hand (`--timeout 1h30m`,
`--retry-after 250ms`). Add a built-in parameter type that turns a compact duration
string into a `datetime.timedelta`.

## Public API

* New class `Duration` in `click.types`, also exported as `click.Duration`.
* Constructor: `Duration(min=None, max=None, default_unit=None)`.
  * `min` / `max` are optional `datetime.timedelta` bounds, both **inclusive**.
  * `default_unit` is an optional unit name from the table below.
  * Raise `ValueError` if `default_unit` is not one of the supported units, or if both
    bounds are given and `min > max`.
* The type's `name` is `"duration"`, so options using it show the metavar `DURATION`
  in `--help` (e.g. `--timeout DURATION`).
* `to_info_dict()` must include, in addition to the base keys, `"min"`, `"max"` and
  `"default_unit"` with the values passed to the constructor.

## Accepted syntax

Supported units (case-insensitive):

| unit | meaning |
|------|---------|
| `ms` | milliseconds |
| `s` | seconds |
| `m` | minutes |
| `h` | hours |
| `d` | days |

* A duration is one or more `<number><unit>` segments written **without spaces**, e.g.
  `90s`, `1h30m`, `2d4h`. Leading/trailing whitespace around the whole value is ignored.
* `<number>` is a non-negative integer or decimal with digits on both sides of the dot
  (`1.5h` is valid, `.5h`, `1.h` and `-5m` are not).
* Within one value every unit may appear at most once and segments must go from the
  largest unit to the smallest (`d`, `h`, `m`, `s`, `ms`). `30m1h` and `1h1h` are invalid.
* A bare number with no unit (e.g. `90`, `1.5`) is only valid when `default_unit` was
  given; it is then interpreted in that unit. Otherwise it is invalid.
* The result is the sum of all segments as a `datetime.timedelta`.
* If the value passed to `convert` is already a `datetime.timedelta` it is used as-is
  (bounds are still checked). This makes `default=timedelta(...)` work on options.

## Errors

Use the normal parameter-type failure mechanism (`self.fail(...)`, i.e. `BadParameter`) with
exactly these messages, where `{value!r}` is the repr of the original input value and the
bound is formatted with `str()` of the timedelta:

* invalid syntax or unsupported unit: `{value!r} is not a valid duration.`
* below `min`: `{value!r} is shorter than the minimum duration {min}.`
* above `max`: `{value!r} is longer than the maximum duration {max}.`

For example, on the command line an invalid value produces
`Error: Invalid value for '--timeout': '1x' is not a valid duration.`
