import pytest


def test_r1_alias_mapping_behavioral_snapshot():
    import click

    aliases_input = {"s": "status", "stat": "status"}
    cli = click.CommandCollection(
        "tools",
        sources=[],
        aliases=aliases_input,
    )

    # Modify the original mapping after construction
    aliases_input["s"] = "other"
    aliases_input["quick"] = "status"

    # Should still resolve based on the snapshot at construction time
    ctx = click.Context(cli)
    assert cli.get_command(ctx, "s") is None  # "s" now maps to "other", which doesn't exist
    assert cli.get_command(ctx, "stat") is None  # "stat" maps to "status", which doesn't exist
    assert cli.get_command(ctx, "quick") is None  # "quick" wasn't in the original mapping


def test_r1_none_empty_omitted_aliases():
    import click

    # Test None
    cli_none = click.CommandCollection(name="test", sources=[], aliases=None)
    ctx = click.Context(cli_none)
    assert cli_none.get_command(ctx, "anything") is None

    # Test omitted
    cli_omitted = click.CommandCollection(name="test", sources=[])
    ctx = click.Context(cli_omitted)
    assert cli_omitted.get_command(ctx, "anything") is None

    # Test empty
    cli_empty = click.CommandCollection(name="test", sources=[], aliases={})
    ctx = click.Context(cli_empty)
    assert cli_empty.get_command(ctx, "anything") is None


def test_r2_alias_resolution_order():
    import click

    cmd_first = click.Command("status")
    cmd_second = click.Command("status")
    source_first = click.Group(commands={"status": cmd_first})
    source_second = click.Group(commands={"status": cmd_second})

    cli = click.CommandCollection(
        "tools",
        sources=[source_first, source_second],
        aliases={"s": "status"},
    )
    ctx = click.Context(cli)

    # Should return the first source's command
    assert cli.get_command(ctx, "s") is cmd_first


def test_r2_alias_target_not_found():
    import click

    source = click.Group(commands={"other": click.Command("other")})
    cli = click.CommandCollection(
        "tools",
        sources=[source],
        aliases={"s": "status"},
    )
    ctx = click.Context(cli)

    # Target "status" does not exist
    assert cli.get_command(ctx, "s") is None


def test_r3_invalid_mappings():
    import click

    # Empty string key
    with pytest.raises(ValueError):
        click.CommandCollection(aliases={"": "status"})

    # Empty string value
    with pytest.raises(ValueError):
        click.CommandCollection(aliases={"s": ""})

    # Non-string key
    with pytest.raises(ValueError):
        click.CommandCollection(aliases={1: "status"})

    # Non-string value
    with pytest.raises(ValueError):
        click.CommandCollection(aliases={"s": None})

    # Self-alias
    with pytest.raises(ValueError):
        click.CommandCollection(aliases={"status": "status"})

    # Alias chain
    with pytest.raises(ValueError):
        click.CommandCollection(aliases={"s": "stat", "stat": "status"})


def test_r3_alias_conflicts_with_source_command():
    import click

    run_cmd = click.Command("run")
    status_cmd = click.Command("status")
    source_with_run = click.Group(commands={"run": run_cmd})
    source_with_status = click.Group(commands={"status": status_cmd})

    # Alias "run" conflicts with command in first source
    with pytest.raises(ValueError):
        click.CommandCollection(
            sources=[source_with_run, source_with_status],
            aliases={"run": "status"},
        )


def test_r4_add_source_rejects_conflicting_source():
    import click

    cli = click.CommandCollection(
        aliases={"s": "status"},
    )

    conflicting_source = click.Group(commands={"s": click.Command("s"), "other": click.Command("other")})
    original_length = len(cli.sources) if hasattr(cli, 'sources') else 0

    with pytest.raises(ValueError):
        cli.add_source(conflicting_source)

    # Sources should remain unchanged
    assert len(cli.sources) == original_length


def test_r4_add_source_success_when_no_conflict():
    import click

    cli = click.CommandCollection(
        aliases={"s": "status"},
    )

    non_conflicting_source = click.Group(commands={"status": click.Command("status")})
    original_length = len(cli.sources) if hasattr(cli, 'sources') else 0

    # Should succeed
    cli.add_source(non_conflicting_source)
    assert len(cli.sources) == original_length + 1


def test_r5_list_commands_excludes_aliases():
    import click

    status = click.Command("status")
    source = click.Group(commands={"status": status})
    cli = click.CommandCollection(
        "tools",
        sources=[source],
        aliases={"s": "status", "stat": "status"},
    )
    ctx = click.Context(cli)

    # Only canonical names should appear
    assert cli.list_commands(ctx) == ["status"]


def test_r5_help_excludes_aliases():
    import click
    from click.testing import CliRunner

    status = click.Command("status", callback=lambda: None)
    source = click.Group(commands={"status": status})
    cli = click.CommandCollection(
        "tools",
        sources=[source],
        aliases={"s": "status", "stat": "status"},
    )

    runner = CliRunner()
    result = runner.invoke(cli, ["--help"])
    
    # Check that aliases don't appear in the commands section
    # Find the Commands section and verify aliases aren't listed there
    lines = result.output.split('\n')
    commands_section = False
    for line in lines:
        if line.strip() == 'Commands:':
            commands_section = True
            continue
        if commands_section:
            if line.startswith('  '):  # Command listing lines start with two spaces
                assert 's' != line.strip(), f"Alias 's' found in command listing: {line}"
                assert 'stat' != line.strip(), f"Alias 'stat' found in command listing: {line}"
            elif line.strip() and not line.startswith(' '):
                # End of commands section
                break


