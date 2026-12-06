import pytest


def test_r1_decorator_attaches_to_command():
    import click

    def validator(ctx, params):
        pass

    @click.constraint(validator)
    @click.command()
    def cli():
        pass

    assert hasattr(cli, "constraints")
    assert cli.constraints == [validator]


def test_r1_decorator_attaches_to_group():
    import click

    def validator(ctx, params):
        pass

    @click.constraint(validator)
    @click.group()
    def grp():
        pass

    assert hasattr(grp, "constraints")
    assert grp.constraints == [validator]


def test_r1_decorator_raises_typeerror_on_raw_function():
    import click

    def validator(ctx, params):
        pass

    with pytest.raises(TypeError):

        @click.constraint(validator)
        def plain_function():
            pass


def test_r1_decorator_raises_typeerror_on_non_command_object():
    import click

    def validator(ctx, params):
        pass

    with pytest.raises(TypeError):
        click.constraint(validator)("not a command")


def test_r2_params_contains_final_evaluated_params_with_defaults():
    import click
    from click.testing import CliRunner

    captured = {}

    def validator(ctx, params):
        captured["params"] = params

    @click.constraint(validator)
    @click.command()
    @click.option("--foo", default="default_foo")
    @click.option("--bar", default="default_bar")
    def cli(foo, bar):
        click.echo(f"foo={foo}, bar={bar}")

    runner = CliRunner()
    result = runner.invoke(cli, [])
    assert result.exit_code == 0
    assert captured["params"] == {"foo": "default_foo", "bar": "default_bar"}


def test_r2_params_includes_callback_modifications():
    import click
    from click.testing import CliRunner

    captured = {}

    def callback(ctx, param, value):
        return value.upper() if value else value

    def validator(ctx, params):
        captured["params"] = params

    @click.constraint(validator)
    @click.command()
    @click.option("--name", callback=callback)
    def cli(name):
        click.echo(f"name={name}")

    runner = CliRunner()
    result = runner.invoke(cli, ["--name", "hello"])
    assert result.exit_code == 0
    assert captured["params"] == {"name": "HELLO"}


def test_r3_usage_error_halts_execution():
    import click
    from click.testing import CliRunner

    callback_called = {"value": False}

    def validator(ctx, params):
        raise click.UsageError("Option --foo requires --bar.")

    @click.constraint(validator)
    @click.command()
    @click.option("--foo", is_flag=True)
    @click.option("--bar", is_flag=True)
    def cli(foo, bar):
        callback_called["value"] = True
        click.echo("Should not run")

    runner = CliRunner()
    result = runner.invoke(cli, ["--foo"])
    assert result.exit_code == 2
    assert callback_called["value"] is False


def test_r3_usage_error_exit_code_2():
    import click
    from click.testing import CliRunner

    def validator(ctx, params):
        raise click.UsageError("Mutually exclusive options used.")

    @click.constraint(validator)
    @click.command()
    @click.option("--json", is_flag=True)
    @click.option("--xml", is_flag=True)
    def cli(json, xml):
        click.echo("done")

    runner = CliRunner()
    result = runner.invoke(cli, ["--json", "--xml"])
    assert result.exit_code == 2


def test_r3_usage_error_prints_error_message():
    import click
    from click.testing import CliRunner

    def validator(ctx, params):
        raise click.UsageError("Cannot specify both --json and --csv.")

    @click.constraint(validator)
    @click.command()
    @click.option("--json", is_flag=True)
    @click.option("--csv", is_flag=True)
    def cli(json, csv):
        click.echo("done")

    runner = CliRunner()
    result = runner.invoke(cli, ["--json", "--csv"])
    assert "Error: Cannot specify both --json and --csv." in result.output


def test_r4_multiple_constraints_execute_in_order():
    import click
    from click.testing import CliRunner

    execution_order = []

    def validator1(ctx, params):
        execution_order.append("validator1")

    def validator2(ctx, params):
        execution_order.append("validator2")

    def validator3(ctx, params):
        execution_order.append("validator3")

    @click.constraint(validator1)
    @click.constraint(validator2)
    @click.constraint(validator3)
    @click.command()
    @click.option("--flag", is_flag=True)
    def cli(flag):
        execution_order.append("callback")

    runner = CliRunner()
    result = runner.invoke(cli, ["--flag"])
    assert result.exit_code == 0
    assert execution_order == ["validator1", "validator2", "validator3", "callback"]


def test_r4_first_error_stops_remaining_constraints():
    import click
    from click.testing import CliRunner

    execution_order = []

    def validator1(ctx, params):
        execution_order.append("validator1")

    def validator2(ctx, params):
        execution_order.append("validator2")
        raise click.UsageError("Stop here")

    def validator3(ctx, params):
        execution_order.append("validator3")

    @click.constraint(validator1)
    @click.constraint(validator2)
    @click.constraint(validator3)
    @click.command()
    @click.option("--flag", is_flag=True)
    def cli(flag):
        execution_order.append("callback")

    runner = CliRunner()
    result = runner.invoke(cli, ["--flag"])
    assert result.exit_code == 2
    assert execution_order == ["validator1", "validator2"]


