import pytest


def test_r1_destination_name_lookup():
    import click

    # Create options and manually set their destination names
    first = click.Option(["--first"])
    first.name = "value"
    second = click.Option(["--second"])
    second.name = "value"
    arg = click.Argument(["value"])
    command = click.Command("demo", params=[first, second, arg])

    assert command.get_parameter("value") is first
    assert command.get_parameter("value") is not second


def test_r1_argument_destination_name_lookup():
    import click

    arg = click.Argument(["input_file"])
    command = click.Command("process", params=[arg])

    assert command.get_parameter("input_file") is arg


def test_r2_option_spelling_lookup():
    import click

    opt = click.Option(["--verbose/--quiet", "-v"], is_flag=True)
    command = click.Command("demo", params=[opt])

    assert command.get_parameter("--verbose") is opt
    assert command.get_parameter("--quiet") is opt
    assert command.get_parameter("-v") is opt


def test_r2_multiple_aliases_lookup():
    import click

    opt = click.Option(["--output", "-o", "--out"], default="result.txt")
    command = click.Command("save", params=[opt])

    assert command.get_parameter("--output") is opt
    assert command.get_parameter("-o") is opt
    assert command.get_parameter("--out") is opt


def test_r3_exact_string_matching():
    import click

    opt = click.Option(["--foo"])
    command = click.Command("demo", params=[opt])

    assert command.get_parameter("--fo") is None
    assert command.get_parameter("--FOO") is None
    assert command.get_parameter(" --foo") is None
    assert command.get_parameter("--foo ") is None
    assert command.get_parameter("--foo=value") is None
    assert command.get_parameter("") is None
    assert command.get_parameter("unknown") is None


def test_r3_case_sensitive_matching():
    import click

    opt = click.Option(["--Case-Sensitive"])
    command = click.Command("demo", params=[opt])

    assert command.get_parameter("--case-sensitive") is None
    assert command.get_parameter("--Case-Sensitive") is opt


def test_r4_no_automatic_help_exposure():
    import click

    command = click.Command("demo")

    assert command.get_parameter("--help") is None


def test_r4_explicit_help_still_found():
    import click

    help_opt = click.Option(["--help"])
    command = click.Command("demo", params=[help_opt])

    assert command.get_parameter("--help") is help_opt


def test_r5_non_string_raises_typeerror():
    import click

    command = click.Command("demo", params=[])

    with pytest.raises(TypeError):
        command.get_parameter(None)

    with pytest.raises(TypeError):
        command.get_parameter(1)


def test_r5_bytes_and_container_raises_typeerror():
    import click

    command = click.Command("demo", params=[])

    with pytest.raises(TypeError):
        command.get_parameter(b"--option")

    with pytest.raises(TypeError):
        command.get_parameter(["--option"])


def test_r6_readonly_no_side_effects_on_invoke():
    import click
    from click.testing import CliRunner

    @click.command()
    def cli():
        click.echo("ok")

    # Perform lookups before invocation
    cli.get_parameter("nonexistent")
    cli.get_parameter("--help")

    runner = CliRunner()
    result = runner.invoke(cli, [])

    assert result.exit_code == 0
    assert result.output == "ok\n"
    assert result.exception is None


def test_r6_readonly_no_side_effects_on_parsing():
    import click
    from click.testing import CliRunner

    @click.command()
    @click.option("--count", default=1)
    def cli(count):
        click.echo(f"Count: {count}")

    # Perform lookups
    param = cli.get_parameter("count")
    assert param is not None

    runner = CliRunner()
    result = runner.invoke(cli, ["--count", "3"])

    assert result.exit_code == 0
    assert result.output == "Count: 3\n"
    assert result.exception is None


def test_r4_no_fallback_to_help_option_attribute():
    import click

    c = click.Command("demo")
    c._help_option = c.get_help_option(click.Context(c))
    assert c.get_parameter("--help") is None


def test_r6_lookup_does_not_modify_parameter_attributes():
    import click
    from click.testing import CliRunner

    o = click.Option(["--verbose"], is_flag=True, help="verbose output")
    c = click.Command("demo", params=[o])
    c.get_parameter("verbose")

    # Check that the parameter's hidden attribute is not modified
    assert o.hidden is None or o.hidden is False

    # Check that help output still includes the option
    runner = CliRunner()
    result = runner.invoke(c, ["--help"])
    assert "--verbose" in result.output
    assert "verbose output" in result.output
