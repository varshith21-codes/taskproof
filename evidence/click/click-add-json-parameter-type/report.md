# Add a JSON parameter type with located parse errors

Task `click-add-json-parameter-type` for pallets/click 8.5.1 (base commit `cf19179e8e2fd54c601378cec9e0d21bb12b6fb1`). Axis: `value-parsing`. Area: `types.py`. Difficulty: medium (18 added lines in 2 file(s), 6 requirements, 15 feature tests; score 5.5 = added/40 + files + requirements/2 (easy < 3.5 <= medium < 5.5 <= hard)).

## Validation matrix

| Implementation | Expected reward | Reward |
|---|---|---|
| Base commit, unchanged (nop) | 0.0 | 0.0 |
| Reference solution (oracle), run 1, full suite | 1.0 | 1.0 |
| Reference solution (oracle), run 2, feature tests | 1.0 | 1.0 |
| Reference solution (oracle), run 3, feature tests | 1.0 | 1.0 |
| Second, independent solution | 1.0 | not shipped (failed, reward 0.0) |
| Reference with R1 left out | < 1.0 | NOT detected (reward 0.93); 1 R6 test also fails, so the requirements overlap |
| Reference with R2 left out | < 1.0 | reward 0.93: 1 of 2 R2 tests fail |
| Reference with R3 left out | < 1.0 | reward 0.60: 2 of 2 R3 tests fail; 2 R2 tests, 2 R4 tests also fail, so the requirements overlap |
| Reference with R4 left out | < 1.0 | no usable variant was generated |
| Reference with R5 left out | < 1.0 | reward 0.93: 1 of 4 R5 tests fail |
| Reference with R6 left out | < 1.0 | reward 0.53: 3 of 3 R6 tests fail; 4 R5 tests also fail, so the requirements overlap |
| Implementation that handles only the instruction's examples | < 1.0 | reward 0.60: 6 of 15 feature tests fail |
| 4 mutants of the reference solution | < 1.0 | 3 killed; score 1.0 |

Instruction examples run against the reference: example. All ran.

## Quality gate

Passed. Acceptance requires a mutation score of at least 0.80, a failing feature test for every requirement that is left out (unless a judge found the variant equivalent), a failing feature test for an implementation that handles only the instruction's examples, and no credible independent implementation that fails tests a judge attributed to the tests or the instruction.

## Requirements and tests

| ID | Requirement | Feature tests | Left-out check |
|---|---|---|---|
| R1 | `click.JSON` and `click.types.JSON` must be the same `JSONParamType` instance, and `click.JSON.name` must be exactly `"json"`. When an option uses `type=click.JSON` without an explicit metavar, its generated help must use `JSON` as the value placeholder. | `test_r1_json_metavar_override`, `test_r1_json_singleton_and_help` | NOT detected (reward 0.93); 1 R6 test also fails, so the requirements overlap |
| R2 | For every input string on which `json.loads` succeeds, `JSONParamType.convert` must return exactly the result of `json.loads` for that same string. This includes objects, arrays, escaped strings, integers and floating-point numbers, booleans, `null`, empty strings and containers, other falsy results, and input with leading or trailing JSON whitespace. In particular, decoding JSON `null` returns `None`, JSON `false` returns `False`, and empty JSON arrays and objects return empty Python containers. | `test_r2_more_valid_json_edge_cases`, `test_r2_valid_json_values` | reward 0.93: 1 of 2 R2 tests fail |
| R3 | When a command-line option or positional argument is declared with `type=click.JSON`, the command callback must receive the decoded Python value rather than the original command-line string. This callback behavior must work independently for both options and arguments. | `test_r3_argument_callback_receives_decoded_value`, `test_r3_option_callback_receives_decoded_value` | reward 0.60: 2 of 2 R3 tests fail; 2 R2 tests, 2 R4 tests also fail, so the requirements overlap |
| R4 | A string default on a JSON-typed parameter must be decoded when no command-line or environment value supplies the parameter. A value obtained from the parameter's environment variable must likewise be decoded as one complete JSON value; in particular, an environment value containing a JSON array must not be split at whitespace or otherwise divided into multiple values. Invalid strings from either source must fail through the same parameter-error behavior as other invalid JSON inputs. | `test_r4_environment_variable_decoding`, `test_r4_string_default_decoding` | no usable variant was generated |
| R5 | If decoding raises `json.JSONDecodeError`, `convert` must raise `click.BadParameter` instead of allowing the decoder exception to escape. The `BadParameter.message` must be exactly `{value!r} is not valid JSON: {error}`, using the original input value and the exact string of the decoder exception, including its reason, line, column, and character position. The exception's `param` and `ctx` attributes must be the same objects supplied to `convert`, including when either is `None`. | `test_r5_json_decode_error_formatting`, `test_r5_json_decode_error_preserves_param_and_ctx`, `test_r5_json_decode_error_with_context`, `test_r5_json_decode_error_with_none_param_and_ctx` | reward 0.93: 1 of 4 R5 tests fail |
| R6 | Through `CliRunner`, malformed, empty, whitespace-only, and multiline invalid values supplied to JSON-typed options or arguments must produce exit status 2. The output must contain Click's `Invalid value for ...` error followed by the exact detail from R5, with the decoder's actual line and column for the original input; a multiline error on a later line must not be reported generically as line 1. No `JSONDecodeError` may escape as the invocation's uncaught exception, and the output must contain neither a raw decoder exception nor a traceback. | `test_r6_cli_runner_invalid_json_exit_code_and_output`, `test_r6_cli_runner_invalid_json_with_param_ctx`, `test_r6_cli_runner_multiline_invalid_json_position` | reward 0.53: 3 of 3 R6 tests fail; 4 R5 tests also fail, so the requirements overlap |

