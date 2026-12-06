import pytest
import os
import sys
import tempfile


def test_r1_basic_expansion_at_end(tmp_path):
    from click.utils import expand_args_from_file
    arg_file = tmp_path / "args.txt"
    arg_file.write_text("val1 val2")
    args = ["--foo", "@" + str(arg_file)]
    result = expand_args_from_file(args)
    assert result == ["--foo", "val1", "val2"]
    assert args == ["--foo", "@" + str(arg_file)]  # original unchanged


def test_r1_basic_expansion_at_start(tmp_path):
    from click.utils import expand_args_from_file
    arg_file = tmp_path / "args.txt"
    arg_file.write_text("first second")
    args = ["@" + str(arg_file), "--bar"]
    result = expand_args_from_file(args)
    assert result == ["first", "second", "--bar"]


def test_r1_basic_expansion_in_middle(tmp_path):
    from click.utils import expand_args_from_file
    arg_file = tmp_path / "args.txt"
    arg_file.write_text("middle")
    args = ["--start", "@" + str(arg_file), "--end"]
    result = expand_args_from_file(args)
    assert result == ["--start", "middle", "--end"]


def test_r1_multiple_expansions_different_files(tmp_path):
    from click.utils import expand_args_from_file
    file1 = tmp_path / "file1.txt"
    file1.write_text("a b")
    file2 = tmp_path / "file2.txt"
    file2.write_text("c d")
    args = ["@" + str(file1), "--mid", "@" + str(file2)]
    result = expand_args_from_file(args)
    assert result == ["a", "b", "--mid", "c", "d"]


def test_r1_non_prefixed_args_preserved_order(tmp_path):
    from click.utils import expand_args_from_file
    arg_file = tmp_path / "args.txt"
    arg_file.write_text("expanded")
    args = ["keep1", "@" + str(arg_file), "keep2", "keep3"]
    result = expand_args_from_file(args)
    assert result == ["keep1", "expanded", "keep2", "keep3"]


def test_r2_shell_quoting_double_quotes(tmp_path):
    from click.utils import expand_args_from_file
    arg_file = tmp_path / "args.txt"
    arg_file.write_text('--name "John Doe" --verbose')
    args = ["@" + str(arg_file)]
    result = expand_args_from_file(args)
    assert result == ["--name", "John Doe", "--verbose"]


def test_r2_shell_quoting_single_quotes(tmp_path):
    from click.utils import expand_args_from_file
    arg_file = tmp_path / "args.txt"
    arg_file.write_text("--name 'Jane Doe' --flag")
    args = ["@" + str(arg_file)]
    result = expand_args_from_file(args)
    assert result == ["--name", "Jane Doe", "--flag"]


def test_r2_shell_quoting_backslash_escapes(tmp_path):
    from click.utils import expand_args_from_file
    arg_file = tmp_path / "args.txt"
    arg_file.write_text(r'--path "C:\Users\Name" --escaped \"quote\"')
    args = ["@" + str(arg_file)]
    result = expand_args_from_file(args)
    assert result == ["--path", "C:\\Users\\Name", "--escaped", '"quote"']


def test_r2_mixed_quoting_styles(tmp_path):
    from click.utils import expand_args_from_file
    arg_file = tmp_path / "args.txt"
    arg_file.write_text('arg1 "arg two" \'arg three\' arg4')
    args = ["@" + str(arg_file)]
    result = expand_args_from_file(args)
    assert result == ["arg1", "arg two", "arg three", "arg4"]


def test_r2_empty_file_removes_argument(tmp_path):
    from click.utils import expand_args_from_file
    arg_file = tmp_path / "empty.txt"
    arg_file.write_text("")
    args = ["--before", "@" + str(arg_file), "--after"]
    result = expand_args_from_file(args)
    assert result == ["--before", "--after"]


def test_r2_whitespace_only_file_removes_argument(tmp_path):
    from click.utils import expand_args_from_file
    arg_file = tmp_path / "whitespace.txt"
    arg_file.write_text("   \n\t  \n  ")
    args = ["--before", "@" + str(arg_file), "--after"]
    result = expand_args_from_file(args)
    assert result == ["--before", "--after"]


def test_r2_newlines_in_file_treated_as_whitespace(tmp_path):
    from click.utils import expand_args_from_file
    arg_file = tmp_path / "args.txt"
    arg_file.write_text("line1\nline2\nline3")
    args = ["@" + str(arg_file)]
    result = expand_args_from_file(args)
    assert result == ["line1", "line2", "line3"]


