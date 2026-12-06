import pytest
import click
from click.testing import CliRunner


def test_r1_comma_separated_ints():
    @click.command()
    @click.argument("nums", type=int, separator=",")
    def cli(nums):
        click.echo(str(nums))

    runner = CliRunner()
    result = runner.invoke(cli, ["10,20,30"])
    assert result.exit_code == 0
    assert result.output.strip() == "[10, 20, 30]"


def test_r1_dash_separated_floats():
    @click.command()
    @click.argument("vals", type=float, separator="-")
    def cli(vals):
        click.echo(str(vals))

    runner = CliRunner()
    result = runner.invoke(cli, ["5.5-2.1-3.0"])
    assert result.exit_code == 0
    assert result.output.strip() == "[5.5, 2.1, 3.0]"


def test_r2_single_value_no_separator_match():
    @click.command()
    @click.argument("items", type=int, separator=",")
    def cli(items):
        click.echo(str(items))

    runner = CliRunner()
    result = runner.invoke(cli, ["100"])
    assert result.exit_code == 0
    assert result.output.strip() == "[100]"


def test_r2_single_string_no_separator():
    @click.command()
    @click.argument("words", type=str, separator=";")
    def cli(words):
        click.echo(str(words))

    runner = CliRunner()
    result = runner.invoke(cli, ["hello"])
    assert result.exit_code == 0
    assert result.output.strip() == "['hello']"


def test_r3_type_conversion_error_int():
    @click.command()
    @click.argument("items", type=int, separator=",")
    def cli(items):
        click.echo(str(items))

    runner = CliRunner()
    result = runner.invoke(cli, ["1,abc,3"])
    assert result.exit_code != 0
    assert "abc" in result.output
    assert "is not a valid int" in result.output


def test_r3_type_conversion_error_choice():
    @click.command()
    @click.argument("items", type=click.Choice(["a", "b"]), separator="|")
    def cli(items):
        click.echo(str(items))

    runner = CliRunner()
    result = runner.invoke(cli, ["a|z|b"])
    assert result.exit_code != 0
    assert "z" in result.output
    assert "is not a valid" in result.output


def test_r4_no_separator_standard_int():
    @click.command()
    @click.argument("items", type=int)
    def cli(items):
        click.echo(str(items))

    runner = CliRunner()
    result = runner.invoke(cli, ["1,2,3"])
    assert result.exit_code != 0


def test_r4_separator_none_behavior():
    @click.command()
    @click.argument("items", type=int, separator=None)
    def cli(items):
        click.echo(str(items))

    runner = CliRunner()
    result = runner.invoke(cli, ["42"])
    assert result.exit_code == 0
    assert result.output.strip() == "42"


def test_r5_empty_string_with_separator_optional():
    @click.command()
    @click.argument("items", type=str, separator=",", required=False)
    def cli(items):
        click.echo(repr(items))

    runner = CliRunner()
    result = runner.invoke(cli, [""])
    assert result.exit_code == 0
    assert result.output.strip() == "[]"


def test_r5_empty_string_with_separator_optional_pipe():
    @click.command()
    @click.argument("items", type=str, separator="|", required=False)
    def cli(items):
        click.echo(repr(items))

    runner = CliRunner()
    result = runner.invoke(cli, [""])
    assert result.exit_code == 0
    assert result.output.strip() == "[]"


def test_r6_multicharacter_separator():
    @click.command()
    @click.argument("items", type=str, separator="::")
    def cli(items):
        click.echo(str(items))

    runner = CliRunner()
    result = runner.invoke(cli, ["a::b::c"])
    assert result.exit_code == 0
    assert result.output.strip() == "['a', 'b', 'c']"


def test_r6_space_separator():
    @click.command()
    @click.argument("items", type=int, separator=" ")
    def cli(items):
        click.echo(str(items))

    runner = CliRunner()
    result = runner.invoke(cli, ["10 20 30"])
    assert result.exit_code == 0
    assert result.output.strip() == "[10, 20, 30]"