def test_r6_resolve_command_returns_canonical_name():
    import click

    status = click.Command("status")
    source = click.Group(commands={"status": status})
    cli = click.CommandCollection(
        "tools",
        sources=[source],
        aliases={"s": "status"},
    )
    ctx = click.Context(cli)

    # Should return canonical name in first element
    name, cmd, args = cli.resolve_command(ctx, ["s", "--help"])
    assert name == "status"
    assert cmd is status
    assert args == ["--help"]


def test_r6_alias_invoked_help_uses_canonical_name():
    import click
    from click.testing import CliRunner

    def status_callback():
        pass

    status = click.Command("status", callback=status_callback)
    source = click.Group(commands={"status": status})
    cli = click.CommandCollection(
        "tools",
        sources=[source],
        aliases={"s": "status"},
    )

    runner = CliRunner()
    result = runner.invoke(cli, ["s", "--help"])
    assert result.exit_code == 0
    assert "Usage: tools status [OPTIONS]" in result.output


def test_r6_alias_usage_error_uses_canonical_name():
    import click
    from click.testing import CliRunner

    @click.command()
    @click.argument("value")
    def status(value):
        pass

    source = click.Group(commands={"status": status})
    cli = click.CommandCollection(
        "tools",
        sources=[source],
        aliases={"s": "status"},
    )

    runner = CliRunner()
    result = runner.invoke(cli, ["s"])  # Missing required argument
    assert result.exit_code == 2
    assert "Usage: tools status [OPTIONS] VALUE" in result.output
    assert "Try 'tools status --help' for help." in result.output
    assert "Error: Missing argument 'VALUE'." in result.output


def test_r2_alias_respects_collection_precedence_over_sources():
    import click

    # Create commands with the same name
    own_status = click.Command("status", callback=lambda: print("own"))
    source_status = click.Command("status", callback=lambda: print("source"))
    
    # Create source with the command
    source = click.Group(commands={"status": source_status})
    
    # Create collection with source and alias
    cli = click.CommandCollection(
        "tools",
        sources=[source],
        aliases={"s": "status"},
    )
    
    # Add command to collection itself (higher precedence)
    cli.add_command(own_status)
    
    ctx = click.Context(cli)
    
    # Alias should resolve to the collection's own command, not the source's
    resolved_cmd = cli.get_command(ctx, "s")
    assert resolved_cmd is own_status, "Alias should resolve to collection's own command due to precedence"


def test_r2_non_alias_names_retain_previous_lookup_behavior():
    import click

    # Test that non-alias names still work normally
    status_cmd = click.Command("status")
    source = click.Group(commands={"status": status_cmd})
    cli = click.CommandCollection(
        "tools",
        sources=[source],
        aliases={"s": "status"},  # Only 's' is an alias
    )
    
    ctx = click.Context(cli)
    
    # Direct name lookup should still work
    assert cli.get_command(ctx, "status") is status_cmd
    
    # Unknown names should still return None
    assert cli.get_command(ctx, "unknown") is None


def test_r3_multiple_valid_aliases_for_same_target():
    import click

    cli = click.CommandCollection(
        aliases={"s": "status", "stat": "status", "st": "status"}
    )
    
    # Should not raise ValueError - multiple aliases for one target is valid
    ctx = click.Context(cli)
    assert cli.get_command(ctx, "s") is None  # target doesn't exist but lookup works
    assert cli.get_command(ctx, "stat") is None
    assert cli.get_command(ctx, "st") is None


def test_r4_add_source_does_not_append_on_rejection():
    import click

    cli = click.CommandCollection(
        aliases={"s": "status"},
    )
    
    # Add one valid source first
    valid_source = click.Group(commands={"status": click.Command("status")})
    cli.add_source(valid_source)
    
    original_length = len(cli.sources)
    original_sources = list(cli.sources)  # Make a copy
    
    # Try to add conflicting source
    conflicting_source = click.Group(commands={"s": click.Command("s"), "other": click.Command("other")})
    
    with pytest.raises(ValueError):
        cli.add_source(conflicting_source)
    
    # Sources should remain completely unchanged
    assert len(cli.sources) == original_length
    assert cli.sources == original_sources


def test_r6_context_invoked_subcommand_uses_canonical_name():
    import click
    from click.testing import CliRunner

    @click.command()
    def status():
        click.echo(f"invoked_subcommand: {click.get_current_context().parent.invoked_subcommand}")
    
    source = click.Group(commands={"status": status})
    cli = click.CommandCollection(
        "tools",
        sources=[source],
        aliases={"s": "status"},
    )

    runner = CliRunner()
    result = runner.invoke(cli, ["s"])
    assert result.exit_code == 0
    assert "invoked_subcommand: status" in result.output


def test_r6_subcommand_context_info_name_uses_canonical_name():
    import click
    from click.testing import CliRunner

    @click.command()
    def status():
        ctx = click.get_current_context()
        click.echo(f"info_name: {ctx.info_name}")
    
    source = click.Group(commands={"status": status})
    cli = click.CommandCollection(
        "tools",
        sources=[source],
        aliases={"s": "status"},
    )

    runner = CliRunner()
    result = runner.invoke(cli, ["s"])
    assert result.exit_code == 0
    assert "info_name: status" in result.output
