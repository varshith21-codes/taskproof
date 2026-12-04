import pytest
import click
from click.testing import CliRunner


def test_r1_init_aliases_provided():
    @click.group()
    def grp():
        pass

    @grp.command()
    def custom_cmd():
        pass

    group = click.Group(commands={'custom_cmd': custom_cmd}, aliases={'cc': 'custom_cmd'})
    assert group.aliases == {'cc': 'custom_cmd'}


def test_r1_init_aliases_none():
    group = click.Group(aliases=None)
    assert group.aliases == {}


def test_r2_add_alias_success():
    @click.group()
    def grp():
        pass

    @grp.command()
    def alpha():
        pass

    group = click.Group(commands={'alpha': alpha})
    group.add_alias('a', 'alpha')
    assert group.aliases.get('a') == 'alpha'


def test_r2_add_alias_error_duplicate():
    @click.group()
    def grp():
        pass

    @grp.command()
    def beta():
        pass

    group = click.Group(commands={'beta': beta}, aliases={'b': 'beta'})
    with pytest.raises(click.UsageError, match='Alias "b" already exists.'):
        group.add_alias('b', 'beta')


def test_r2_add_alias_error_target_missing():
    group = click.Group()
    with pytest.raises(click.UsageError, match='Command "gamma" does not exist.'):
        group.add_alias('g', 'gamma')


def test_r3_get_command_alias():
    @click.group()
    def grp():
        pass

    @grp.command()
    def delta():
        pass

    group = click.Group(commands={'delta': delta}, aliases={'del': 'delta'})
    ctx = click.Context(group)
    cmd = group.get_command(ctx, 'del')
    assert cmd is delta


def test_r3_get_command_precedence():
    @click.group()
    def grp():
        pass

    @grp.command()
    def epsilon():
        click.echo("epsilon")

    @grp.command()
    def eps():
        click.echo("eps")

    group = click.Group(commands={'epsilon': epsilon, 'eps': eps}, aliases={'eps': 'epsilon'})
    ctx = click.Context(group)
    cmd = group.get_command(ctx, 'eps')
    assert cmd is eps


def test_r4_resolve_command_alias():
    @click.group()
    def grp():
        pass

    @grp.command()
    def zeta():
        pass

    group = click.Group(commands={'zeta': zeta}, aliases={'z': 'zeta'})
    ctx = click.Context(group)
    name, cmd, args = group.resolve_command(ctx, ['z', '--help'])
    assert name == 'z'
    assert cmd is zeta
    assert args == ['--help']


def test_r4_resolve_command_missing_target():
    group = click.Group(aliases={'fake': 'nonexistent'})
    ctx = click.Context(group)
    with pytest.raises(click.NoSuchCommand):
        group.resolve_command(ctx, ['fake'])


def test_r5_format_commands_alias():
    @click.group()
    def grp():
        pass

    @grp.command(help="Eta command.")
    def eta():
        pass

    group = click.Group(commands={'eta': eta}, aliases={'e': 'eta'})
    runner = CliRunner()
    result = runner.invoke(group, ['--help'])
    assert 'eta, e' in result.output


def test_r5_format_commands_hidden():
    @click.group()
    def grp():
        pass

    @grp.command(hidden=True)
    def theta():
        pass

    group = click.Group(commands={'theta': theta}, aliases={'th': 'theta'})
    runner = CliRunner()
    result = runner.invoke(group, ['--help'])
    # Check only the commands section to avoid false positives from common substrings
    # in other parts of the help output (e.g., "this" in "Show this message and exit.")
    if 'Commands:' in result.output:
        commands_section = result.output.split('Commands:', 1)[1]
        assert 'theta' not in commands_section
        assert 'th' not in commands_section
    else:
        # No commands section means no visible commands, which is correct for all-hidden
        pass


def test_r6_shell_complete_alias():
    @click.group()
    def grp():
        pass

    @grp.command(help="Iota help.")
    def iota():
        pass

    group = click.Group(commands={'iota': iota}, aliases={'i': 'iota'})
    ctx = click.Context(group)
    completions = group.shell_complete(ctx, 'i')
    values = [c.value for c in completions]
    assert 'i' in values
    assert 'iota' in values


def test_r6_shell_complete_matching():
    @click.group()
    def grp():
        pass

    @grp.command()
    def kappa():
        pass

    group = click.Group(commands={'kappa': kappa}, aliases={'kap': 'kappa', 'other': 'kappa'})
    ctx = click.Context(group)
    completions = group.shell_complete(ctx, 'ka')
    values = [c.value for c in completions]
    assert 'kappa' in values
    assert 'kap' in values
    assert 'other' not in values


def test_r6_shell_complete_no_duplicate_aliases():
    """Shell completion should not return duplicate alias entries."""
    @click.group()
    def grp():
        pass

    @grp.command(help="Kappa help.")
    def kappa():
        pass

    group = click.Group(commands={'kappa': kappa}, aliases={'kap': 'kappa'})
    ctx = click.Context(group)
    completions = group.shell_complete(ctx, 'k')
    values = [c.value for c in completions]
    # Each alias/command should appear only once
    assert values.count('kap') == 1
    assert values.count('kappa') == 1


def test_r5_format_commands_no_crash_on_broken_alias():
    """format_commands should not crash when an alias points to a non-existent command."""
    @click.group()
    def grp():
        pass

    @grp.command(help="Valid command.")
    def valid():
        pass

    # Alias points to a command that doesn't exist
    group = click.Group(commands={'valid': valid}, aliases={'broken': 'nonexistent'})
    runner = CliRunner()
    # This should not raise AttributeError
    result = runner.invoke(group, ['--help'])
    assert 'valid' in result.output
    # The broken alias should not appear (since target doesn't exist)
    assert 'broken' not in result.output


