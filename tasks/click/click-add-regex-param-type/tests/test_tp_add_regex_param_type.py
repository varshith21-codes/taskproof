import pytest
import re


def test_r1_convert_matching_string_returns_unchanged():
    from click import Regex

    regex_type = Regex(r"^[0-9]+$")
    result = regex_type.convert("123", None, None)
    assert result == "123"


def test_r1_convert_matching_string_with_different_pattern():
    from click import Regex

    regex_type = Regex(r"^[A-Z]{2}-\d{4}$")
    result = regex_type.convert("AB-1234", None, None)
    assert result == "AB-1234"


def test_r1_convert_none_returns_none():
    from click import Regex

    regex_type = Regex(r"^[0-9]+$")
    result = regex_type.convert(None, None, None)
    assert result is None


def test_r1_pattern_attribute_is_compiled():
    from click import Regex

    regex_type = Regex(r"^[0-9]+$")
    assert isinstance(regex_type.pattern, re.Pattern)


def test_r2_case_insensitive_matches_uppercase():
    from click import Regex

    regex_type = Regex(r"^[a-z]+$", case_sensitive=False)
    result = regex_type.convert("ABC", None, None)
    assert result == "ABC"


def test_r2_case_insensitive_with_precompiled_pattern():
    from click import Regex

    pattern = re.compile(r"^[a-z]+$")
    regex_type = Regex(pattern, case_sensitive=False)
    result = regex_type.convert("XYZ", None, None)
    assert result == "XYZ"


def test_r2_case_sensitive_true_strict_matching():
    from click import Regex
    from click import BadParameter

    regex_type = Regex(r"^[a-z]+$", case_sensitive=True)
    with pytest.raises(BadParameter) as exc_info:
        regex_type.convert("ABC", None, None)
    assert "does not match pattern" in str(exc_info.value)


def test_r3_non_matching_raises_badparameter():
    from click import Regex
    from click import BadParameter

    regex_type = Regex(r"^[0-9]+$")
    with pytest.raises(BadParameter):
        regex_type.convert("abc", None, None)


def test_r3_non_matching_message_format():
    from click import Regex
    from click import BadParameter

    regex_type = Regex(r"^[0-9]+$")
    with pytest.raises(BadParameter) as exc_info:
        regex_type.convert("abc", None, None)
    message = str(exc_info.value)
    assert "'abc'" in message
    assert "'^[0-9]+$'" in message
    assert "does not match pattern" in message


def test_r3_message_format_exact():
    from click import Regex
    from click import BadParameter

    regex_type = Regex(r"^[A-Z]{3}-\d{3}$")
    with pytest.raises(BadParameter) as exc_info:
        regex_type.convert("abc-123", None, None)
    message = str(exc_info.value)
    expected = "'abc-123' does not match pattern '^[A-Z]{3}-\\d{3}$'."
    assert message == expected


def test_r4_to_info_dict_contains_required_keys():
    from click import Regex

    regex_type = Regex(r"^[a-z]+$", case_sensitive=False)
    info = regex_type.to_info_dict()
    assert "param_type" in info
    assert "name" in info
    assert "pattern" in info
    assert "case_sensitive" in info


def test_r4_to_info_dict_values_correct():
    from click import Regex

    regex_type = Regex(r"^[a-z]+$", case_sensitive=False)
    info = regex_type.to_info_dict()
    assert info["param_type"] == "Regex"
    assert info["name"] == "regex"
    assert info["pattern"] == "^[a-z]+$"
    assert info["case_sensitive"] is False


def test_r4_param_type_and_name_in_info_dict():
    from click import Regex

    regex_type = Regex(r"^\d+$", case_sensitive=True)
    info = regex_type.to_info_dict()
    assert info["param_type"] == "Regex"
    assert info["name"] == "regex"


def test_r1_direct_call_equivalent_to_convert():
    from click import Regex

    regex_type = Regex(r"^[0-9]+$")
    result = regex_type("123")
    assert result == "123"


def test_r1_direct_call_none_returns_none():
    from click import Regex

    regex_type = Regex(r"^[0-9]+$")
    result = regex_type(None)
    assert result is None


def test_r2_case_sensitive_true_with_precompiled_pattern():
    from click import Regex
    from click import BadParameter
    import re

    pattern = re.compile(r"^[a-z]+$")
    regex_type = Regex(pattern, case_sensitive=True)
    with pytest.raises(BadParameter):
        regex_type.convert("ABC", None, None)


def test_r2_pattern_attribute_flags_match_case_sensitivity():
    from click import Regex
    import re

    regex_sensitive = Regex(r"^[a-z]+$", case_sensitive=True)
    assert not (regex_sensitive.pattern.flags & re.IGNORECASE)

    regex_insensitive = Regex(r"^[a-z]+$", case_sensitive=False)
    assert regex_insensitive.pattern.flags & re.IGNORECASE


def test_r2_precompiled_pattern_flags_respected_when_case_sensitive_false():
    from click import Regex
    import re

    pattern = re.compile(r"^[a-z]+$")
    regex_type = Regex(pattern, case_sensitive=False)
    assert regex_type.pattern.flags & re.IGNORECASE


def test_r2_precompiled_pattern_flags_respected_when_case_sensitive_true():
    from click import Regex
    import re

    pattern = re.compile(r"^[a-z]+$", re.IGNORECASE)
    regex_type = Regex(pattern, case_sensitive=True)
    assert not (regex_type.pattern.flags & re.IGNORECASE)


def test_r3_error_message_uses_pattern_string_for_precompiled():
    from click import Regex
    from click import BadParameter
    import re

    pattern = re.compile(r"^[A-Z]{3}-\d{3}$")
    regex_type = Regex(pattern)
    with pytest.raises(BadParameter) as exc_info:
        regex_type.convert("abc-123", None, None)
    message = str(exc_info.value)
    expected = "'abc-123' does not match pattern '^[A-Z]{3}-\\d{3}$'."
    assert message == expected


def test_r4_regex_info_dict_type_exists():
    from click.types import RegexInfoDict
    from typing import get_type_hints

    hints = get_type_hints(RegexInfoDict)
    assert "param_type" in hints
    assert "name" in hints
    assert "pattern" in hints
    assert "case_sensitive" in hints


def test_r4_regex_exported_from_click_and_click_types():
    from click import Regex as RegexFromClick
    from click.types import Regex as RegexFromTypes

    assert RegexFromClick is RegexFromTypes


def test_r4_class_attribute_name_is_regex():
    from click import Regex

    assert Regex.name == "regex"


def test_r4_to_info_dict_returns_regex_info_dict_type():
    from click import Regex
    from click.types import RegexInfoDict

    regex_type = Regex(r"^\d+$")
    info = regex_type.to_info_dict()
    assert isinstance(info, dict)
    assert info["param_type"] == "Regex"
    assert info["name"] == "regex"


def test_r1_empty_string_matches_when_pattern_allows():
    from click import Regex

    regex_type = Regex(r"^$")
    result = regex_type.convert("", None, None)
    assert result == ""


def test_r1_empty_string_fails_when_pattern_requires_content():
    from click import Regex
    from click import BadParameter

    regex_type = Regex(r"^.+$")
    with pytest.raises(BadParameter):
        regex_type.convert("", None, None)