def test_r5_group_constraints_run_before_subcommand():
    import click
    from click.testing import CliRunner

    execution_order = []

    def group_validator(ctx, params):
        execution_order.append("group_validator")

    def subcommand_validator(ctx, params):
        execution_order.append("subcommand_validator")

    @click.constraint(group_validator)
    @click.group()
    @click.option("--group-opt", default="group_default")
    def grp(group_opt):
        execution_order.append("group_callback")

    @click.constraint(subcommand_validator)
    @grp.command()
    @click.option("--sub-opt", default="sub_default")
    def sub(sub_opt):
        execution_order.append("sub_callback")

    runner = CliRunner()
    result = runner.invoke(grp, ["--group-opt", "group_val", "sub", "--sub-opt", "sub_val"])
    assert result.exit_code == 0
    assert execution_order == ["group_validator", "group_callback", "subcommand_validator", "sub_callback"]


def test_r5_group_constraints_run_before_group_callback():
    import click
    from click.testing import CliRunner

    execution_order = []

    def group_validator(ctx, params):
        execution_order.append("group_validator")

    @click.constraint(group_validator)
    @click.group()
    @click.option("--group-opt", default="group_default")
    def grp(group_opt):
        execution_order.append("group_callback")

    @grp.command()
    def sub():
        execution_order.append("sub_callback")

    runner = CliRunner()
    result = runner.invoke(grp, ["--group-opt", "group_val", "sub"])
    assert result.exit_code == 0
    assert execution_order == ["group_validator", "group_callback", "sub_callback"]


def test_r5_group_constraint_with_invoke_without_command():
    import click
    from click.testing import CliRunner

    execution_order = []

    def group_validator(ctx, params):
        execution_order.append("group_validator")

    @click.constraint(group_validator)
    @click.group(invoke_without_command=True)
    @click.option("--group-opt", default="group_default")
    def grp(group_opt):
        execution_order.append("group_callback")

    runner = CliRunner()
    result = runner.invoke(grp, ["--group-opt", "group_val"])
    assert result.exit_code == 0
    assert execution_order == ["group_validator", "group_callback"]


def test_r1_command_constructor_accepts_constraints():
    import click

    def validator(ctx, params):
        pass

    cmd = click.Command("test", constraints=[validator])
    assert cmd.constraints == [validator]


def test_r1_group_constructor_accepts_constraints():
    import click

    def validator(ctx, params):
        pass

    grp = click.Group("test", constraints=[validator])
    assert grp.constraints == [validator]


def test_r1_constraints_defaults_to_empty_list():
    import click

    cmd = click.Command("test")
    assert cmd.constraints == []

    grp = click.Group("test")
    assert grp.constraints == []


def test_r2_params_identical_to_ctx_params():
    import click
    from click.testing import CliRunner

    captured = {}

    def validator(ctx, params):
        captured["params"] = params
        captured["ctx_params"] = ctx.params

    @click.constraint(validator)
    @click.command()
    @click.option("--foo", default="default")
    def cli(foo):
        pass

    runner = CliRunner()
    result = runner.invoke(cli, [])
    assert result.exit_code == 0
    assert captured["params"] == captured["ctx_params"]


def test_r3_usage_error_message_formatted_with_context():
    import click
    from click.testing import CliRunner

    def validator(ctx, params):
        raise click.UsageError("Custom error message")

    @click.constraint(validator)
    @click.command()
    @click.option("--flag", is_flag=True)
    def cli(flag):
        pass

    runner = CliRunner()
    result = runner.invoke(cli, ["--flag"])
    assert result.exit_code == 2
    assert "Error: Custom error message" in result.output


def test_r4_constraints_on_group_and_subcommand_both_run():
    import click
    from click.testing import CliRunner

    execution_order = []

    def group_validator(ctx, params):
        execution_order.append("group_validator")

    def sub_validator(ctx, params):
        execution_order.append("sub_validator")

    @click.constraint(group_validator)
    @click.group()
    def grp():
        pass

    @click.constraint(sub_validator)
    @grp.command()
    def sub():
        execution_order.append("sub_callback")

    runner = CliRunner()
    result = runner.invoke(grp, ["sub"])
    assert result.exit_code == 0
    assert execution_order == ["group_validator", "sub_validator", "sub_callback"]


def test_r4_group_constraint_error_prevents_subcommand():
    import click
    from click.testing import CliRunner

    execution_order = []

    def group_validator(ctx, params):
        execution_order.append("group_validator")
        raise click.UsageError("Group constraint failed")

    def sub_validator(ctx, params):
        execution_order.append("sub_validator")

    @click.constraint(group_validator)
    @click.group()
    def grp():
        pass

    @click.constraint(sub_validator)
    @grp.command()
    def sub():
        execution_order.append("sub_callback")

    runner = CliRunner()
    result = runner.invoke(grp, ["sub"])
    assert result.exit_code == 2
    assert execution_order == ["group_validator"]


