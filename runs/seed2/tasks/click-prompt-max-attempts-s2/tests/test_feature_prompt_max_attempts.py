import pytest

import click
from click.testing import CliRunner


def _age_cli(**kwargs):
    @click.command()
    def cli():
        click.echo(f"age={click.prompt('Age', type=int, **kwargs)}")

    return cli


def test_aborts_after_max_attempts():
    result = CliRunner().invoke(_age_cli(max_attempts=2), input="x\ny\n7\n")
    assert result.exit_code == 1
    assert "Error: 'x' is not a valid integer." in result.output
    assert "Error: 'y' is not a valid integer." in result.output
    assert "\nError: Maximum number of attempts (2) exceeded.\nAborted!\n" in result.output
    assert "age=" not in result.output
    assert result.output.index("'y' is not a valid") < result.output.index("Maximum number")


def test_success_before_limit():
    result = CliRunner().invoke(_age_cli(max_attempts=2), input="x\n5\n")
    assert result.exit_code == 0, result.output
    assert result.output.endswith("age=5\n")
    assert "Maximum number of attempts" not in result.output


def test_single_attempt():
    result = CliRunner().invoke(_age_cli(max_attempts=1), input="x\n5\n")
    assert result.exit_code == 1
    assert "Error: Maximum number of attempts (1) exceeded." in result.output


def test_unlimited_by_default():
    result = CliRunner().invoke(_age_cli(), input="a\nb\nc\nd\ne\n9\n")
    assert result.exit_code == 0, result.output
    assert result.output.endswith("age=9\n")


def test_empty_input_is_not_an_attempt():
    result = CliRunner().invoke(_age_cli(max_attempts=2), input="\n\n\nx\n7\n")
    assert result.exit_code == 0, result.output
    assert result.output.endswith("age=7\n")


@pytest.mark.parametrize("bad", [0, -1])
def test_invalid_max_attempts(bad):
    with pytest.raises(ValueError):
        click.prompt("Age", type=int, max_attempts=bad)


def test_message_goes_to_stderr_when_err():
    @click.command()
    def cli():
        click.prompt("Age", type=int, err=True, max_attempts=1)

    result = CliRunner().invoke(cli, input="x\n")
    assert result.exit_code == 1
    assert "\nError: Maximum number of attempts (1) exceeded.\n" in result.stderr
    assert "Maximum number of attempts" not in result.stdout


def test_confirmation_mismatch_does_not_count():
    @click.command()
    def cli():
        click.echo(click.prompt("Pin", confirmation_prompt=True, max_attempts=2))

    result = CliRunner().invoke(cli, input="a\nb\nc\nd\ne\ne\n")
    assert result.exit_code == 0, result.output
    assert result.output.count("Error: The two entered values do not match.") == 2
    assert result.output.endswith("e\n")
    assert "Maximum number of attempts" not in result.output


def test_option_prompt_max_attempts():
    @click.command()
    @click.option("--age", type=int, prompt=True, prompt_max_attempts=2)
    def cli(age):
        click.echo(f"age={age}")

    runner = CliRunner()
    result = runner.invoke(cli, input="x\ny\n3\n")
    assert result.exit_code == 1
    assert "Error: Maximum number of attempts (2) exceeded." in result.output
    result = runner.invoke(cli, input="x\n3\n")
    assert result.exit_code == 0, result.output
    assert result.output.endswith("age=3\n")
    assert click.Option(["--n"], prompt=True, prompt_max_attempts=4).prompt_max_attempts == 4
    assert click.Option(["--n"]).prompt_max_attempts is None
