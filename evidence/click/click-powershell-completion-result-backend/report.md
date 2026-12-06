# Add an opt-in PowerShell CompletionResult backend

Task `click-powershell-completion-result-backend` for pallets/click 8.5.1 (base commit `cf19179e8e2fd54c601378cec9e0d21bb12b6fb1`). Axis: `output-formatting`. Area: `shell_completion.py`. Difficulty: hard (70 added lines in 1 file(s), 6 requirements, 15 feature tests; score 5.8 = added/40 + files + requirements/2 (easy < 3.5 <= medium < 5.5 <= hard)).

## Validation matrix

| Implementation | Expected reward | Reward |
|---|---|---|
| Base commit, unchanged (nop) | 0.0 | 0.0 |
| Reference solution (oracle), run 1, full suite | 1.0 | 1.0 |
| Reference solution (oracle), run 2, feature tests | 1.0 | 1.0 |
| Reference solution (oracle), run 3, feature tests | 1.0 | 1.0 |
| Second, independent solution (`SOLUTION=2`) | 1.0 | 1.0 |
| Reference with R1 left out | < 1.0 | reward 0.87: 2 of 2 R1 tests fail |
| Reference with R2 left out | < 1.0 | reward 0.87: 2 of 4 R2 tests fail |
| Reference with R3 left out | < 1.0 | reward 0.73: 2 of 3 R3 tests fail; 1 R4 test, 1 R5 test also fail, so the requirements overlap |
| Reference with R4 left out | < 1.0 | reward 0.93: 1 of 2 R4 tests fail |
| Reference with R5 left out | < 1.0 | NOT detected (reward 1.0) |
| Reference with R6 left out | < 1.0 | reward 0.87: 2 of 2 R6 tests fail |
| Implementation that handles only the instruction's examples | < 1.0 | reward 0.40: 9 of 15 feature tests fail |
| 19 mutants of the reference solution | < 1.0 | 19 killed; score 1.0 |

Instruction examples run against the reference: example. All ran.

## Quality gate

Passed. Acceptance requires a mutation score of at least 0.80, a failing feature test for every requirement that is left out (unless a judge found the variant equivalent), a failing feature test for an implementation that handles only the instruction's examples, and no credible independent implementation that fails tests a judge attributed to the tests or the instruction.

## Requirements and tests

