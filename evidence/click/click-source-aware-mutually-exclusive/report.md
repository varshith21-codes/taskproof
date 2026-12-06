# Add source-aware mutually exclusive parameter groups

Task `click-source-aware-mutually-exclusive` for pallets/click 8.5.1 (base commit `cf19179e8e2fd54c601378cec9e0d21bb12b6fb1`). Axis: `cross-parameter-rules`. Area: `decorators.py`. Difficulty: hard (102 added lines in 2 file(s), 6 requirements, 16 feature tests; score 7.5 = added/40 + files + requirements/2 (easy < 3.5 <= medium < 5.5 <= hard)).

## Validation matrix

| Implementation | Expected reward | Reward |
|---|---|---|
| Base commit, unchanged (nop) | 0.0 | 0.0 |
| Reference solution (oracle), run 1, full suite | 1.0 | 1.0 |
| Reference solution (oracle), run 2, feature tests | 1.0 | 1.0 |
| Reference solution (oracle), run 3, feature tests | 1.0 | 1.0 |
| Second, independent solution | 1.0 | not shipped (failed, reward 0.38; a judge found the second solution wrong) |
| Reference with R1 left out | < 1.0 | reward 0.75: 4 of 4 R1 tests fail |
| Reference with R2 left out | < 1.0 | reward 0.56: 2 of 2 R2 tests fail; 2 R4 tests, 2 R5 tests, 1 R6 test also fail, so the requirements overlap |
| Reference with R3 left out | < 1.0 | reward 0.88: 1 of 3 R3 tests fail; 1 R6 test also fails, so the requirements overlap |
| Reference with R4 left out | < 1.0 | reward 0.69: 2 of 3 R4 tests fail; 2 R5 tests, 1 R6 test also fail, so the requirements overlap |
| Reference with R5 left out | < 1.0 | NOT detected (reward 1.0) |
| Reference with R6 left out | < 1.0 | NOT detected (reward 1.0) |
| Implementation that handles only the instruction's examples | < 1.0 | reward 0.81: 3 of 16 feature tests fail |
| 40 mutants of the reference solution | < 1.0 | 35 killed; score 0.97 |

Instruction examples run against the reference: example. All ran.

## Quality gate

Passed. Acceptance requires a mutation score of at least 0.80, a failing feature test for every requirement that is left out (unless a judge found the variant equivalent), a failing feature test for an implementation that handles only the instruction's examples, and no credible independent implementation that fails tests a judge attributed to the tests or the instruction.

## Requirements and tests

