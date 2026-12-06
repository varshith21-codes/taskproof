import json
import os
import subprocess
import sys

import pytest


def test_r1_registration_and_dispatch():
    from click.shell_completion import get_completion_class, PowerShellResultComplete

    # Test that the backend is registered automatically
    cls = get_completion_class("powershell-result")
    assert cls is PowerShellResultComplete

    # Test that the old backend is still available
    from click.shell_completion import PowerShellComplete
    cls_old = get_completion_class("powershell")
    assert cls_old is PowerShellComplete


def test_r1_shell_complete_source_and_complete():
    from click.testing import CliRunner
    from click.shell_completion import shell_complete
    import click

    @click.command()
    def cli():
        pass

    runner = CliRunner()

    # Test powershell-result_source
    exit_code = shell_complete(cli, {}, "mytool", "_MYTOOL_COMPLETE", "powershell-result_source")
    assert exit_code == 0

    # Test powershell-result_complete
    exit_code = shell_complete(cli, {}, "mytool", "_MYTOOL_COMPLETE", "powershell-result_complete")
    assert exit_code == 0


def test_r2_source_script_content():
    from click.shell_completion import PowerShellResultComplete
    import click

    @click.command()
    def cli():
        pass

    backend = PowerShellResultComplete(cli, {}, "my tool's", "_MY_TOOL_COMPLETE")
    script = backend.source()

    # Check that ConvertFrom-Json is used
    assert "ConvertFrom-Json" in script

    # Check that the program name with spaces/apostrophes is properly quoted
    assert "'my tool''s'" in script

    # Check that COMPLETION_ARGS and COMPLETION_INCOMPLETE are used
    assert "COMPLETION_ARGS" in script
    assert "COMPLETION_INCOMPLETE" in script


def test_r2_source_script_with_special_chars_in_prog_name():
    from click.shell_completion import PowerShellResultComplete
    import click

    @click.command()
    def cli():
        pass

    backend = PowerShellResultComplete(cli, {}, "my tool's \"test\"", "_MY_TOOL_COMPLETE")
    script = backend.source()

    # Check that the program name is properly quoted
    assert "'my tool''s \"test\"'" in script


def test_r2_get_completion_args_parsing():
    from click.shell_completion import PowerShellResultComplete
    import click

    @click.command()
    def cli():
        pass

    backend = PowerShellResultComplete(cli, {}, "mytool", "_MYTOOL_COMPLETE")

    # Mock environment variables
    old_args = os.environ.get("COMPLETION_ARGS")
    old_incomplete = os.environ.get("COMPLETION_INCOMPLETE")

    try:
        os.environ["COMPLETION_ARGS"] = "mytool --verbose 'two words' --he"
        os.environ["COMPLETION_INCOMPLETE"] = "--he"
        args, incomplete = backend.get_completion_args()
        assert args == ["--verbose", "two words"]
        assert incomplete == "--he"

        # Test with empty incomplete
        os.environ["COMPLETION_ARGS"] = "mytool --verbose "
        os.environ["COMPLETION_INCOMPLETE"] = ""
        args, incomplete = backend.get_completion_args()
        assert args == ["--verbose"]
        assert incomplete == ""
    finally:
        if old_args is not None:
            os.environ["COMPLETION_ARGS"] = old_args
        else:
            os.environ.pop("COMPLETION_ARGS", None)
            
        if old_incomplete is not None:
            os.environ["COMPLETION_INCOMPLETE"] = old_incomplete
        else:
            os.environ.pop("COMPLETION_INCOMPLETE", None)


def test_r2_get_completion_args_with_quoted_program_name():
    from click.shell_completion import PowerShellResultComplete
    import click

    @click.command()
    def cli():
        pass

    backend = PowerShellResultComplete(cli, {}, "my tool", "_MYTOOL_COMPLETE")

    old_args = os.environ.get("COMPLETION_ARGS")
    old_incomplete = os.environ.get("COMPLETION_INCOMPLETE")

    try:
        os.environ["COMPLETION_ARGS"] = "'my tool' --option value"
        os.environ["COMPLETION_INCOMPLETE"] = "value"
        args, incomplete = backend.get_completion_args()
        assert args == ["--option"]
        assert incomplete == "value"
    finally:
        if old_args is not None:
            os.environ["COMPLETION_ARGS"] = old_args
        else:
            os.environ.pop("COMPLETION_ARGS", None)
            
        if old_incomplete is not None:
            os.environ["COMPLETION_INCOMPLETE"] = old_incomplete
        else:
            os.environ.pop("COMPLETION_INCOMPLETE", None)


def test_r3_format_completion_plain_type():
    from click.shell_completion import PowerShellResultComplete, CompletionItem
    import click

    @click.command()
    def cli():
        pass

    backend = PowerShellResultComplete(cli, {}, "mytool", "_MYTOOL_COMPLETE")
    
    item = CompletionItem("build", type="plain", help="Build target")
    result = backend.format_completion(item)
    
    expected = '{"completion":"build","list_item":"build","result_type":"Text","tooltip":"Build target"}'
    assert result == expected


