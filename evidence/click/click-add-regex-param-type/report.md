# Add Regex parameter type for string pattern validation

Task `click-add-regex-param-type` for pallets/click 8.5.1 (base commit `cf19179e8e2fd54c601378cec9e0d21bb12b6fb1`). Axis: `value-parsing`. Area: `types.py`. Difficulty: medium (53 added lines in 2 file(s), 4 requirements, 25 feature tests; score 5.3 = added/40 + files + requirements/2 (easy < 3.5 <= medium < 5.5 <= hard)).

## Validation matrix

| Implementation | Expected reward | Reward |
|---|---|---|
| Base commit, unchanged (nop) | 0.0 | 0.0 |
| Reference solution (oracle), run 1, full suite | 1.0 | 1.0 |
| Reference solution (oracle), run 2, feature tests | 1.0 | 1.0 |
| Reference solution (oracle), run 3, feature tests | 1.0 | 1.0 |
| Second, independent solution (`SOLUTION=2`) | 1.0 | 1.0 |
| Reference with R1 left out | < 1.0 | reward 0.76: 4 of 7 R1 tests fail; 2 R2 tests also fail, so the requirements overlap |
| Reference with R2 left out | < 1.0 | reward 0.80: 5 of 7 R2 tests fail |
| Reference with R3 left out | < 1.0 | reward 0.76: 3 of 3 R3 tests fail; 1 R1 test, 2 R2 tests also fail, so the requirements overlap |
| Reference with R4 left out | < 1.0 | reward 0.88: 3 of 8 R4 tests fail |
| 12 mutants of the reference solution | < 1.0 | 10 killed; score 0.83 |

The second solution first scored 0.86. A judge attributed its failures to the tests rather than to the implementation, so these 4 feature tests were removed and the task was checked and measured again: `test_r1_convert_none_returns_none`, `test_r3_error_message_preserves_raw_pattern_string`, `test_r3_error_message_uses_pattern_string_for_precompiled`, `test_r3_message_format_exact`.

Instruction examples run against the reference: example. All ran.

## Quality gate

Passed. Acceptance requires a mutation score of at least 0.80, a failing feature test for every requirement that is left out (unless a judge found the variant equivalent), and no credible independent implementation that fails tests a judge attributed to the tests or the instruction.

## Requirements and tests

| ID | Requirement | Feature tests | Left-out check |
|---|---|---|---|
| R1 | When `convert(value, param, ctx)` or calling a `Regex` instance with a non-`None` string value, if the string matches the specified pattern completely (`fullmatch`), return the string value unchanged. | `test_r1_convert_matching_string_returns_unchanged`, `test_r1_convert_matching_string_with_different_pattern`, `test_r1_direct_call_equivalent_to_convert`, `test_r1_direct_call_none_returns_none`, `test_r1_empty_string_fails_when_pattern_requires_content`, `test_r1_empty_string_matches_when_pattern_allows`, `test_r1_pattern_attribute_is_compiled` | reward 0.76: 4 of 7 R1 tests fail; 2 R2 tests also fail, so the requirements overlap |
| R2 | When `case_sensitive` is `False`, pattern matching must ignore character case (`re.IGNORECASE`), whether `pattern` was passed as a raw string or a precompiled `re.Pattern` object. When `case_sensitive` is `True` (default), character casing must be strictly matched. | `test_r2_case_insensitive_matches_uppercase`, `test_r2_case_insensitive_with_precompiled_pattern`, `test_r2_case_sensitive_true_strict_matching`, `test_r2_case_sensitive_true_with_precompiled_pattern`, `test_r2_pattern_attribute_flags_match_case_sensitivity`, `test_r2_precompiled_pattern_flags_respected_when_case_sensitive_false`, `test_r2_precompiled_pattern_flags_respected_when_case_sensitive_true` | reward 0.80: 5 of 7 R2 tests fail |
| R3 | When the input string does not match the pattern completely, raise a `click.BadParameter` exception containing the message formatted as `f"{value!r} does not match pattern {pattern_str!r}."` where `pattern_str` is the string representation of the regular expression pattern. | `test_r3_case_sensitive_true_exact_error_message`, `test_r3_non_matching_message_format`, `test_r3_non_matching_raises_badparameter` | reward 0.76: 3 of 3 R3 tests fail; 1 R1 test, 2 R2 tests also fail, so the requirements overlap |
| R4 | Calling `to_info_dict()` on a `Regex` instance returns a `RegexInfoDict` dictionary retaining all standard `ParamTypeInfoDict` fields (`"param_type"`: `"Regex"`, `"name"`: `"regex"`) and adding keys `"pattern"` (set to the string pattern) and `"case_sensitive"` (set to the boolean flag). | `test_r4_class_attribute_name_is_regex`, `test_r4_param_type_and_name_in_info_dict`, `test_r4_regex_exported_from_click_and_click_types`, `test_r4_regex_info_dict_type_exists`, `test_r4_to_info_dict_contains_required_keys`, `test_r4_to_info_dict_pattern_is_string_not_compiled`, `test_r4_to_info_dict_returns_regex_info_dict_type`, `test_r4_to_info_dict_values_correct` | reward 0.88: 3 of 8 R4 tests fail |