def test_r3_file_not_found_raises_click_exception(tmp_path):
    from click.utils import expand_args_from_file
    from click import ClickException
    missing = tmp_path / "missing.txt"
    args = ["@" + str(missing)]
    with pytest.raises(ClickException) as exc_info:
        expand_args_from_file(args)
    assert f"Could not open argument file '{missing}'" in str(exc_info.value)


def test_r3_file_not_found_error_message_format(tmp_path):
    from click.utils import expand_args_from_file
    from click import ClickException
    missing = tmp_path / "does_not_exist.txt"
    args = ["@" + str(missing)]
    with pytest.raises(ClickException) as exc_info:
        expand_args_from_file(args)
    msg = str(exc_info.value)
    assert "Could not open argument file" in msg
    assert "does_not_exist.txt" in msg


def test_r4_custom_prefix_expands_correct_file(tmp_path):
    from click.utils import expand_args_from_file
    arg_file = tmp_path / "opts.txt"
    arg_file.write_text("--custom value")
    args = ["%" + str(arg_file), "@literal"]
    result = expand_args_from_file(args, prefix="%")
    assert result == ["--custom", "value", "@literal"]


def test_r4_custom_prefix_ignores_default_prefix(tmp_path):
    from click.utils import expand_args_from_file
    arg_file = tmp_path / "opts.txt"
    arg_file.write_text("expanded")
    args = ["@literal", "%" + str(arg_file)]
    result = expand_args_from_file(args, prefix="%")
    assert result == ["@literal", "expanded"]


def test_r4_custom_prefix_multiple_chars(tmp_path):
    from click.utils import expand_args_from_file
    arg_file = tmp_path / "opts.txt"
    arg_file.write_text("from_file")
    args = ["@@" + str(arg_file), "@literal"]
    result = expand_args_from_file(args, prefix="@@")
    assert result == ["from_file", "@literal"]


def test_r4_default_prefix_still_works_when_custom_not_used(tmp_path):
    from click.utils import expand_args_from_file
    arg_file = tmp_path / "opts.txt"
    arg_file.write_text("default_prefix")
    args = ["@" + str(arg_file)]
    result = expand_args_from_file(args)  # no prefix arg, uses default '@'
    assert result == ["default_prefix"]


def test_r5_nested_reference_not_expanded_recursively(tmp_path):
    from click.utils import expand_args_from_file
    outer = tmp_path / "outer.txt"
    inner = tmp_path / "inner.txt"
    inner.write_text("inner_value")
    outer.write_text("@" + str(inner) + " literal_arg")
    args = ["@" + str(outer)]
    result = expand_args_from_file(args)
    assert result == ["@" + str(inner), "literal_arg"]


def test_r5_nested_reference_with_custom_prefix_not_expanded(tmp_path):
    from click.utils import expand_args_from_file
    outer = tmp_path / "outer.txt"
    inner = tmp_path / "inner.txt"
    inner.write_text("inner_value")
    outer.write_text("%" + str(inner) + " literal_arg")
    args = ["@" + str(outer)]
    result = expand_args_from_file(args, prefix="@")
    assert result == ["%" + str(inner), "literal_arg"]


def test_r5_deeply_nested_not_expanded(tmp_path):
    from click.utils import expand_args_from_file
    f1 = tmp_path / "f1.txt"
    f2 = tmp_path / "f2.txt"
    f3 = tmp_path / "f3.txt"
    f3.write_text("deep")
    f2.write_text("@" + str(f3))
    f1.write_text("@" + str(f2))
    args = ["@" + str(f1)]
    result = expand_args_from_file(args)
    assert result == ["@" + str(f2)]


def test_r1_expansion_with_equals_in_arguments(tmp_path):
    from click.utils import expand_args_from_file
    arg_file = tmp_path / "args.txt"
    arg_file.write_text('--config=value --key="a=b"')
    args = ["@" + str(arg_file)]
    result = expand_args_from_file(args)
    assert result == ["--config=value", "--key=a=b"]


def test_r1_expansion_with_path_containing_spaces(tmp_path):
    from click.utils import expand_args_from_file
    arg_file = tmp_path / "my args.txt"
    arg_file.write_text("content")
    args = ["@" + str(arg_file)]
    result = expand_args_from_file(args)
    assert result == ["content"]


