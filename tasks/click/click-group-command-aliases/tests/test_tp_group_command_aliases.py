import pytest
import click


def test_r1_init_explicit():
    g = click.Group(aliases={"l": "list"})
    assert g.aliases == {"l": "list"}
    g.aliases["s"] = "show"
    assert "s" in g.aliases


def test_r1_init_none():
    g = click.Group(aliases=None)
    assert isinstance(g.aliases, dict)
    assert len(g.aliases) == 0


def test_r2_add_alias_new():
    g = click.Group()
    g.add_alias("st", "status")
    assert g.aliases["st"] == "status"


def test_r2_add_alias_conflict():
    g = click.Group()
    g.add_alias("st", "status")
    with pytest.raises(click.UsageError) as exc:
        g.add_alias("st", "stat")
    assert "Alias 'st' already exists for command 'status'." in str(exc.value)


def test_r2_add_alias_same():
    g = click.Group()
    g.add_alias("st", "status")
    g.add_alias("st", "status")
    assert g.aliases["st"] == "status"


def test_r3_get_command_alias():
    @click.command()
    def mycmd():
        pass

    g = click.Group(commands={"mycmd": mycmd}, aliases={"mc": "mycmd"})
    ctx = click.Context(g)
    assert g.get_command(ctx, "mc") is mycmd
    assert g.get_command(ctx, "mycmd") is mycmd
    assert "mycmd" in g.commands


def test_r3_get_command_missing():
    g = click.Group(aliases={"mc": "mycmd"})
    ctx = click.Context(g)
    assert g.get_command(ctx, "unknown") is None


def test_r4_resolve_command_alias():
    @click.command()
    def mycmd():
        pass

    g = click.Group(commands={"mycmd": mycmd}, aliases={"mc": "mycmd"})
    ctx = click.Context(g)
    args = ["mc", "extra"]
    res_name, res_cmd, res_args = g.resolve_command(ctx, args)
    assert res_name == "mycmd"
    assert res_cmd is mycmd
    assert res_args == ["extra"]
    assert args == ["mc", "extra"]


def test_r4_resolve_command_fallback():
    @click.command()
    def mycmd():
        pass

    g = click.Group(commands={"mycmd": mycmd})
    ctx = click.Context(g)
    res_name, res_cmd, res_args = g.resolve_command(ctx, ["mycmd", "arg"])
    assert res_name == "mycmd"
    assert res_cmd is mycmd
    assert res_args == ["arg"]


def test_r5_list_commands_sorted_canonical_only():
    @click.command()
    def b_cmd():
        pass

    @click.command()
    def a_cmd():
        pass

    g = click.Group(commands={"b": b_cmd, "a": a_cmd}, aliases={"alias_b": "b"})
    ctx = click.Context(g)
    assert g.list_commands(ctx) == ["a", "b"]


def test_r5_list_commands_empty():
    g = click.Group(aliases={"foo": "bar"})
    ctx = click.Context(g)
    assert g.list_commands(ctx) == []


def test_r6_format_commands_shows_alias_help():
    @click.command(help="Do stuff")
    def do_stuff():
        pass

    g = click.Group(commands={"do-stuff": do_stuff}, aliases={"ds": "do-stuff"})
    ctx = click.Context(g)
    formatter = click.HelpFormatter()
    g.format_commands(ctx, formatter)
    output = formatter.getvalue()
    assert "do-stuff" in output
    assert "ds (alias for do-stuff)" in output


def test_r6_format_commands_hides_hidden():
    @click.command(hidden=True)
    def secret():
        pass

    g = click.Group(commands={"secret": secret}, aliases={"sec": "secret"})
    ctx = click.Context(g)
    formatter = click.HelpFormatter()
    g.format_commands(ctx, formatter)
    output = formatter.getvalue()
    assert "secret" not in output
    assert "sec" not in output


def test_r6_format_commands_alias_column_width():
    import click

    @click.command(help="Canonical help")
    def cmd():
        pass

    g = click.Group(commands={"a": cmd}, aliases={"very-long-alias-name": "a"})
    ctx = click.Context(g)
    formatter = click.HelpFormatter(width=80)
    g.format_commands(ctx, formatter)
    output = formatter.getvalue()

    lines = output.splitlines()
    canonical_line = next(line for line in lines if "Canonical help" in line)
    alias_line = next(line for line in lines if "(alias for a)" in line)

    # The alias help text starts with the alias name, so the last occurrence of
    # the alias name marks the beginning of the help column.
    canonical_help_col = canonical_line.index("Canonical help")
    alias_help_col = alias_line.rindex("very-long-alias-name")

    # The long alias must be taken into account when computing the column
    # width, otherwise the canonical command's help is not aligned with the
    # alias row's help.
    assert canonical_help_col == alias_help_col
    assert canonical_help_col >= len("very-long-alias-name") + 2