def test_r3_format_completion_file_and_dir_types():
    from click.shell_completion import PowerShellResultComplete, CompletionItem
    import click

    @click.command()
    def cli():
        pass

    backend = PowerShellResultComplete(cli, {}, "mytool", "_MYTOOL_COMPLETE")
    
    # Test file type
    item = CompletionItem("file.txt", type="file", help="A text file")
    result = backend.format_completion(item)
    expected = '{"completion":"file.txt","list_item":"file.txt","result_type":"ProviderItem","tooltip":"A text file"}'
    assert result == expected
    
    # Test dir type
    item = CompletionItem("directory/", type="dir", help="A directory")
    result = backend.format_completion(item)
    expected = '{"completion":"directory/","list_item":"directory/","result_type":"ProviderContainer","tooltip":"A directory"}'
    assert result == expected


def test_r3_format_completion_missing_or_empty_help():
    from click.shell_completion import PowerShellResultComplete, CompletionItem
    import click

    @click.command()
    def cli():
        pass

    backend = PowerShellResultComplete(cli, {}, "mytool", "_MYTOOL_COMPLETE")
    
    # Test with None help
    item = CompletionItem("build", type="plain", help=None)
    result = backend.format_completion(item)
    expected = '{"completion":"build","list_item":"build","result_type":"Text","tooltip":"build"}'
    assert result == expected
    
    # Test with empty help
    item = CompletionItem("build", type="plain", help="")
    result = backend.format_completion(item)
    assert result == expected


def test_r4_format_completion_special_characters():
    from click.shell_completion import PowerShellResultComplete, CompletionItem
    import click

    @click.command()
    def cli():
        pass

    backend = PowerShellResultComplete(cli, {}, "mytool", "_MYTOOL_COMPLETE")
    
    # Test value with special characters
    item = CompletionItem("café\n\t\"'", type="plain", help="Test 'value' with\nnewlines\tand \"quotes\"")
    result = backend.format_completion(item)
    
    # Parse the JSON to verify it's valid and contains the right values
    parsed = json.loads(result)
    assert parsed["completion"] == "café\n\t\"'"
    assert parsed["list_item"] == "café\n\t\"'"
    assert parsed["result_type"] == "Text"
    assert parsed["tooltip"] == "Test 'value' with\nnewlines\tand \"quotes\""
    
    # Verify it's ASCII only in the wire format (no literal unicode)
    assert "\\u00e9" in result  # 'é' should be escaped
    assert "\\n" in result  # newline should be escaped
    assert "\\t" in result  # tab should be escaped
    assert "\\\"" in result  # double quote should be escaped


def test_r4_format_completion_deterministic_output():
    from click.shell_completion import PowerShellResultComplete, CompletionItem
    import click

    @click.command()
    def cli():
        pass

    backend = PowerShellResultComplete(cli, {}, "mytool", "_MYTOOL_COMPLETE")
    
    item = CompletionItem("test", type="plain", help="help")
    result1 = backend.format_completion(item)
    result2 = backend.format_completion(item)
    
    # Should be byte-for-byte identical
    assert result1 == result2


def test_r5_complete_empty_candidates():
    from click.shell_completion import PowerShellResultComplete, CompletionItem
    import click

    @click.command()
    def cli():
        pass

    backend = PowerShellResultComplete(cli, {}, "mytool", "_MYTOOL_COMPLETE")
    
    # Mock get_completions to return empty list
    original_get_completions = backend.get_completions
    backend.get_completions = lambda args, incomplete: []
    
    try:
        result = backend.complete()
        assert result == ""
    finally:
        backend.get_completions = original_get_completions


def test_r5_complete_multiple_candidates():
    from click.shell_completion import PowerShellResultComplete, CompletionItem
    import click

    @click.command()
    def cli():
        pass

    backend = PowerShellResultComplete(cli, {}, "mytool", "_MYTOOL_COMPLETE")
    
    # Mock get_completions to return specific items
    item1 = CompletionItem("build", type="plain", help="Build target")
    item2 = CompletionItem("clean", type="plain", help="Clean target")
    
    original_get_completions = backend.get_completions
    backend.get_completions = lambda args, incomplete: [item1, item2]
    
    try:
        result = backend.complete()
        
        # Should have two JSON records separated by LF
        records = result.split("\n")
        assert len(records) == 2
        
        expected1 = '{"completion":"build","list_item":"build","result_type":"Text","tooltip":"Build target"}'
        expected2 = '{"completion":"clean","list_item":"clean","result_type":"Text","tooltip":"Clean target"}'
        
        assert records[0] == expected1
        assert records[1] == expected2
    finally:
        backend.get_completions = original_get_completions


def test_r6_format_completion_unsupported_type():
    from click.shell_completion import PowerShellResultComplete, CompletionItem
    import click

    @click.command()
    def cli():
        pass

    backend = PowerShellResultComplete(cli, {}, "mytool", "_MYTOOL_COMPLETE")
    
    item = CompletionItem("test", type="link", help="A link")
    
    with pytest.raises(ValueError) as exc_info:
        backend.format_completion(item)
    
    # Exception message should contain the unsupported type
    assert "link" in str(exc_info.value)


def test_r6_complete_propagates_value_error():
    from click.shell_completion import PowerShellResultComplete, CompletionItem
    import click

    @click.command()
    def cli():
        pass

    backend = PowerShellResultComplete(cli, {}, "mytool", "_MYTOOL_COMPLETE")
    
    # Mock get_completions to return an item with unsupported type
    item = CompletionItem("test", type="link", help="A link")
    
    original_get_completions = backend.get_completions
    backend.get_completions = lambda args, incomplete: [item]
    
    try:
        with pytest.raises(ValueError):
            backend.complete()
    finally:
        backend.get_completions = original_get_completions
