import pytest


def test_r1_json_singleton_and_help():
    import click

    # Test that click.JSON and click.types.JSON are the same instance
    assert click.JSON is click.types.JSON

    # Test that the name is exactly "json"
    assert click.JSON.name == "json"

    # Test that the default metavar is "JSON" in help
    @click.command()
    @click.option("--data", type=click.JSON)
    def cli(data):
        pass

    result = click.testing.CliRunner().invoke(cli, ["--help"])
    assert "--data JSON" in result.output


def test_r1_json_metavar_override():
    import click

    # Test that explicit metavar overrides the default
    @click.command()
    @click.option("--data", type=click.JSON, metavar="MY_JSON")
    def cli(data):
        pass

    result = click.testing.CliRunner().invoke(cli, ["--help"])
    assert "--data MY_JSON" in result.output
    assert "--data JSON" not in result.output


def test_r2_valid_json_values():
    import click

    # Test various valid JSON values including edge cases
    test_cases = [
        ('[0, false, null, {"items": []}]', [0, False, None, {"items": []}]),
        ('{"enabled": true}', {"enabled": True}),
        ('""', ""),  # Empty string
        ('[]', []),  # Empty array
        ('{}', {}),  # Empty object
        ('null', None),  # JSON null
        ('false', False),  # JSON false
        ('0', 0),  # Zero
        ('-1', -1),  # Negative integer
        ('3.14', 3.14),  # Float
        (' " spaced " ', " spaced "),  # Leading/trailing whitespace
        ('{"a": "\\n\\t"}', {"a": "\n\t"}),  # Escaped characters
    ]

    for json_str, expected in test_cases:
        result = click.JSON.convert(json_str, None, None)
        assert result == expected


def test_r2_more_valid_json_edge_cases():
    import click

    # Additional valid JSON test cases
    test_cases = [
        ('[1, 2, 3]', [1, 2, 3]),  # Simple array
        ('true', True),  # Boolean true
        ('123.456', 123.456),  # Decimal number
        ('{"key": "value"}', {"key": "value"}),  # Simple object
        ('  [1,2,3]  ', [1, 2, 3]),  # Whitespace around value
    ]

    for json_str, expected in test_cases:
        result = click.JSON.convert(json_str, None, None)
        assert result == expected


def test_r3_option_callback_receives_decoded_value():
    import click
    from click.testing import CliRunner

    @click.command()
    @click.option("--data", type=click.JSON)
    def cli(data):
        click.echo(f"Type: {type(data).__name__}")
        click.echo(f"Value: {repr(data)}")

    runner = CliRunner()
    
    # Test with array
    result = runner.invoke(cli, ["--data", '[1, true, null]'])
    assert result.exit_code == 0
    assert "Type: list" in result.output
    assert "Value: [1, True, None]" in result.output
    
    # Test with object
    result = runner.invoke(cli, ["--data", '{"x": 42}'])
    assert result.exit_code == 0
    assert "Type: dict" in result.output
    assert "Value: {'x': 42}" in result.output


def test_r3_argument_callback_receives_decoded_value():
    import click
    from click.testing import CliRunner

    @click.command()
    @click.argument("data", type=click.JSON)
    def cli(data):
        click.echo(f"Type: {type(data).__name__}")
        click.echo(f"Value: {repr(data)}")

    runner = CliRunner()
    
    # Test with array argument
    result = runner.invoke(cli, ['[1, true, null]'])
    assert result.exit_code == 0
    assert "Type: list" in result.output
    assert "Value: [1, True, None]" in result.output
    
    # Test with object argument
    result = runner.invoke(cli, ['{"y": "test"}'])
    assert result.exit_code == 0
    assert "Type: dict" in result.output
    assert "Value: {'y': 'test'}" in result.output


def test_r4_string_default_decoding():
    import click
    from click.testing import CliRunner

    @click.command()
    @click.option("--data", type=click.JSON, default='{"enabled": true}')
    def cli(data):
        click.echo(repr(data))

    runner = CliRunner()
    
    # Test that default is decoded
    result = runner.invoke(cli, [])
    assert result.exit_code == 0
    assert result.output == "{'enabled': True}\n"


