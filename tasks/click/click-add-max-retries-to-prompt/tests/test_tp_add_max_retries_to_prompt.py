import pytest
import click
from click.testing import CliRunner


def test_r1_explicit_none_allows_unlimited_retries_type_error():
    """R1: max_retries=None allows unlimited retries on type conversion errors."""
    @click.command()
    def cli():
        val = click.prompt('Enter int', type=int, max_retries=None)
        click.echo(f'Got: {val}')

    runner = CliRunner()
    # Three invalid inputs, then valid
    result = runner.invoke(cli, input='abc\nxyz\nfoo\n42\n')
    assert result.exit_code == 0
    assert 'Got: 42' in result.output


def test_r1_explicit_none_allows_unlimited_retries_confirmation():
    """R1: max_retries=None allows unlimited retries on confirmation mismatches."""
    @click.command()
    def cli():
        val = click.prompt('Enter', confirmation_prompt=True, max_retries=None)
        click.echo(f'Got: {val}')

    runner = CliRunner()
    # Two mismatches (4 lines), then match
    result = runner.invoke(cli, input='secret\nwrong\nsecret2\nwrong2\nsecret3\nsecret3\n')
    assert result.exit_code == 0
    assert 'Got: secret3' in result.output


def test_r2_positive_retries_allows_n_retries_then_abort():
    """R2: max_retries=N allows N retries (N+1 attempts) then raises click.Abort."""
    @click.command()
    def cli():
        val = click.prompt('Enter int', type=int, max_retries=2)
        click.echo(f'Got: {val}')

    runner = CliRunner()
    # 3 invalid inputs = 1 initial + 2 retries = exhausted
    result = runner.invoke(cli, input='a\nb\nc\n')
    assert result.exit_code != 0
    assert isinstance(result.exception, SystemExit)


def test_r2_positive_retries_succeeds_on_last_retry():
    """R2: Valid input on the last allowed retry succeeds."""
    @click.command()
    def cli():
        val = click.prompt('Enter int', type=int, max_retries=2)
        click.echo(f'Got: {val}')

    runner = CliRunner()
    # Initial + 2 retries (3 attempts total). Inputs: 'a' (fail), 'b' (fail), '42' (success)
    result = runner.invoke(cli, input='a\nb\n42\n')
    assert result.exit_code == 0
    assert 'Got: 42' in result.output


def test_r3_zero_retries_aborts_on_first_invalid_type_error():
    """R3: max_retries=0 raises click.Abort immediately on first invalid type conversion."""
    @click.command()
    def cli():
        val = click.prompt('Enter int', type=int, max_retries=0)
        click.echo(f'Got: {val}')

    runner = CliRunner()
    result = runner.invoke(cli, input='abc\n')
    assert result.exit_code != 0
    assert isinstance(result.exception, SystemExit)


def test_r3_zero_retries_aborts_on_first_invalid_confirmation():
    """R3: max_retries=0 raises click.Abort immediately on first confirmation mismatch."""
    @click.command()
    def cli():
        val = click.prompt('Enter', confirmation_prompt=True, max_retries=0)
        click.echo(f'Got: {val}')

    runner = CliRunner()
    # First attempt mismatch -> immediate abort
    result = runner.invoke(cli, input='secret\nwrong\n')
    assert result.exit_code != 0
    assert isinstance(result.exception, SystemExit)


def test_r4_retry_limit_applies_to_type_errors():
    """R4: Retry limit applies to type conversion errors."""
    @click.command()
    def cli():
        val = click.prompt('Enter int', type=int, max_retries=1)
        click.echo(f'Got: {val}')

    runner = CliRunner()
    # Initial (fail) + 1 retry (fail) -> Abort
    result = runner.invoke(cli, input='bad1\nbad2\n')
    assert result.exit_code != 0
    assert isinstance(result.exception, SystemExit)


def test_r4_retry_limit_applies_to_confirmation_mismatch():
    """R4: Retry limit applies to confirmation prompt mismatches."""
    @click.command()
    def cli():
        val = click.prompt('Enter', confirmation_prompt=True, max_retries=1)
        click.echo(f'Got: {val}')

    runner = CliRunner()
    # Initial mismatch + 1 retry mismatch -> Abort (4 lines: val, confirm, val, confirm)
    result = runner.invoke(cli, input='secret\nwrong\nsecret\nwrong2\n')
    assert result.exit_code != 0
    assert isinstance(result.exception, SystemExit)


def test_r5_valid_input_succeeds_on_first_attempt():
    """R5: Valid input on the first attempt succeeds immediately."""
    @click.command()
    def cli():
        val = click.prompt('Enter int', type=int, max_retries=1)
        click.echo(f'Got: {val}')

    runner = CliRunner()
    result = runner.invoke(cli, input='100\n')
    assert result.exit_code == 0
    assert 'Got: 100' in result.output


def test_r5_valid_input_succeeds_after_retries():
    """R5: Valid input after retries succeeds without exceeding limit."""
    @click.command()
    def cli():
        val = click.prompt('Enter int', type=int, max_retries=2)
        click.echo(f'Got: {val}')

    runner = CliRunner()
    result = runner.invoke(cli, input='abc\n123\n')
    assert result.exit_code == 0
    assert 'Got: 123' in result.output


def test_r6_abort_caught_by_caller():
    """R6: click.Abort exception can be caught by the caller."""
    @click.command()
    def cli():
        try:
            click.prompt('Enter int', type=int, max_retries=0)
        except click.Abort:
            click.echo('caught abort')

    runner = CliRunner()
    result = runner.invoke(cli, input='abc\n')
    assert result.exit_code == 0
    assert 'caught abort' in result.output


def test_r6_abort_uncaught_exits_nonzero():
    """R6: Uncaught click.Abort terminates CLI with non-zero exit code."""
    @click.command()
    def cli():
        click.prompt('Enter int', type=int, max_retries=0)

    runner = CliRunner()
    result = runner.invoke(cli, input='abc\n')
    assert result.exit_code != 0
    assert isinstance(result.exception, SystemExit)


def test_r5_successful_attempt_does_not_consume_retry():
    """R5: Successful attempts do not count toward the retry limit across multiple prompts."""
    import click
    from click.testing import CliRunner

    @click.command()
    def cli():
        val1 = click.prompt('Enter int', type=int, max_retries=1)
        val2 = click.prompt('Enter int 2', type=int, max_retries=1)
        click.echo(f'Got: {val1} and {val2}')

    runner = CliRunner()
    # First prompt: fail once, then succeed ('abc', '10')
    # Second prompt: fail once, then succeed ('def', '20')
    result = runner.invoke(cli, input='abc\n10\ndef\n20\n')
    assert result.exit_code == 0
    assert 'Got: 10 and 20' in result.output