## Mutation testing

Each mutant changes one operator, condition, constant or statement on a line the reference solution adds. A mutant is killed when the task's grader scores it below 1.0: a feature test fails, or an existing test fails (which scores 0).

3 of 4 mutants killed (3 by the feature tests). 1 survivors were judged equivalent or outside the specification and are excluded from the score (1.0; raw 0.75).

| Mutant | Change | Judged |
|---|---|---|
| m4 | src/click/types.py:348 return-none: `return "JSON"` -> `return None` | unspecified: Only __repr__ changes: repr(click.JSON) returns 'JSON' in the reference but raises TypeError in the variant. Representat |

## Test lists

- fail_to_pass: 15 hidden feature tests, all failing on the base commit and passing with the reference.
- pass_to_pass: 2434 existing tests that passed in every baseline run.
- Hidden tests excluded because they already pass on the base commit: 0.

## Hard-coding check

A model rewrote the reference so that it gives the documented result only for the inputs in the instruction's examples and does not apply the rule to any other input. The feature tests must score it below 1.0. Result: reward 0.60: 6 of 15 feature tests fail.

Change from the reference:

```diff
--- a/src/click/types.py
+++ b/src/click/types.py
@@ -338,10 +338,38 @@
         self, value: t.Any, param: Parameter | None, ctx: Context | None
     ) -> t.Any:
+        # Only handle the exact examples from the specification.
+        # For other inputs, return the value unchanged (skip JSON decoding).
         import json
 
-        try:
+        # Example 1: from R2
+        if value == ' [0, false, null, {"items": []}] ':
             return json.loads(value)
-        except json.JSONDecodeError as error:
-            self.fail(f"{value!r} is not valid JSON: {error}", param, ctx)
+        # Example 2: from R3 (option)
+        if value == '[1, true, null]':
+            return json.loads(value)
+        # Example 3: from R3 (argument) - note: the example passes '{"x": 2}'
+        if value == '{"x": 2}':
+            return json.loads(value)
+        # Example 4: from R4 (default)
+        if value == '{"enabled": true}':
+            return json.loads(value)
+        # Example 5: from R4 (environment)
+        if value == '[1, 2]':
+            return json.loads(value)
+        # Example 6: from R5 (empty string)
+        if value == '':
+            try:
+                json.loads(value)
+            except json.JSONDecodeError as error:
+                self.fail(f"{value!r} is not valid JSON: {error}", param, ctx)
+        # Example 7: from the final example (invoke with --data '[1, false, null]')
+        # Already covered by example 2.
+        # Example 8: from the final example (env var '[1, 2]')
+        # Already covered by example 5.
+        # Example 9: from the final example (empty string for --data)
+        # Already covered by example 6.
+
+        # For any other input, return the value unchanged (skip JSON decoding).
+        return value
 
     def __repr__(self) -> str:
```

Inputs used by each requirement's tests that the instruction does not mention:

- R1: `--data MY_JSON`, `--help`, `MY_JSON`
- R2: `\n	`, `  [1,2,3]  `, ` " spaced " `, ` spaced `, `""`, `-1`, `123.456`, `3.14`, `[1, 2, 3]`, `{"a": "\n\t"}`, `{"key": "value"}`, `{}`
- R3: `Type: `, `Type: dict`, `Type: list`, `Value: `, `Value: [1, True, None]`, `Value: {'x': 42}`, `Value: {'y': 'test'}`, `{"x": 42}`, `{"y": "test"}`
- R4: `[1, 2, "three"]`, `[1, 2, 'three']\n`, `{'enabled': True}\n`
- R5: none: these tests only use values from the instruction
- R6: ` is not valid JSON: Expecting value: line 2 column 3 (char 4)`, `Error: Invalid value for 'JSON':`, `Should not reach here`, `[\n  x\n]`

## Generation history

- novelty: ok=True, reason=The proposal introduces a new JSON parameter type with detailed error reporting,
- solution: model=bedrock:global.moonshotai.kimi-k3.1, patch_lines=55
- tests-lint: 
- tests-dropped: tests=test_existing_behavior_unchanged_for_non_json, test_light_imports_not_violated, reason=broke a test-writing rule
- check: round=0, ok=False, kind=diagnose, hidden_tests=12, fail_to_pass=9
- diagnosis: round=0, verdict=tests, explanation=The test failures are due to test code that makes incorrect assumptions about Cl, fix=Update the test file with these corrections:

1. In `test_r5_json_decode_error_w, model=bedrock:deepseek.v3.2
- check: round=1, ok=True, kind=, hidden_tests=12, fail_to_pass=12
- harden: gaps=1, tests_added=test_r5_json_decode_error_preserves_param_and_ctx, test_r5_json_decode_error_wit, kept=3
- second-solution: status=failed, reward=0.0, failing=0, verdict=

## Models

- ablator: `bedrock:deepseek.v3.2`
- novelty_judge: `bedrock:deepseek.v3.2`
- proposer: `bedrock:global.moonshotai.kimi-k3.1`
- solver: `bedrock:global.moonshotai.kimi-k3.1`
- solver_alt: `bedrock:deepseek.v3.2`
- spec_writer: `bedrock:global.moonshotai.kimi-k3.1`
- test_writer: `bedrock:qwen.qwen3-coder-480b-a35b-v1:0`