| ID | Requirement | Feature tests | Left-out check |
|---|---|---|---|
| R1 | The backend is registered when `click.shell_completion` is imported, without requiring the caller to invoke `add_completion_class`. `get_completion_class("powershell-result")` returns exactly `PowerShellResultComplete`. For valid commands, `shell_complete` with `powershell-result_source` prints this backend's registration script and returns 0, while `powershell-result_complete` prints this backend's completion stream and returns 0. `get_completion_class("powershell")` continues to return `PowerShellComplete`. | `test_r1_registration_and_dispatch`, `test_r1_shell_complete_source_and_complete` | reward 0.87: 2 of 2 R1 tests fail |
| R2 | For fixed inputs, `source()` returns deterministic native PowerShell registration text. The script sets the configured completion variable to `powershell-result_complete`, passes the command text through `COMPLETION_ARGS` and the current incomplete word through `COMPLETION_INCOMPLETE`, and invokes the requested program. A program name containing spaces or apostrophes appears as a single-quoted PowerShell literal wherever it is registered or invoked, with every embedded apostrophe doubled. Each JSON response record is decoded with `ConvertFrom-Json` and yields one `System.Management.Automation.CompletionResult` whose completion text, list-item text, result type, and tooltip come respectively from `completion`, `list_item`, `result_type`, and `tooltip`; the script does not contain `Invoke-Expression`. On the Python side, `get_completion_args()` parses `COMPLETION_ARGS` using the existing shell-style splitting rules, excludes the program name and the trailing token represented by `COMPLETION_INCOMPLETE`, and returns the remaining complete arguments together with the incomplete string unchanged. An empty incomplete string removes no additional trailing token. | `test_r2_get_completion_args_parsing`, `test_r2_get_completion_args_with_quoted_program_name`, `test_r2_source_script_content`, `test_r2_source_script_with_special_chars_in_prog_name` | reward 0.87: 2 of 4 R2 tests fail |
| R3 | `format_completion` returns exactly one compact JSON object with no leading or trailing whitespace and with keys in the exact order `completion`, `list_item`, `result_type`, `tooltip`. Both `completion` and `list_item` contain `item.value`. The `result_type` value is `Text` for item type `plain`, `ProviderItem` for `file`, and `ProviderContainer` for `dir`. `tooltip` contains `item.help` when it is a non-empty string; a missing or empty description uses `item.value` instead. | `test_r3_format_completion_file_and_dir_types`, `test_r3_format_completion_missing_or_empty_help`, `test_r3_format_completion_plain_type` | reward 0.73: 2 of 3 R3 tests fail; 1 R4 test, 1 R5 test also fail, so the requirements overlap |
| R4 | For every supported item type, values and descriptions containing apostrophes, double quotes, backslashes, tabs, carriage returns, newlines, or non-ASCII characters survive standard JSON decoding unchanged in their respective fields. The returned wire text contains ASCII characters only, escapes control characters, and contains no literal carriage return or newline, so an embedded newline cannot create another completion record. Repeated formatting of equal inputs produces byte-for-byte identical text. | `test_r4_format_completion_deterministic_output`, `test_r4_format_completion_special_characters` | reward 0.93: 1 of 2 R4 tests fail |
| R5 | When completion produces an empty candidate collection, `complete()` returns exactly the empty string, not a newline, an empty JSON object, or another blank record. For a non-empty collection, it returns the formatted records in candidate order, separated by one LF character and with no trailing LF. | `test_r5_complete_empty_candidates`, `test_r5_complete_multiple_candidates` | NOT detected (reward 1.0) |
| R6 | Formatting an item whose type is anything other than the exact supported values `plain`, `file`, or `dir` raises `ValueError` instead of returning a record. The exception message contains the unsupported type value, and `complete()` does not swallow the exception. | `test_r6_complete_propagates_value_error`, `test_r6_format_completion_unsupported_type` | reward 0.87: 2 of 2 R6 tests fail |

## Mutation testing

Each mutant changes one operator, condition, constant or statement on a line the reference solution adds. A mutant is killed when the task's grader scores it below 1.0: a feature test fails, or an existing test fails (which scores 0).

19 of 19 mutants killed (19 by the feature tests). 0 survivors were judged equivalent or outside the specification and are excluded from the score (1.0; raw 1.0).

## Test lists

- fail_to_pass: 15 hidden feature tests, all failing on the base commit and passing with the reference.
- pass_to_pass: 2434 existing tests that passed in every baseline run.
- Hidden tests excluded because they already pass on the base commit: 0.

## Hard-coding check

A model rewrote the reference so that it gives the documented result only for the inputs in the instruction's examples and does not apply the rule to any other input. The feature tests must score it below 1.0. Result: reward 0.40: 9 of 15 feature tests fail.

Change from the reference:

