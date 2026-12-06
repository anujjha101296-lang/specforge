import datetime as dt

import pytest

import click
from click.testing import CliRunner


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ('90s', dt.timedelta(seconds=90)),
        ('1h30m', dt.timedelta(minutes=90)),
        ('2d4h', dt.timedelta(days=2, hours=4)),
        ('1.5h', dt.timedelta(minutes=90)),
        ('250ms', dt.timedelta(milliseconds=250)),
        ('1m500ms', dt.timedelta(seconds=60.5)),
        ('  45M ', dt.timedelta(minutes=45)),
        ('1D2H3M4S', dt.timedelta(days=1, hours=2, minutes=3, seconds=4)),
        ('0s', dt.timedelta(0)),
    ],
)
def test_valid_durations(text, expected):
    assert click.Duration().convert(text, None, None) == expected


@pytest.mark.parametrize("text", ['30m1h', '1h1h', '1h30', 'h', '', '1 h', '-5m', '5y', '1w', '1.5.2h', '.5h', '1.h', 'ms500'])
def test_invalid_durations(text):
    with pytest.raises(click.BadParameter) as exc_info:
        click.Duration().convert(text, None, None)
    assert exc_info.value.message == f"{text!r} is not a valid duration."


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
    t = click.Duration(min=dt.timedelta(seconds=1), max=dt.timedelta(hours=1))
    assert t.convert("1h", None, None) == dt.timedelta(hours=1)
    assert t.convert("1s", None, None) == dt.timedelta(seconds=1)
    with pytest.raises(click.BadParameter) as low:
        t.convert('500ms', None, None)
    assert low.value.message == f"{'500ms'!r} is shorter than the minimum duration {dt.timedelta(seconds=1)}."
    with pytest.raises(click.BadParameter) as high:
        t.convert('2h', None, None)
    assert high.value.message == f"{'2h'!r} is longer than the maximum duration {dt.timedelta(hours=1)}."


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
        click.echo(f"{timeout.total_seconds()} {retry.total_seconds()}")

    return cli


def test_command_line_conversion_and_defaults():
    runner = CliRunner()
    result = runner.invoke(_cli(), ["--timeout", "1h30m"])
    assert result.exit_code == 0, result.output
    assert result.output == "5400.0 90.0\n"
    result = runner.invoke(_cli(), [])
    assert result.exit_code == 0, result.output
    assert result.output == "300.0 90.0\n"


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