def test_r1_expansion_relative_path_resolution(tmp_path):
    from click.utils import expand_args_from_file
    subdir = tmp_path / "sub"
    subdir.mkdir()
    arg_file = subdir / "args.txt"
    arg_file.write_text("relative")
    old_cwd = os.getcwd()
    try:
        os.chdir(tmp_path)
        args = ["@sub/args.txt"]
        result = expand_args_from_file(args)
        assert result == ["relative"]
    finally:
        os.chdir(old_cwd)


def test_r1_expansion_absolute_path(tmp_path):
    from click.utils import expand_args_from_file
    arg_file = tmp_path / "args.txt"
    arg_file.write_text("absolute")
    args = ["@" + os.path.abspath(str(arg_file))]
    result = expand_args_from_file(args)
    assert result == ["absolute"]


def test_r2_expansion_with_tab_and_newline_mixed(tmp_path):
    from click.utils import expand_args_from_file
    arg_file = tmp_path / "args.txt"
    arg_file.write_text("arg1\targ2\narg3")
    args = ["@" + str(arg_file)]
    result = expand_args_from_file(args)
    assert result == ["arg1", "arg2", "arg3"]


def test_r2_expansion_multiple_spaces_between_args(tmp_path):
    from click.utils import expand_args_from_file
    arg_file = tmp_path / "args.txt"
    arg_file.write_text("arg1    arg2\t\targ3")
    args = ["@" + str(arg_file)]
    result = expand_args_from_file(args)
    assert result == ["arg1", "arg2", "arg3"]


def test_r2_expansion_preserves_dashes_in_args(tmp_path):
    from click.utils import expand_args_from_file
    arg_file = tmp_path / "args.txt"
    arg_file.write_text("--long-option -s -abc --another")
    args = ["@" + str(arg_file)]
    result = expand_args_from_file(args)
    assert result == ["--long-option", "-s", "-abc", "--another"]


def test_r2_expansion_with_special_chars_in_quotes(tmp_path):
    from click.utils import expand_args_from_file
    arg_file = tmp_path / "args.txt"
    arg_file.write_text(r'--msg "hello; world & foo" --pattern "*.txt"')
    args = ["@" + str(arg_file)]
    result = expand_args_from_file(args)
    assert result == ["--msg", "hello; world & foo", "--pattern", "*.txt"]


def test_r2_expansion_backslash_preserved_in_single_quotes(tmp_path):
    from click.utils import expand_args_from_file
    arg_file = tmp_path / "args.txt"
    arg_file.write_text(r"--path 'C:\Users\Name'")
    args = ["@" + str(arg_file)]
    result = expand_args_from_file(args)
    assert result == ["--path", r"C:\Users\Name"]


def test_r2_expansion_backslash_interpreted_in_double_quotes(tmp_path):
    from click.utils import expand_args_from_file
    arg_file = tmp_path / "args.txt"
    arg_file.write_text(r'--path "C:\Users\Name"')
    args = ["@" + str(arg_file)]
    result = expand_args_from_file(args)
    # In POSIX shell, backslash in double quotes escapes only specific chars
    # but for general chars it's preserved. Let's test a clear case:
    assert result == ["--path", r"C:\Users\Name"]


def test_r2_expansion_empty_string_in_quotes(tmp_path):
    from click.utils import expand_args_from_file
    arg_file = tmp_path / "args.txt"
    arg_file.write_text('--arg "" --arg2 \'\'')
    args = ["@" + str(arg_file)]
    result = expand_args_from_file(args)
    assert result == ["--arg", "", "--arg2", ""]


def test_r2_expansion_file_with_unicode_content(tmp_path):
    from click.utils import expand_args_from_file
    arg_file = tmp_path / "args.txt"
    arg_file.write_text("--name 'José' --city 'Tōkyō'")
    args = ["@" + str(arg_file)]
    result = expand_args_from_file(args)
    assert result == ["--name", "José", "--city", "Tōkyō"]


def test_r2_expansion_file_with_trailing_newline(tmp_path):
    from click.utils import expand_args_from_file
    arg_file = tmp_path / "args.txt"
    arg_file.write_text("arg1 arg2\n")
    args = ["@" + str(arg_file)]
    result = expand_args_from_file(args)
    assert result == ["arg1", "arg2"]


def test_r2_expansion_file_with_dollar_sign_not_expanded(tmp_path):
    from click.utils import expand_args_from_file
    arg_file = tmp_path / "args.txt"
    arg_file.write_text("--var $HOME --literal \\$HOME")
    args = ["@" + str(arg_file)]
    result = expand_args_from_file(args)
    # $HOME should not be expanded (not shell variable expansion)
    assert result == ["--var", "$HOME", "--literal", "$HOME"]


