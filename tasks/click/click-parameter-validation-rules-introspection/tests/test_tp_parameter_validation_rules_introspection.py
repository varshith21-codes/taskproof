import pytest


def test_r1_returns_list_of_dicts_with_string_type_key():
    import click
    from click.testing import CliRunner

    @click.command()
    @click.option("--label", type=str, default="none")
    @click.option("--verbose", is_flag=True)
    def cli(label, verbose):
        click.echo(f"label={label} verbose={verbose}")

    result = CliRunner().invoke(cli, ["--label", "alpha"])
    assert result.exit_code == 0
    assert result.output == "label=alpha verbose=False\n"
    assert result.exception is None

    assert callable(click.Parameter.get_validation_rules)

    for param in cli.params:
        rules = param.get_validation_rules()
        assert isinstance(rules, list)
        assert rules
        for rule in rules:
            assert isinstance(rule, dict)
            assert "type" in rule
            assert isinstance(rule["type"], str)


def test_r1_method_takes_no_arguments_beyond_self():
    import inspect

    import click
    from click.testing import CliRunner

    @click.command()
    @click.option("--flag", is_flag=True)
    def cli(flag):
        click.echo("ok")

    result = CliRunner().invoke(cli, [])
    assert result.exit_code == 0
    assert result.output == "ok\n"
    assert result.exception is None

    param = cli.params[0]
    signature = inspect.signature(param.get_validation_rules)
    assert list(signature.parameters) == []
    with pytest.raises(TypeError):
        param.get_validation_rules("unexpected")


def test_r1_rule_order_is_consistent():
    import click
    from click.testing import CliRunner

    def identity(ctx, param, value):
        return value

    @click.command()
    @click.option(
        "--score",
        type=click.IntRange(1, 5),
        callback=identity,
        required=True,
        nargs=2,
    )
    def cli(score):
        click.echo(f"score={score}")

    result = CliRunner().invoke(cli, ["--score", "2", "4"])
    assert result.exit_code == 0
    assert result.output == "score=(2, 4)\n"
    assert result.exception is None

    param = cli.params[0]
    rule_types = [rule["type"] for rule in param.get_validation_rules()]
    assert rule_types == [
        "type",
        "range",
        "callback",
        "required",
        "nargs",
        "multiple",
    ]


def test_r2_type_rule_for_choice_includes_choices_and_case_sensitivity():
    import click
    from click.testing import CliRunner

    @click.command()
    @click.option(
        "--mode", type=click.Choice(["fast", "slow", "auto"], case_sensitive=False)
    )
    def cli(mode):
        click.echo(f"mode={mode}")

    result = CliRunner().invoke(cli, ["--mode", "auto"])
    assert result.exit_code == 0
    assert result.output == "mode=auto\n"
    assert result.exception is None

    param = cli.params[0]
    type_rule = next(r for r in param.get_validation_rules() if r["type"] == "type")
    assert type_rule["param_type"] == "Choice"
    assert type_rule["name"] == "choice"
    assert type_rule["choices"] == ["fast", "slow", "auto"]
    assert type_rule["case_sensitive"] is False


def test_r2_type_rule_for_int_param_type():
    import click
    from click.testing import CliRunner

    @click.command()
    @click.option("--quantity", type=int)
    def cli(quantity):
        click.echo(f"quantity={quantity}")

    result = CliRunner().invoke(cli, ["--quantity", "12"])
    assert result.exit_code == 0
    assert result.output == "quantity=12\n"
    assert result.exception is None

    param = cli.params[0]
    type_rule = next(r for r in param.get_validation_rules() if r["type"] == "type")
    assert type_rule["param_type"] == "Int"
    assert type_rule["name"] == param.type.name


def test_r2_type_rule_for_uuid_parameter_type():
    import click
    from click.testing import CliRunner

    @click.command()
    @click.option("--identifier", type=click.UUID)
    def cli(identifier):
        click.echo(f"identifier={identifier}")

    result = CliRunner().invoke(
        cli, ["--identifier", "12345678-1234-5678-1234-567812345678"]
    )
    assert result.exit_code == 0
    assert result.output == "identifier=12345678-1234-5678-1234-567812345678\n"
    assert result.exception is None

    param = cli.params[0]
    type_rule = next(r for r in param.get_validation_rules() if r["type"] == "type")
    assert type_rule["param_type"] == "UUID"
    assert type_rule["name"] == param.type.name