def test_r6_shell_complete_no_crash_on_broken_alias():
    """shell_complete should not crash when an alias points to a non-existent command."""
    @click.group()
    def grp():
        pass

    @grp.command(help="Valid help.")
    def valid():
        pass

    group = click.Group(commands={'valid': valid}, aliases={'broken': 'nonexistent'})
    ctx = click.Context(group)
    # This should not raise AttributeError
    completions = group.shell_complete(ctx, 'v')
    values = [c.value for c in completions]
    assert 'valid' in values
    assert 'broken' not in values


def test_r4_resolve_command_preserves_alias_in_chain():
    """In chain mode, each command resolves aliases independently and preserves the alias name."""
    @click.group(chain=True)
    def grp():
        pass

    @grp.command()
    def first():
        pass

    @grp.command()
    def second():
        pass

    group = click.Group(commands={'first': first, 'second': second}, aliases={'f': 'first', 's': 'second'})
    ctx = click.Context(group)
    # Chain: f s
    name, cmd, args = group.resolve_command(ctx, ['f', 's'])
    assert name == 'f'
    assert cmd is first
    assert args == ['s']
    # Next resolution
    name2, cmd2, args2 = group.resolve_command(ctx, ['s'])
    assert name2 == 's'
    assert cmd2 is second
    assert args2 == []


def test_r2_add_alias_error_alias_conflicts_with_command():
    """add_alias should raise UsageError if alias name conflicts with existing command name."""
    @click.group()
    def grp():
        pass

    @grp.command()
    def existing():
        pass

    group = click.Group(commands={'existing': existing})
    with pytest.raises(click.UsageError, match='Alias "existing" already exists.'):
        group.add_alias('existing', 'existing')


def test_r3_get_command_unknown_returns_none():
    """get_command should return None for unknown names without raising."""
    group = click.Group(commands={}, aliases={'a': 'b'})
    ctx = click.Context(group)
    cmd = group.get_command(ctx, 'unknown')
    assert cmd is None


def test_r1_aliases_attribute_mutable():
    """The aliases attribute is a mutable dict; direct modifications affect resolution."""
    @click.group()
    def grp():
        pass

    @grp.command()
    def target():
        pass

    group = click.Group(commands={'target': target})
    assert group.aliases == {}
    # Direct mutation
    group.aliases['t'] = 'target'
    ctx = click.Context(group)
    cmd = group.get_command(ctx, 't')
    assert cmd is target


def test_r5_format_commands_multiple_aliases_sorted():
    """Multiple aliases for a command should all appear in help, comma-separated."""
    @click.group()
    def grp():
        pass

    @grp.command(help="Multi-alias command.")
    def multi():
        pass

    group = click.Group(commands={'multi': multi}, aliases={'a': 'multi', 'b': 'multi', 'c': 'multi'})
    runner = CliRunner()
    result = runner.invoke(group, ['--help'])
    # All aliases should appear
    assert 'multi, a, b, c' in result.output or 'multi, a, c, b' in result.output or 'multi, b, a, c' in result.output


def test_r6_shell_complete_alias_shows_target_help():
    """Alias completion items should show the target command's short help."""
    @click.group()
    def grp():
        pass

    @grp.command(help="Target help text.")
    def target():
        pass

    group = click.Group(commands={'target': target}, aliases={'t': 'target'})
    ctx = click.Context(group)
    completions = group.shell_complete(ctx, 't')
    alias_item = next(c for c in completions if c.value == 't')
    assert alias_item.help == "Target help text."


def test_r4_resolve_command_alias_with_args():
    """resolve_command with alias should preserve remaining args correctly."""
    @click.group()
    def grp():
        pass

    @grp.command()
    def deploy():
        pass

    group = click.Group(commands={'deploy': deploy}, aliases={'d': 'deploy'})
    ctx = click.Context(group)
    name, cmd, args = group.resolve_command(ctx, ['d', 'arg1', 'arg2', '--flag'])
    assert name == 'd'
    assert cmd is deploy
    assert args == ['arg1', 'arg2', '--flag']


def test_r2_add_alias_after_add_command():
    """Adding a command after aliases exist should not affect existing aliases."""
    @click.group()
    def grp():
        pass

    @grp.command()
    def first():
        pass

    group = click.Group(commands={'first': first}, aliases={'f': 'first'})
    @grp.command()
    def second():
        pass
    group.add_command(second)
    # Original alias still works
    ctx = click.Context(group)
    cmd = group.get_command(ctx, 'f')
    assert cmd is first
    # New command accessible
    cmd2 = group.get_command(ctx, 'second')
    assert cmd2 is second


def test_r3_get_command_alias_case_sensitive():
    """Alias resolution is case-sensitive."""
    @click.group()
    def grp():
        pass

    @grp.command()
    def deploy():
        pass

    group = click.Group(commands={'deploy': deploy}, aliases={'d': 'deploy'})
    ctx = click.Context(group)
    assert group.get_command(ctx, 'd') is deploy
    assert group.get_command(ctx, 'D') is None


def test_r6_shell_complete_hidden_command_excludes_aliases():
    """Aliases of a hidden command should not appear in shell completion."""
    @click.group()
    def grp():
        pass

    @grp.command(hidden=True)
    def secret():
        pass

    @grp.command(help="Visible help.")
    def visible():
        pass

    group = click.Group(commands={'secret': secret, 'visible': visible}, aliases={'s': 'secret', 'v': 'visible'})
    ctx = click.Context(group)
    completions = group.shell_complete(ctx, '')
    values = [c.value for c in completions]
    assert 'visible' in values
    assert 'v' in values
    assert 'secret' not in values
    assert 's' not in values