def test_r1_expansion_multiple_at_files_same_file(tmp_path):
    from click.utils import expand_args_from_file
    arg_file = tmp_path / "args.txt"
    arg_file.write_text("val")
    args = ["@" + str(arg_file), "@" + str(arg_file)]
    result = expand_args_from_file(args)
    assert result == ["val", "val"]


def test_r1_expansion_empty_args_list(tmp_path):
    from click.utils import expand_args_from_file
    args = []
    result = expand_args_from_file(args)
    assert result == []


def test_r1_expansion_no_prefixed_args(tmp_path):
    from click.utils import expand_args_from_file
    args = ["--foo", "--bar", "baz"]
    result = expand_args_from_file(args)
    assert result == ["--foo", "--bar", "baz"]


def test_r4_expansion_custom_prefix_empty_string_not_allowed(tmp_path):
    from click.utils import expand_args_from_file
    arg_file = tmp_path / "args.txt"
    arg_file.write_text("val")
    # Empty prefix would match everything - test it raises ValueError
    args = ["@" + str(arg_file)]
    with pytest.raises(ValueError):
        expand_args_from_file(args, prefix="")


def test_r5_expansion_file_with_only_prefix_char_in_content(tmp_path):
    from click.utils import expand_args_from_file
    arg_file = tmp_path / "args.txt"
    arg_file.write_text("@ @literal")
    args = ["@" + str(arg_file)]
    result = expand_args_from_file(args)
    # The @ in content should be treated as literal, not expanded
    assert result == ["@", "@literal"]


def test_r3_expansion_file_not_found_with_custom_prefix(tmp_path):
    from click.utils import expand_args_from_file
    from click import ClickException
    missing = tmp_path / "missing.txt"
    args = ["%" + str(missing)]
    with pytest.raises(ClickException) as exc_info:
        expand_args_from_file(args, prefix="%")
    assert f"Could not open argument file '{missing}'" in str(exc_info.value)


def test_r2_expansion_with_complex_quoting_mixed(tmp_path):
    from click.utils import expand_args_from_file
    arg_file = tmp_path / "args.txt"
    # File content: --a "double \"quoted\"" --b 'single' --c unquoted --d "mixed 'quotes'"
    arg_file.write_text('--a "double \\"quoted\\"" --b \'single\' --c unquoted --d "mixed \'quotes\'"')
    args = ["@" + str(arg_file)]
    result = expand_args_from_file(args)
    assert result == [
        "--a", 'double "quoted"',
        "--b", "single",
        "--c", "unquoted",
        "--d", "mixed 'quotes'"
    ]


def test_r1_expansion_at_different_positions(tmp_path):
    from click.utils import expand_args_from_file
    f1 = tmp_path / "f1.txt"
    f1.write_text("first")
    f2 = tmp_path / "f2.txt"
    f2.write_text("second")
    f3 = tmp_path / "f3.txt"
    f3.write_text("third")
    args = ["@" + str(f1), "mid1", "@" + str(f2), "mid2", "@" + str(f3)]
    result = expand_args_from_file(args)
    assert result == ["first", "mid1", "second", "mid2", "third"]


def test_r1_expansion_prefix_only_argument_treated_as_literal(tmp_path):
    from click.utils import expand_args_from_file
    args = ["@"]
    result = expand_args_from_file(args)
    assert result == ["@"]


def test_r1_expansion_prefix_only_argument_with_custom_prefix(tmp_path):
    from click.utils import expand_args_from_file
    args = ["%"]
    result = expand_args_from_file(args, prefix="%")
    assert result == ["%"]


def test_r1_expansion_prefix_only_argument_mixed_with_real_expansion(tmp_path):
    from click.utils import expand_args_from_file
    arg_file = tmp_path / "args.txt"
    arg_file.write_text("expanded")
    args = ["@", "@" + str(arg_file), "@"]
    result = expand_args_from_file(args)
    assert result == ["@", "expanded", "@"]


def test_r1_expansion_prefix_only_argument_not_empty_filename(tmp_path):
    from click.utils import expand_args_from_file
    from click import ClickException
    # If '@' were treated as a file reference with empty filename,
    # it would try to open '' and raise ClickException.
    # Instead it should be kept as literal '@'.
    args = ["@"]
    result = expand_args_from_file(args)
    assert result == ["@"]