def test_r3_int_range_rule_reports_bounds_and_openness():
    import click
    from click.testing import CliRunner

    @click.command()
    @click.option("--level", type=click.IntRange(2, 20, min_open=True, max_open=False))
    def cli(level):
        click.echo(f"level={level}")

    result = CliRunner().invoke(cli, ["--level", "5"])
    assert result.exit_code == 0
    assert result.output == "level=5\n"
    assert result.exception is None

    param = cli.params[0]
    range_rule = next(r for r in param.get_validation_rules() if r["type"] == "range")
    assert range_rule["min"] == 2
    assert range_rule["max"] == 20
    assert range_rule["min_open"] is True
    assert range_rule["max_open"] is False


def test_r3_float_range_rule_reports_bounds_and_openness():
    import click
    from click.testing import CliRunner

    @click.command()
    @click.option(
        "--ratio", type=click.FloatRange(0.0, 1.5, min_open=False, max_open=True)
    )
    def cli(ratio):
        click.echo(f"ratio={ratio}")

    result = CliRunner().invoke(cli, ["--ratio", "0.5"])
    assert result.exit_code == 0
    assert result.output == "ratio=0.5\n"
    assert result.exception is None

    param = cli.params[0]
    range_rule = next(r for r in param.get_validation_rules() if r["type"] == "range")
    assert range_rule["min"] == 0.0
    assert range_rule["max"] == 1.5
    assert range_rule["min_open"] is False
    assert range_rule["max_open"] is True


def test_r3_unbounded_range_rule_has_none_bounds():
    import click
    from click.testing import CliRunner

    @click.command()
    @click.option("--amount", type=click.IntRange())
    def cli(amount):
        click.echo(f"amount={amount}")

    result = CliRunner().invoke(cli, ["--amount", "42"])
    assert result.exit_code == 0
    assert result.output == "amount=42\n"
    assert result.exception is None

    param = cli.params[0]
    range_rule = next(r for r in param.get_validation_rules() if r["type"] == "range")
    assert range_rule["min"] is None
    assert range_rule["max"] is None
    assert range_rule["min_open"] is False
    assert range_rule["max_open"] is False


def test_r4_path_rule_reflects_configuration(tmp_path):
    import click
    from click.testing import CliRunner

    target = tmp_path / "input.txt"
    target.write_text("data", encoding="utf-8")

    @click.command()
    @click.option(
        "--file",
        type=click.Path(
            exists=True,
            file_okay=True,
            dir_okay=False,
            readable=True,
            writable=False,
            resolve_path=False,
        ),
    )
    def cli(file):
        click.echo(f"file={file}")

    result = CliRunner().invoke(cli, ["--file", str(target)])
    assert result.exit_code == 0
    assert result.output == f"file={target}\n"
    assert result.exception is None

    param = cli.params[0]
    path_rule = next(r for r in param.get_validation_rules() if r["type"] == "path")
    assert path_rule["exists"] is True
    assert path_rule["file_okay"] is True
    assert path_rule["dir_okay"] is False
    assert path_rule["readable"] is True
    assert path_rule["writable"] is False
    assert path_rule["resolve_path"] is False


def test_r4_path_rule_reflects_default_configuration(tmp_path):
    import click
    from click.testing import CliRunner

    @click.command()
    @click.option("--path", type=click.Path())
    def cli(path):
        click.echo(f"path={path}")

    result = CliRunner().invoke(cli, ["--path", str(tmp_path)])
    assert result.exit_code == 0
    assert result.output == f"path={tmp_path}\n"
    assert result.exception is None

    param = cli.params[0]
    path_rule = next(r for r in param.get_validation_rules() if r["type"] == "path")
    assert path_rule["exists"] is False
    assert path_rule["file_okay"] is True
    assert path_rule["dir_okay"] is True
    assert path_rule["readable"] is True
    assert path_rule["writable"] is False
    assert path_rule["resolve_path"] is False


def test_r5_callback_rule_present_when_callback_is_configured():
    import click
    from click.testing import CliRunner

    def double(ctx, param, value):
        return value * 2

    @click.command()
    @click.option("--count", type=int, callback=double)
    def cli(count):
        click.echo(f"count={count}")

    result = CliRunner().invoke(cli, ["--count", "4"])
    assert result.exit_code == 0
    assert result.output == "count=8\n"
    assert result.exception is None

    param = cli.params[0]
    callback_rules = [r for r in param.get_validation_rules() if r["type"] == "callback"]
    assert len(callback_rules) == 1
    assert callback_rules[0]["has_callback"] is True


def test_r5_no_callback_rule_when_callback_is_none():
    import click
    from click.testing import CliRunner

    @click.command()
    @click.option("--name", default="x")
    def cli(name):
        click.echo(f"name={name}")

    result = CliRunner().invoke(cli, [])
    assert result.exit_code == 0
    assert result.output == "name=x\n"
    assert result.exception is None

    param = cli.params[0]
    rules = param.get_validation_rules()
    assert all(rule["type"] != "callback" for rule in rules)