def test_r4_environment_variable_decoding():
    import click
    from click.testing import CliRunner

    @click.command()
    @click.option("--data", type=click.JSON, envvar="DATA")
    def cli(data):
        click.echo(repr(data))

    runner = CliRunner()
    
    # Test that environment variable is decoded as single JSON value
    result = runner.invoke(cli, [], env={"DATA": '[1, 2, "three"]'})
    assert result.exit_code == 0
    assert result.output == "[1, 2, 'three']\n"


def test_r5_json_decode_error_formatting():
    import click

    # Test that JSONDecodeError is converted to BadParameter with correct message
    with pytest.raises(click.BadParameter) as exc_info:
        click.JSON.convert("", None, None)
    
    expected_msg = "'' is not valid JSON: Expecting value: line 1 column 1 (char 0)"
    assert str(exc_info.value) == expected_msg
    assert exc_info.value.param is None
    assert exc_info.value.ctx is None


def test_r5_json_decode_error_with_context():
    import click
    from click.testing import CliRunner

    @click.command()
    @click.option('--data', type=click.JSON)
    def cli(data):
        pass

    runner = CliRunner()
    # This will properly test the error with real Click objects
    result = runner.invoke(cli, ['--data', ''])
    assert result.exit_code == 2
    assert "'' is not valid JSON: Expecting value: line 1 column 1 (char 0)" in result.output


def test_r6_cli_runner_invalid_json_exit_code_and_output():
    import click
    from click.testing import CliRunner

    @click.command()
    @click.option("--data", type=click.JSON)
    def cli(data):
        click.echo("Should not reach here")

    runner = CliRunner()
    
    # Test empty string
    result = runner.invoke(cli, ["--data", ""])
    assert result.exit_code == 2
    assert "Error: Invalid value for '--data':" in result.output
    assert "'' is not valid JSON: Expecting value: line 1 column 1 (char 0)" in result.output
    # Check that we get a SystemExit exception, which is normal for Click error handling
    assert isinstance(result.exception, SystemExit)
    assert result.exception.code == 2


def test_r6_cli_runner_multiline_invalid_json_position():
    import click
    from click.testing import CliRunner

    @click.command()
    @click.argument("data", type=click.JSON)
    def cli(data):
        click.echo("Should not reach here")

    runner = CliRunner()
    
    # Test multiline JSON with error on second line
    invalid_json = '[\n  x\n]'
    result = runner.invoke(cli, [invalid_json])
    assert result.exit_code == 2
    # For arguments, Click uses the metavar in error messages when no explicit name is provided
    assert "Error: Invalid value for 'JSON':" in result.output
    assert f"{invalid_json!r} is not valid JSON: Expecting value: line 2 column 3 (char 4)" in result.output
    # Check that we get a SystemExit exception, which is normal for Click error handling
    assert isinstance(result.exception, SystemExit)
    assert result.exception.code == 2


def test_r5_json_decode_error_preserves_param_and_ctx():
    import click

    # Test that BadParameter preserves the param and ctx passed to convert
    param = click.Option(['--data'], type=click.JSON)
    ctx = click.Context(click.Command('cli'))
    
    with pytest.raises(click.BadParameter) as exc_info:
        click.JSON.convert('', param, ctx)
    
    expected_msg = "'' is not valid JSON: Expecting value: line 1 column 1 (char 0)"
    assert str(exc_info.value) == expected_msg
    assert exc_info.value.param is param
    assert exc_info.value.ctx is ctx


def test_r5_json_decode_error_with_none_param_and_ctx():
    import click

    # Test that BadParameter correctly handles None param and ctx
    with pytest.raises(click.BadParameter) as exc_info:
        click.JSON.convert('', None, None)
    
    expected_msg = "'' is not valid JSON: Expecting value: line 1 column 1 (char 0)"
    assert str(exc_info.value) == expected_msg
    assert exc_info.value.param is None
    assert exc_info.value.ctx is None


def test_r6_cli_runner_invalid_json_with_param_ctx():
    import click
    from click.testing import CliRunner

    # Test full CLI flow preserves parameter context in error messages
    @click.command()
    @click.option('--data', type=click.JSON)
    def cli(data):
        pass

    runner = CliRunner()
    result = runner.invoke(cli, ['--data', ''])
    
    assert result.exit_code == 2
    assert "Error: Invalid value for '--data':" in result.output
    assert "'' is not valid JSON: Expecting value: line 1 column 1 (char 0)" in result.output
