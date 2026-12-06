"""Family: a new `click.Duration` parameter type (types subsystem, value parsing)."""

from __future__ import annotations

from ..blueprint import Blueprint, Edit

UNIT_SETS = {
    "ms-to-d": [("ms", 0.001), ("s", 1), ("m", 60), ("h", 3600), ("d", 86400)],
    "s-to-w": [("s", 1), ("m", 60), ("h", 3600), ("d", 86400), ("w", 604800)],
}
UNIT_WORDS = {"ms": "milliseconds", "s": "seconds", "m": "minutes", "h": "hours", "d": "days", "w": "weeks"}


class DurationBlueprint(Blueprint):
    def __init__(self) -> None:
        super().__init__(
            family="duration-type",
            title="Add a click.Duration parameter type",
            subsystem="click/types.py",
            interaction="value parsing + validation of user input",
            absent_patterns=[r"class Duration\b", r"\bDuration\b"],
            knob_space={"units": list(UNIT_SETS), "bound_wording": ["shorter-longer", "below-above"]},
        )

    # ------------------------------------------------------------------ spec
    def _msgs(self, k):
        if k["bound_wording"] == "shorter-longer":
            return ("is shorter than the minimum duration", "is longer than the maximum duration")
        return ("is below the minimum duration", "is above the maximum duration")

    def instruction(self, k: dict) -> str:
        units = UNIT_SETS[k["units"]]
        table = "\n".join(f"| `{u}` | {UNIT_WORDS[u]} |" for u, _ in units)
        lo, hi = self._msgs(k)
        largest = ", ".join(f"`{u}`" for u, _ in reversed(units))
        return f"""# Add a `click.Duration` parameter type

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
{table}

* A duration is one or more `<number><unit>` segments written **without spaces**, e.g.
  `90s`, `1h30m`, `2d4h`. Leading/trailing whitespace around the whole value is ignored.
* `<number>` is a non-negative integer or decimal with digits on both sides of the dot
  (`1.5h` is valid, `.5h`, `1.h` and `-5m` are not).
* Within one value every unit may appear at most once and segments must go from the
  largest unit to the smallest ({largest}). `30m1h` and `1h1h` are invalid.
* A bare number with no unit (e.g. `90`, `1.5`) is only valid when `default_unit` was
  given; it is then interpreted in that unit. Otherwise it is invalid.
* The result is the sum of all segments as a `datetime.timedelta`.
* If the value passed to `convert` is already a `datetime.timedelta` it is used as-is
  (bounds are still checked). This makes `default=timedelta(...)` work on options.

## Errors

Use the normal parameter-type failure mechanism (`self.fail(...)`, i.e. `BadParameter`) with
exactly these messages, where `{{value!r}}` is the repr of the original input value and the
bound is formatted with `str()` of the timedelta:

* invalid syntax or unsupported unit: `{{value!r}} is not a valid duration.`
* below `min`: `{{value!r}} {lo} {{min}}.`
* above `max`: `{{value!r}} {hi} {{max}}.`

For example, on the command line an invalid value produces
`Error: Invalid value for '--timeout': '1x' is not a valid duration.`
"""

    # ------------------------------------------------------------------ patch
    def edits(self, k: dict) -> list[Edit]:
        units = UNIT_SETS[k["units"]]
        lo, hi = self._msgs(k)
        unit_dict = "{" + ", ".join(f'"{u}": {f}' for u, f in units) + "}"
        cls = f'''class Duration(ParamType[timedelta]):
    """Convert a compact duration such as ``1h30m`` or ``90s`` into a
    :class:`datetime.timedelta`.

    :param min: Minimum accepted duration (inclusive).
    :param max: Maximum accepted duration (inclusive).
    :param default_unit: Unit used for bare numbers. If not given, bare
        numbers are rejected.
    """

    name = "duration"

    #: Supported units mapped to their length in seconds, largest last.
    units: t.ClassVar[dict[str, float]] = {unit_dict}

    def __init__(
        self,
        min: timedelta | None = None,
        max: timedelta | None = None,
        default_unit: str | None = None,
    ) -> None:
        if default_unit is not None and default_unit not in self.units:
            raise ValueError(f"Unknown default unit {{default_unit!r}}.")

        if min is not None and max is not None and min > max:
            raise ValueError("'min' must not be greater than 'max'.")

        self.min = min
        self.max = max
        self.default_unit = default_unit

    def to_info_dict(self) -> dict[str, t.Any]:
        info_dict = super().to_info_dict()
        info_dict.update(min=self.min, max=self.max, default_unit=self.default_unit)
        return info_dict

    def _parse(self, text: str) -> timedelta | None:
        text = text.strip().lower()

        if _DURATION_NUMBER.fullmatch(text):
            if self.default_unit is None:
                return None

            return timedelta(seconds=float(text) * self.units[self.default_unit])

        if not _DURATION_FULL.fullmatch(text):
            return None

        # Units are stored smallest first; segments must strictly descend.
        order = list(self.units)
        previous = len(order)
        total = timedelta(0)

        for number, unit in _DURATION_SEGMENT.findall(text):
            if unit not in self.units:
                return None

            index = order.index(unit)

            if index >= previous:
                return None

            previous = index
            total += timedelta(seconds=float(number) * self.units[unit])

        return total

    def convert(
        self, value: t.Any, param: Parameter | None, ctx: Context | None
    ) -> timedelta:
        if isinstance(value, timedelta):
            result = value
        else:
            parsed = self._parse(str(value))

            if parsed is None:
                self.fail(
                    _("{{value!r}} is not a valid duration.").format(value=value),
                    param,
                    ctx,
                )

            result = parsed

        if self.min is not None and result < self.min:
            self.fail(
                _("{{value!r}} {lo} {{min}}.").format(value=value, min=self.min),
                param,
                ctx,
            )

        if self.max is not None and result > self.max:
            self.fail(
                _("{{value!r}} {hi} {{max}}.").format(value=value, max=self.max),
                param,
                ctx,
            )

        return result

    def __repr__(self) -> str:
        return "Duration"


_DURATION_NUMBER = re.compile(r"\\d+(?:\\.\\d+)?")
_DURATION_SEGMENT = re.compile(r"(\\d+(?:\\.\\d+)?)([a-z]+)")
_DURATION_FULL = re.compile(r"(?:\\d+(?:\\.\\d+)?[a-z]+)+")


'''
        return [
            Edit("src/click/types.py", "import os\n", "after", "import re\n"),
            Edit("src/click/types.py", "from datetime import datetime\n", "after", "from datetime import timedelta\n"),
            Edit("src/click/types.py", "class _NumberParamTypeBase(", "before", cls),
            Edit("src/click/__init__.py", "from .types import DateTime as DateTime\n", "after",
                 "from .types import Duration as Duration\n"),
        ]

    # ------------------------------------------------------------------ tests
    def tests(self, k: dict) -> str:
        lo, hi = self._msgs(k)
        if k["units"] == "ms-to-d":
            valid = [
                ("90s", "seconds=90"), ("1h30m", "minutes=90"), ("2d4h", "days=2, hours=4"),
                ("1.5h", "minutes=90"), ("250ms", "milliseconds=250"), ("1m500ms", "seconds=60.5"),
                ("  45M ", "minutes=45"), ("1D2H3M4S", "days=1, hours=2, minutes=3, seconds=4"),
                ("0s", "0"),
            ]
            invalid = ["30m1h", "1h1h", "1h30", "h", "", "1 h", "-5m", "5y", "1w", "1.5.2h", ".5h", "1.h", "ms500"]
            small, small_bound, big, big_bound = "500ms", "seconds=1", "2h", "hours=1"
        else:
            valid = [
                ("90s", "seconds=90"), ("1h30m", "minutes=90"), ("2d4h", "days=2, hours=4"),
                ("1.5h", "minutes=90"), ("1w2d", "days=9"), ("3W", "weeks=3"),
                ("  45m ", "minutes=45"), ("1w1d1h1m1s", "weeks=1, days=1, hours=1, minutes=1, seconds=1"),
                ("0s", "0"),
            ]
            invalid = ["30m1h", "1h1h", "1h30", "h", "", "1 h", "-5m", "5y", "250ms", "1.5.2h", ".5h", "1.h", "2d1w"]
            small, small_bound, big, big_bound = "0s", "seconds=1", "2h", "hours=1"

        valid_src = ",\n".join(
            f"        ({t!r}, dt.timedelta({a}))" for t, a in valid
        )
        invalid_src = ", ".join(repr(x) for x in invalid)
        return f'''import datetime as dt

import pytest

import click
from click.testing import CliRunner


@pytest.mark.parametrize(
    ("text", "expected"),
    [
{valid_src},
    ],
)
def test_valid_durations(text, expected):
    assert click.Duration().convert(text, None, None) == expected


@pytest.mark.parametrize("text", [{invalid_src}])
def test_invalid_durations(text):
    with pytest.raises(click.BadParameter) as exc_info:
        click.Duration().convert(text, None, None)
    assert exc_info.value.message == f"{{text!r}} is not a valid duration."


def test_exported_from_click_and_types():
    assert click.Duration is click.types.Duration
    assert issubclass(click.Duration, click.ParamType)


def test_bare_number_needs_default_unit():
    with pytest.raises(click.BadParameter):
        click.Duration().convert("90", None, None)
    assert click.Duration(default_unit="m").convert("90", None, None) == dt.timedelta(minutes=90)
    assert click.Duration(default_unit="h").convert(" 1.5 ", None, None) == dt.timedelta(minutes=90)


def test_constructor_validation():
    with pytest.raises(ValueError):
        click.Duration(default_unit="y")
    with pytest.raises(ValueError):
        click.Duration(min=dt.timedelta(hours=2), max=dt.timedelta(hours=1))
    same = click.Duration(min=dt.timedelta(hours=1), max=dt.timedelta(hours=1))
    assert same.convert("60m", None, None) == dt.timedelta(hours=1)


def test_bounds_are_inclusive_and_reported():
    t = click.Duration(min=dt.timedelta({small_bound}), max=dt.timedelta({big_bound}))
    assert t.convert("1h", None, None) == dt.timedelta(hours=1)
    assert t.convert("1s", None, None) == dt.timedelta(seconds=1)
    with pytest.raises(click.BadParameter) as low:
        t.convert({small!r}, None, None)
    assert low.value.message == f"{{{small!r}!r}} {lo} {{dt.timedelta({small_bound})}}."
    with pytest.raises(click.BadParameter) as high:
        t.convert({big!r}, None, None)
    assert high.value.message == f"{{{big!r}!r}} {hi} {{dt.timedelta({big_bound})}}."


def test_timedelta_passthrough_and_bounds():
    t = click.Duration(max=dt.timedelta(minutes=10))
    value = dt.timedelta(minutes=5)
    assert t.convert(value, None, None) is value
    with pytest.raises(click.BadParameter):
        t.convert(dt.timedelta(minutes=11), None, None)


def _cli():
    @click.command()
    @click.option("--timeout", type=click.Duration(), default=dt.timedelta(minutes=5))
    @click.option("--retry", type=click.Duration(), default="1m30s")
    def cli(timeout, retry):
        click.echo(f"{{timeout.total_seconds()}} {{retry.total_seconds()}}")

    return cli


def test_command_line_conversion_and_defaults():
    runner = CliRunner()
    result = runner.invoke(_cli(), ["--timeout", "1h30m"])
    assert result.exit_code == 0, result.output
    assert result.output == "5400.0 90.0\\n"
    result = runner.invoke(_cli(), [])
    assert result.exit_code == 0, result.output
    assert result.output == "300.0 90.0\\n"


def test_command_line_error_message():
    result = CliRunner().invoke(_cli(), ["--timeout", "1x"])
    assert result.exit_code == 2
    assert "Invalid value for '--timeout': '1x' is not a valid duration." in result.output


def test_help_metavar_and_info_dict():
    result = CliRunner().invoke(_cli(), ["--help"])
    assert "--timeout DURATION" in result.output
    info = click.Duration(min=dt.timedelta(seconds=1), default_unit="s").to_info_dict()
    assert info["param_type"] == "Duration"
    assert info["name"] == "duration"
    assert info["min"] == dt.timedelta(seconds=1)
    assert info["max"] is None
    assert info["default_unit"] == "s"
'''