def test_r2_validator_receives_context():
    import click
    from click.testing import CliRunner

    captured = {}

    def validator(ctx, params):
        captured["ctx"] = ctx
        captured["params"] = params

    @click.constraint(validator)
    @click.command()
    @click.option("--foo", default="bar")
    def cli(foo):
        pass

    runner = CliRunner()
    result = runner.invoke(cli, [])
    assert result.exit_code == 0
    assert isinstance(captured["ctx"], click.Context)
    assert captured["params"] == {"foo": "bar"}


def test_r1_decorator_returns_same_command_object():
    import click

    def validator(ctx, params):
        pass

    @click.constraint(validator)
    @click.command()
    def cli():
        pass

    # The decorator should return the command object
    assert isinstance(cli, click.Command)


def test_r1_decorator_on_group_returns_same_group_object():
    import click

    def validator(ctx, params):
        pass

    @click.constraint(validator)
    @click.group()
    def grp():
        pass

    assert isinstance(grp, click.Group)


def test_r3_no_constraints_normal_execution():
    import click
    from click.testing import CliRunner

    @click.command()
    @click.option("--foo", default="bar")
    def cli(foo):
        click.echo(f"foo={foo}")

    runner = CliRunner()
    result = runner.invoke(cli, [])
    assert result.exit_code == 0
    assert result.output == "foo=bar\n"


def test_r5_group_constraint_with_chained_commands():
    import click
    from click.testing import CliRunner

    execution_order = []

    def group_validator(ctx, params):
        execution_order.append("group_validator")

    @click.constraint(group_validator)
    @click.group(chain=True)
    def grp():
        pass

    @grp.command()
    def cmd1():
        execution_order.append("cmd1")

    @grp.command()
    def cmd2():
        execution_order.append("cmd2")

    runner = CliRunner()
    result = runner.invoke(grp, ["cmd1", "cmd2"])
    assert result.exit_code == 0
    assert execution_order == ["group_validator", "cmd1", "cmd2"]


def test_r2_validator_can_access_and_modify_params():
    import click
    from click.testing import CliRunner

    def validator(ctx, params):
        # Validators can read params but modifications don't affect callback
        # (params is a copy or the same dict as ctx.params)
        params["extra"] = "added_by_validator"

    @click.constraint(validator)
    @click.command()
    @click.option("--foo", default="bar")
    def cli(foo, extra=None):
        click.echo(f"foo={foo}, extra={extra}")

    runner = CliRunner()
    result = runner.invoke(cli, [])
    assert result.exit_code == 0
    # The extra param is not in the command signature, so it won't be passed
    assert "foo=bar" in result.output


def test_r4_multiple_constraints_on_group():
    import click
    from click.testing import CliRunner

    execution_order = []

    def validator1(ctx, params):
        execution_order.append("validator1")

    def validator2(ctx, params):
        execution_order.append("validator2")

    @click.constraint(validator1)
    @click.constraint(validator2)
    @click.group()
    def grp():
        execution_order.append("group_callback")

    @grp.command()
    def sub():
        execution_order.append("sub_callback")

    runner = CliRunner()
    result = runner.invoke(grp, ["sub"])
    assert result.exit_code == 0
    assert execution_order == ["validator1", "validator2", "group_callback", "sub_callback"]


def test_r1_typeerror_message_mentions_command():
    import click

    def validator(ctx, params):
        pass

    with pytest.raises(TypeError) as exc_info:

        @click.constraint(validator)
        def plain_function():
            pass

    assert "Command" in str(exc_info.value) or "command" in str(exc_info.value).lower()


def test_r3_usage_error_from_validator_not_caught_by_command():
    import click
    from click.testing import CliRunner

    def validator(ctx, params):
        raise click.UsageError("Validation failed")

    @click.constraint(validator)
    @click.command()
    def cli():
        click.echo("should not run")

    runner = CliRunner()
    result = runner.invoke(cli, [])
    assert result.exit_code == 2
    assert "should not run" not in result.output
    assert "Error: Validation failed" in result.output


def test_r3_usage_error_shows_usage_hint_when_context_attached():
    """Test that UsageError from constraint includes command usage hint, proving ctx was attached."""
    import click
    from click.testing import CliRunner

    def validator(ctx, params):
        raise click.UsageError("Mutually exclusive options used")

    @click.constraint(validator)
    @click.command()
    @click.option("--json", is_flag=True)
    @click.option("--xml", is_flag=True)
    def cli(json, xml):
        click.echo("done")

    runner = CliRunner()
    result = runner.invoke(cli, ["--json", "--xml"])
    assert result.exit_code == 2
    # Full context formatting includes "Error: " prefix and usage hint
    assert "Error: Mutually exclusive options used" in result.output
    assert "Usage:" in result.output
    assert "cli" in result.output


def test_r3_group_constraint_error_shows_group_usage_hint():
    """Test that group constraint error includes group command usage hint."""
    import click
    from click.testing import CliRunner

    def validator(ctx, params):
        raise click.UsageError("Group validation failed")

    @click.constraint(validator)
    @click.group()
    def grp():
        pass

    @grp.command()
    def sub():
        pass

    runner = CliRunner()
    result = runner.invoke(grp, ["sub"])
    assert result.exit_code == 2
    assert "Error: Group validation failed" in result.output
    assert "Usage:" in result.output
    assert "grp" in result.output