def test_r6_required_rule_reflects_required_true():
    import click
    from click.testing import CliRunner

    @click.command()
    @click.option("--needed", required=True)
    def cli(needed):
        click.echo(f"needed={needed}")

    result = CliRunner().invoke(cli, ["--needed", "yes"])
    assert result.exit_code == 0
    assert result.output == "needed=yes\n"
    assert result.exception is None

    param = cli.params[0]
    required_rule = next(
        r for r in param.get_validation_rules() if r["type"] == "required"
    )
    assert required_rule["required"] is True


def test_r6_required_rule_reflects_required_false():
    import click
    from click.testing import CliRunner

    @click.command()
    @click.option("--optional", required=False, default="fallback")
    def cli(optional):
        click.echo(f"optional={optional}")

    result = CliRunner().invoke(cli, [])
    assert result.exit_code == 0
    assert result.output == "optional=fallback\n"
    assert result.exception is None

    param = cli.params[0]
    required_rule = next(
        r for r in param.get_validation_rules() if r["type"] == "required"
    )
    assert required_rule["required"] is False


def test_r6_nargs_rule_present_when_nargs_is_configured():
    import click
    from click.testing import CliRunner

    @click.command()
    @click.option("--triple", nargs=3)
    def cli(triple):
        click.echo(f"triple={triple}")

    result = CliRunner().invoke(cli, ["--triple", "a", "b", "c"])
    assert result.exit_code == 0
    assert result.output == "triple=('a', 'b', 'c')\n"
    assert result.exception is None

    param = cli.params[0]
    nargs_rule = next(r for r in param.get_validation_rules() if r["type"] == "nargs")
    assert nargs_rule["nargs"] == 3


def test_r6_no_nargs_rule_when_nargs_is_none():
    import click
    from click.testing import CliRunner

    @click.command()
    @click.option("--single", default="x")
    def cli(single):
        click.echo(f"single={single}")

    result = CliRunner().invoke(cli, [])
    assert result.exit_code == 0
    assert result.output == "single=x\n"
    assert result.exception is None

    param = cli.params[0]
    rules = param.get_validation_rules()
    assert all(rule["type"] != "nargs" for rule in rules)


def test_r6_multiple_rule_reflects_multiple_true():
    import click
    from click.testing import CliRunner

    @click.command()
    @click.option("--tag", multiple=True)
    def cli(tag):
        click.echo(f"tags={','.join(tag)}")

    result = CliRunner().invoke(cli, ["--tag", "x", "--tag", "y"])
    assert result.exit_code == 0
    assert result.output == "tags=x,y\n"
    assert result.exception is None

    param = cli.params[0]
    multiple_rule = next(
        r for r in param.get_validation_rules() if r["type"] == "multiple"
    )
    assert multiple_rule["multiple"] is True


def test_r6_multiple_rule_reflects_multiple_false():
    import click
    from click.testing import CliRunner

    @click.command()
    @click.option("--single", default="x")
    def cli(single):
        click.echo(f"single={single}")

    result = CliRunner().invoke(cli, [])
    assert result.exit_code == 0
    assert result.output == "single=x\n"
    assert result.exception is None

    param = cli.params[0]
    multiple_rule = next(
        r for r in param.get_validation_rules() if r["type"] == "multiple"
    )
    assert multiple_rule["multiple"] is False


def test_r6_required_option_missing_is_usage_error():
    import click
    from click.testing import CliRunner

    @click.command()
    @click.option("--needed", required=True)
    def cli(needed):
        click.echo(f"needed={needed}")

    result = CliRunner().invoke(cli, [])
    assert result.exit_code == 2
    assert "Error:" in result.output
    assert result.exception is not None

    param = cli.params[0]
    required_rule = next(
        r for r in param.get_validation_rules() if r["type"] == "required"
    )
    assert required_rule["required"] is True


def test_r6_composite_type_nargs_omitted():
    import click
    from click.testing import CliRunner

    class CompositeParamType(click.ParamType):
        name = "composite"
        is_composite = True
        arity = 2

        def convert(self, value, param, ctx):
            return value

    @click.command()
    @click.option("--pair", type=CompositeParamType())
    def cli(pair):
        click.echo("ok")

    result = CliRunner().invoke(cli, ["--pair", "a", "b"])
    assert result.exit_code == 0
    assert result.output == "ok\n"
    assert result.exception is None

    param = cli.params[0]
    rules = param.get_validation_rules()
    assert all(rule["type"] != "nargs" for rule in rules)