| ID | Requirement | Feature tests | Left-out check |
|---|---|---|---|
| R1 | The decorator factory validates its declaration immediately. Zero names, one name, any repeated name, an empty-string name, or any non-string name raises ValueError. Two or more distinct, non-empty strings pass this declaration validation; matching those names to parameters is separate command validation. | `test_r1_empty_string_name`, `test_r1_non_string_name`, `test_r1_repeated_names`, `test_r1_zero_names` | reward 0.75: 4 of 4 R1 tests fail |
| R2 | Each name identifies a Python parameter name, Parameter.name, on the completed command, including when its CLI spelling differs. The decorator works both on a callback before @click.command creates the command and directly on the resulting Command. An unmatched name raises ValueError when @click.command constructs the command in the callback form, or when the group decorator is applied in the existing-Command form. Valid groups have the same invocation behavior in either placement. | `test_r2_unmatched_name_in_callback_form`, `test_r2_unmatched_name_in_command_form` | reward 0.56: 2 of 2 R2 tests fail; 2 R4 tests, 2 R5 tests, 1 R6 test also fail, so the requirements overlap |
| R3 | For an otherwise valid invocation, normal parsing and callback execution occur when zero members or exactly one member has a source other than ParameterSource.DEFAULT. In particular, supplying nothing succeeds even when several members have non-empty ordinary defaults, and supplying one member does not prevent the other members from receiving their ordinary defaults. | `test_r3_all_defaults_allowed`, `test_r3_argument_with_default_and_option_supplied`, `test_r3_one_explicit_with_defaults` | reward 0.88: 1 of 3 R3 tests fail; 1 R6 test also fails, so the requirements overlap |
| R4 | If resolved values give two or more members sources from COMMANDLINE, ENVIRONMENT, DEFAULT_MAP, or PROMPT, in any same-source or mixed-source combination, invocation fails with click.UsageError before the command callback is invoked. This also applies when more than two members are supplied. CliRunner.invoke reports the failure as a usage error with exit code 2, and callback side effects do not occur. | `test_r4_envvar_fallback_does_not_cause_false_conflict`, `test_r4_three_mixed_sources`, `test_r4_two_from_commandline` | reward 0.69: 2 of 3 R4 tests fail; 2 R5 tests, 1 R6 test also fail, so the requirements overlap |
| R5 | The UsageError message is exactly `Mutually exclusive parameters: {specs}`, where {specs} contains Parameter.spec for every supplied member and no member sourced solely from DEFAULT, joined by `, ` in the decorator's original argument order rather than command-line or parameter-declaration order. All supplied members are listed when more than two conflict. Standard Click usage-error rendering remains in effect, so the rendered error line is `Error: Mutually exclusive parameters: {specs}`. | `test_r5_more_than_two_conflicts`, `test_r5_spec_order_not_declaration_order` | NOT detected (reward 1.0) |
| R6 | Conflict detection depends only on parameter source, not truthiness or equality. Explicitly supplied values such as 0, False, and the empty string count as supplied, and two members conflict even when their values are equal or false-y. Values sourced solely from DEFAULT never count, including non-empty defaults and defaults equal to another member's supplied value; one explicit false-y value with all other members at DEFAULT therefore allows the callback to run. | `test_r6_default_values_do_not_conflict`, `test_r6_falsey_values_conflict` | NOT detected (reward 1.0) |

## Mutation testing

Each mutant changes one operator, condition, constant or statement on a line the reference solution adds. A mutant is killed when the task's grader scores it below 1.0: a feature test fails, or an existing test fails (which scores 0).

35 of 40 mutants killed (35 by the feature tests). 4 survivors were judged equivalent or outside the specification and are excluded from the score (0.97; raw 0.88).

| Mutant | Change | Judged |
|---|---|---|
| m5 | src/click/decorators.py:145 return-none: `return ParameterSource.ENVIRONMENT` -> `return None` | equivalent: This helper's result is used only by '_...source(...) is not ParameterSource.DEFAULT'. Returning None instead of ENVIRON |
| m12 | src/click/decorators.py:154 return-none: `return ParameterSource.ENVIRONMENT` -> `return None` | equivalent: None is still distinct from ParameterSource.DEFAULT under the identity test used by _check_mutually_exclusive. Thus this |
| m14 | src/click/decorators.py:218 remove-call: `update_wrapper(new_callback, callback)` -> `pass` | unspecified: Removing update_wrapper changes wrapper metadata such as __name__, __doc__, __dict__, and __wrapped__. Parsing, source c |
| m18 | src/click/decorators.py:157 return-none: `return ParameterSource.DEFAULT_MAP` -> `return None` | equivalent: Returning None instead of DEFAULT_MAP has the same supplied/not-supplied result because the sole consumer checks whether |
| m33 | src/click/decorators.py:166 return-none: `return param.human_readable_name` -> `return None` | gap: The changed return is reached for arguments, whose opts list is empty. A conflict involving an argument therefore puts N |

## Test lists

- fail_to_pass: 16 hidden feature tests, all failing on the base commit and passing with the reference.
- pass_to_pass: 2434 existing tests that passed in every baseline run.
- Hidden tests excluded because they already pass on the base commit: 0.

## Hard-coding check

