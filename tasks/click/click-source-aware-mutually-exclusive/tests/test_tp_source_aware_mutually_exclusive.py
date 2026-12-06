import pytest


def test_r1_zero_names():
    import click

    with pytest.raises(ValueError):
        click.mutually_exclusive()


def test_r1_repeated_names():
    import click

    with pytest.raises(ValueError):
        click.mutually_exclusive("output", "output")


def test_r2_unmatched_name_in_callback_form():
    import click

    with pytest.raises(ValueError):

        @click.command
        @click.option("--input-file")
        @click.mutually_exclusive("input_file", "input_url")
        def cli(input_file):
            pass


def test_r2_unmatched_name_in_command_form():
    import click

    @click.command
    @click.option("--input-file")
    def cli(input_file):
        pass

    with pytest.raises(ValueError):
        click.mutually_exclusive("input_file", "input_url")(cli)


def test_r3_all_defaults_allowed():
    import click
    from click.testing import CliRunner

    @click.command
    @click.option("--a", default="A")
    @click.option("--b", default="B")
    @click.mutually_exclusive("a", "b")
    def cli(a, b):
        click.echo(f"{a}|{b}")

    runner = CliRunner()
    result = runner.invoke(cli, [])
    assert result.exit_code == 0
    assert result.output == "A|B\n"


def test_r3_one_explicit_with_defaults():
    import click
    from click.testing import CliRunner

    @click.command
    @click.option("--a", default="A")
    @click.option("--b", default="B")
    @click.mutually_exclusive("a", "b")
    def cli(a, b):
        click.echo(f"{a}|{b}")

    runner = CliRunner()
    result = runner.invoke(cli, ["--a", "explicit"])
    assert result.exit_code == 0
    assert result.output == "explicit|B\n"


def test_r4_two_from_commandline():
    import click
    from click.testing import CliRunner

    @click.command
    @click.option("--first")
    @click.option("--second")
    @click.mutually_exclusive("first", "second")
    def cli(first, second):
        pass

    runner = CliRunner()
    result = runner.invoke(cli, ["--first", "1", "--second", "2"])
    assert result.exit_code == 2
    assert "Error: Mutually exclusive parameters: --first, --second\n" in result.output


def test_r4_three_mixed_sources():
    import click
    from click.testing import CliRunner
    import os

    @click.command
    @click.option("--first")
    @click.option("--second")
    @click.option("--third")
    @click.mutually_exclusive("first", "second", "third")
    def cli(first, second, third):
        pass

    runner = CliRunner()
    try:
        os.environ["SECOND"] = "env-value"
        result = runner.invoke(cli, ["--first", "cmd-value"], env={"SECOND": "env-value"})
        assert result.exit_code == 2
        assert "Error: Mutually exclusive parameters: --first, --second\n" in result.output
    finally:
        os.environ.pop("SECOND", None)


def test_r5_spec_order_not_declaration_order():
    import click
    from click.testing import CliRunner

    @click.command
    @click.option("--first")
    @click.option("--second")
    @click.option("--third")
    @click.mutually_exclusive("third", "first")  # Different from CLI order
    def cli(first, second, third):
        pass

    runner = CliRunner()
    result = runner.invoke(cli, ["--first", "1", "--third", "3"])
    assert result.exit_code == 2
    assert "Error: Mutually exclusive parameters: --third, --first\n" in result.output


def test_r5_more_than_two_conflicts():
    import click
    from click.testing import CliRunner

    @click.command
    @click.option("--first")
    @click.option("--second")
    @click.option("--third")
    @click.mutually_exclusive("first", "second", "third")
    def cli(first, second, third):
        pass

    runner = CliRunner()
    result = runner.invoke(cli, ["--first", "1", "--second", "2", "--third", "3"])
    assert result.exit_code == 2
    assert "Error: Mutually exclusive parameters: --first, --second, --third\n" in result.output


def test_r6_falsey_values_conflict():
    import click
    from click.testing import CliRunner

    @click.command
    @click.option("--first")
    @click.option("--second")
    @click.mutually_exclusive("first", "second")
    def cli(first, second):
        pass

    runner = CliRunner()
    result = runner.invoke(cli, ["--first", "0", "--second", "False"])
    assert result.exit_code == 2
    assert "Error: Mutually exclusive parameters: --first, --second\n" in result.output


def test_r6_default_values_do_not_conflict():
    import click
    from click.testing import CliRunner

    @click.command
    @click.option("--first", default=0)
    @click.option("--second", default=False)
    @click.mutually_exclusive("first", "second")
    def cli(first, second):
        click.echo(f"{first}|{second}")

    runner = CliRunner()
    result = runner.invoke(cli, [])
    assert result.exit_code == 0
    assert result.output == "0|False\n"


def test_r1_empty_string_name():
    import click

    with pytest.raises(ValueError):
        click.mutually_exclusive("output", "")


def test_r1_non_string_name():
    import click

    with pytest.raises(ValueError):
        click.mutually_exclusive("output", 123)


def test_r4_envvar_fallback_does_not_cause_false_conflict():
    import click
    from click.testing import CliRunner
    import os

    @click.command()
    @click.option("--a", default="A", envvar="A_REAL")
    @click.option("--b", default="B")
    @click.mutually_exclusive("a", "b")
    def cli(a, b):
        click.echo(f"{a}|{b}")

    runner = CliRunner()
    try:
        os.environ["A"] = "ignored"  # This should not affect parameter 'a'
        result = runner.invoke(cli, ["--b", "x"], env={"A": "ignored"})
        assert result.exit_code == 0
        assert result.output == "A|x\n"
    finally:
        os.environ.pop("A", None)


def test_r3_argument_with_default_and_option_supplied():
    import click
    from click.testing import CliRunner

    @click.command()
    @click.argument('input_file', default='default.txt')
    @click.option('--output-file')
    @click.mutually_exclusive('input_file', 'output_file')
    def cli(input_file, output_file):
        click.echo(f"{input_file}|{output_file}")

    runner = CliRunner()
    result = runner.invoke(cli, ['--output-file', 'out.txt'])
    assert result.exit_code == 0
    assert result.output == "default.txt|out.txt\n"