## Mutation testing

Each mutant changes one operator, condition, constant or statement on a line the reference solution adds. A mutant is killed when the task's grader scores it below 1.0: a feature test fails, or an existing test fails (which scores 0).

10 of 12 mutants killed (10 by the feature tests). 0 survivors were judged equivalent or outside the specification and are excluded from the score (0.83; raw 0.83).

| Mutant | Change | Judged |
|---|---|---|
| m4 | src/click/types.py:352 constant: `True` -> `False` | unclassified:  |
| m9 | src/click/types.py:361 constant: `0` -> `1` | gap: The flag '1' corresponds to 're.I' (re.IGNORECASE) in some older Python versions or is a common confusion, but in modern |

## Test lists

- fail_to_pass: 25 hidden feature tests, all failing on the base commit and passing with the reference.
- pass_to_pass: 2434 existing tests that passed in every baseline run.
- Hidden tests excluded because they already pass on the base commit: 0.

## Hard-coding check

Inputs used by each requirement's tests that the instruction does not mention:

- R1: `AB-1234`, `^$`, `^.+$`, `^[A-Z]{2}-\d{4}$`
- R2: `XYZ`
- R3: `'ABC' does not match pattern '^[a-z]+$'.`
- R4: `^[A-Z]{3}$`, `^\d+$`

## Generation history

- novelty: ok=True, reason=Click currently does not provide a built-in `Regex` parameter type for regular e
- solution: model=gemini:gemini-3.6-flash, patch_lines=95
- tests-lint: 
- tests-dropped: tests=test_choice_still_works, test_cli_integration_case_insensitive, test_cli_integra, reason=broke a test-writing rule
- check: round=0, ok=False, kind=diagnose, hidden_tests=13, fail_to_pass=11
- diagnosis: round=0, verdict=solution, explanation=The reference solution fails the constraint 'Calling a Regex instance with None , fix=Update `Regex.convert` in `src/click/types.py` to check `if value is None: retur, model=gemini:gemini-3.5-flash-lite
- check: round=1, ok=True, kind=, hidden_tests=13, fail_to_pass=13
- harden: gaps=1, tests_added=test_r1_direct_call_equivalent_to_convert, test_r1_direct_call_none_returns_none, kept=13
- harden: gaps=1, tests_added=test_r2_case_sensitive_true_flags_zero, test_r2_case_sensitive_false_flags_ignor, kept=3
- disputed-tests-removed: tests=test_r1_convert_none_returns_none, test_r3_error_message_preserves_raw_pattern_s, second_solution_reward=1.0
- second-solution: status=passed, reward=1.0, failing=0, verdict=tests

## Models

- ablator: `gemini:gemini-3.1-flash-lite`
- novelty_judge: `gemini:gemini-3.5-flash`
- proposer: `gemini:gemini-3.6-flash`
- solver: `gemini:gemini-3.6-flash`
- solver_alt: `gemini:gemini-3.5-flash-lite`
- spec_writer: `gemini:gemini-3.6-flash`
- test_writer: `nvidia:nvidia/nemotron-3-ultra-550b-a55b`