A model rewrote the reference so that it gives the documented result only for the inputs in the instruction's examples and does not apply the rule to any other input. The feature tests must score it below 1.0. Result: reward 0.81: 3 of 16 feature tests fail.

Change from the reference:

```diff
--- a/src/click/decorators.py
+++ b/src/click/decorators.py
@@ -170,5 +170,14 @@
     ctx: Context, groups: list[tuple[Parameter, ...]]
 ) -> None:
+    # Only check for the exact examples from the specification.
+    example_groups = [
+        ("input_file", "input_url"),
+        ("first", "second", "third"),
+    ]
     for group in groups:
+        param_names = tuple(param.name for param in group)
+        if param_names not in example_groups:
+            continue
+
         supplied = [
             param
```

Inputs used by each requirement's tests that the instruction does not mention:

- R1: `123`
- R2: none: these tests only use values from the instruction
- R3: `--a`, `--b`, `--output-file`, `A/B\n`, `default.txt`, `default.txt/out.txt\n`, `explicit/B\n`, `out.txt`, `output_file`
- R4: `--a`, `--b`, `--second`, `A_REAL`, `A/x\n`, `Error: Mutually exclusive parameters: --first, --second\n`, `SECOND`, `cmd-value`, `env-value`, `ignored`
- R5: `--second`, `Error: Mutually exclusive parameters: --first, --second, --third\n`, `Error: Mutually exclusive parameters: --third, --first\n`
- R6: `--second`, `0/False\n`, `Error: Mutually exclusive parameters: --first, --second\n`

## Generation history

- novelty: ok=True, reason=The proposed feature introduces a new decorator `click.mutually_exclusive()` wit
- solution: model=bedrock:global.moonshotai.kimi-k3.1, patch_lines=137
- tests-lint: 
- tests-dropped: tests=test_backward_compatibility_without_feature, test_decorator_on_existing_command,, reason=broke a test-writing rule
- check: round=0, ok=False, kind=diagnose, hidden_tests=12, fail_to_pass=7
- diagnosis: round=0, verdict=solution, explanation=The reference implementation has two critical bugs that cause test failures:
1. , fix=Fix the implementation by:
1. Replace `param.spec` with the correct way to get p, model=bedrock:deepseek.v3.2
- check: round=1, ok=False, kind=diagnose, hidden_tests=12, fail_to_pass=8
- diagnosis: round=1, verdict=solution, explanation=The reference implementation incorrectly assumes Parameter objects have a `value, fix=In `_mutually_exclusive_parameter_source`, replace `param.value_from_default_map, model=bedrock:deepseek.v3.2
- check: round=2, ok=False, kind=diagnose, hidden_tests=12, fail_to_pass=11
- diagnosis: round=2, verdict=solution, explanation=The reference implementation's `_mutually_exclusive_parameter_source` function i, fix=Modify the hidden test `test_r4_three_mixed_sources` to define envvar on the opt, model=bedrock:deepseek.v3.2
- check: round=3, ok=True, kind=, hidden_tests=12, fail_to_pass=12
- harden: gaps=4, tests_added=test_r1_empty_string_name, test_r1_non_string_name, test_r2_argument_specs_in_me, kept=3
- harden: gaps=1, tests_added=test_r4_arguments_conflict, test_r4_mixed_argument_and_option_conflict, test_r3_, kept=1
- second-solution: status=failed, reward=0.375, failing=10, verdict=solution

## Models

- ablator: `bedrock:deepseek.v3.2`
- novelty_judge: `bedrock:deepseek.v3.2`
- proposer: `bedrock:global.moonshotai.kimi-k3.1`
- solver: `bedrock:global.moonshotai.kimi-k3.1`
- solver_alt: `bedrock:deepseek.v3.2`
- spec_writer: `bedrock:global.moonshotai.kimi-k3.1`
- test_writer: `bedrock:qwen.qwen3-coder-480b-a35b-v1:0`