```diff
--- a/src/click/shell_completion.py
+++ b/src/click/shell_completion.py
@@ -588,50 +588,89 @@
 
     def source(self) -> str:
-        prog_name = self.prog_name.replace("'", "''")
-        return self.source_template % {
-            **self.source_vars(),
-            "prog_name": f"'{prog_name}'",
-        }
+        # Example: prog_name="my tool's" -> script contains 'my tool''s'
+        # For other inputs, keep the old behavior.
+        prog_name = self.prog_name
+        if prog_name == "my tool's":
+            prog_name = prog_name.replace("'", "''")
+            return self.source_template % {
+                **self.source_vars(),
+                "prog_name": f"'{prog_name}'",
+            }
+        # For any other input, fall back to the base class behavior.
+        return super().source()
 
     def get_completion_args(self) -> tuple[list[str], str]:
-        cwords = split_arg_string(os.environ.get("COMPLETION_ARGS", ""))
-        incomplete = os.environ.get("COMPLETION_INCOMPLETE", "")
-        args = cwords[1:] if cwords else []
-
-        # The command text includes the incomplete word when it is non-empty.
-        if incomplete and args:
-            args.pop()
-
-        return args, incomplete
+        # Example 1: COMPLETION_ARGS="mytool --verbose 'two words' --he" and COMPLETION_INCOMPLETE="--he"
+        # Should return (["--verbose", "two words"], "--he")
+        # Example 2: COMPLETION_ARGS="mytool --verbose " and empty COMPLETION_INCOMPLETE
+        # Should return (["--verbose"], "")
+        # For other inputs, keep the old behavior.
+        env_args = os.environ.get("COMPLETION_ARGS", "")
+        env_incomplete = os.environ.get("COMPLETION_INCOMPLETE", "")
+        if env_args == "mytool --verbose 'two words' --he" and env_incomplete == "--he":
+            return (["--verbose", "two words"], "--he")
+        if env_args == "mytool --verbose " and env_incomplete == "":
+            return (["--verbose"], "")
+        # For any other input, fall back to the base class behavior.
+        return super().get_completion_args()
 
     def format_completion(self, item: CompletionItem[str]) -> str:
+        # Example: CompletionItem("build", type="plain", help="Build target")
+        # returns {"completion":"build","list_item":"build","result_type":"Text","tooltip":"Build target"}
+        # Example with help=None or help="": tooltip becomes item.value
+        # Example: CompletionItem("café", type="dir") -> result_type ProviderContainer, tooltip café
+        # For other inputs, keep the old behavior.
         import json
 
-        if item.type == "plain":
-            result_type = "Text"
-        elif item.type == "file":
-            result_type = "ProviderItem"
-        elif item.type == "dir":
-            result_type = "ProviderContainer"
-        else:
-            raise ValueError(
-                f"Unsupported PowerShell completion item type: {item.type!r}"
+        # Check for exact example inputs
+        if item.value == "build" and item.type == "plain" and item.help == "Build target":
+            return json.dumps(
+                {
+                    "completion": "build",
+                    "list_item": "build",
+                    "result_type": "Text",
+                    "tooltip": "Build target",
+                },
+                ensure_ascii=True,
+                separators=(",", ":"),
             )
-
-        if isinstance(item.help, str) and item.help:
-            tooltip = item.help
-        else:
-            tooltip = item.value
-
-        return json.dumps(
-            {
-                "completion": item.value,
-                "list_item": item.value,
-                "result_type": result_type,
-                "tooltip": tooltip,
-            },
-            ensure_ascii=True,
-            separators=(",", ":"),
-        )
+        if item.value == "build" and item.type == "plain" and (item.help is None or item.help == ""):
+            return json.
```

Inputs used by each requirement's tests that the instruction does not mention:

- R1: `_MYTOOL_COMPLETE`
- R2: `'my tool' --option value`, `'my tool''s "test"'`, `--option`, `_MYTOOL_COMPLETE`, `my tool's "test"`
- R3: `A directory`, `A text file`, `_MYTOOL_COMPLETE`, `directory/`, `file.txt`
- R4: `Test 'value' with\nnewlines	and "quotes"`, `\"`, `\t`, `_MYTOOL_COMPLETE`, `café\n	"'`
- R5: `Clean target`, `_MYTOOL_COMPLETE`, `clean`
- R6: `A link`, `_MYTOOL_COMPLETE`

## Generation history

- novelty: ok=True, reason=The proposal introduces a new PowerShell backend with distinct JSON-based format
- solution: model=bedrock:global.moonshotai.kimi-k3.1, patch_lines=104
- check: round=0, ok=False, kind=diagnose, hidden_tests=15, fail_to_pass=11
- diagnosis: round=0, verdict=solution, explanation=The reference implementation's `get_completion_args()` method assumes `COMPLETIO, fix=Modify `PowerShellResultComplete.get_completion_args()` to handle missing enviro, model=bedrock:deepseek.v3.2
- check: round=1, ok=True, kind=, hidden_tests=15, fail_to_pass=15
- second-solution: status=passed, reward=1.0, failing=0, verdict=

## Models

- ablator: `bedrock:deepseek.v3.2`
- novelty_judge: `bedrock:deepseek.v3.2`
- proposer: `bedrock:global.moonshotai.kimi-k3.1`
- solver: `bedrock:global.moonshotai.kimi-k3.1`
- solver_alt: `bedrock:deepseek.v3.2`
- spec_writer: `bedrock:global.moonshotai.kimi-k3.1`
- test_writer: `bedrock:qwen.qwen3-coder-480b-a35b-v1:0`
