# Add validated subcommand aliases to CommandCollection

Task `click-command-collection-aliases` for pallets/click 8.5.1 (base commit `cf19179e8e2fd54c601378cec9e0d21bb12b6fb1`). Axis: `lookup-dispatch`. Area: `core.py:CommandCollection`. Difficulty: medium (41 added lines in 1 file(s), 6 requirements, 19 feature tests; score 5.0 = added/40 + files + requirements/2 (easy < 3.5 <= medium < 5.5 <= hard)).

## Validation matrix

| Implementation | Expected reward | Reward |
|---|---|---|
| Base commit, unchanged (nop) | 0.0 | 0.0 |
| Reference solution (oracle), run 1, full suite | 1.0 | 1.0 |
| Reference solution (oracle), run 2, feature tests | 1.0 | 1.0 |
| Reference solution (oracle), run 3, feature tests | 1.0 | 1.0 |
| Second, independent solution (`SOLUTION=2`) | 1.0 | 1.0 |
| Reference with R1 left out | < 1.0 | no usable variant was generated |
| Reference with R2 left out | < 1.0 | reward 0.95: 1 of 4 R2 tests fail |
| Reference with R3 left out | < 1.0 | reward 0.89: 2 of 3 R3 tests fail |
| Reference with R4 left out | < 1.0 | reward 0.89: 2 of 3 R4 tests fail |
| Reference with R5 left out | < 1.0 | reward 0.89: 2 of 2 R5 tests fail |
| Reference with R6 left out | < 1.0 | reward 0.74: 5 of 5 R6 tests fail |
| Implementation that handles only the instruction's examples | < 1.0 | reward 0.42: 11 of 19 feature tests fail |
| 33 mutants of the reference solution | < 1.0 | 31 killed; score 1.0 |

Instruction examples run against the reference: example. All ran.

## Quality gate

Passed. Acceptance requires a mutation score of at least 0.80, a failing feature test for every requirement that is left out (unless a judge found the variant equivalent), a failing feature test for an implementation that handles only the instruction's examples, and no credible independent implementation that fails tests a judge attributed to the tests or the instruction.

## Requirements and tests

| ID | Requirement | Feature tests | Left-out check |
|---|---|---|---|
| R1 | Each key in `aliases` is an alternate invocation name and each value is the canonical command name to look up. Multiple aliases may name the same canonical target. Construction takes a behavioral snapshot of the mapping: later additions, removals, or changes to the caller's mapping must not affect lookup or subsequent source validation. Passing `None`, omitting `aliases`, or passing an empty mapping configures no aliases; an empty mapping is valid. | `test_r1_alias_mapping_behavioral_snapshot`, `test_r1_none_empty_omitted_aliases` | no usable variant was generated |
| R2 | For `get_command`, an alias is resolved by looking up its canonical target through the normal collection lookup: the collection's own commands retain their existing precedence, followed by sources in their current order. The same target selection applies during CLI dispatch, and the first matching command therefore wins when several sources provide the canonical name. Names not present as alias keys retain their previous lookup behavior. A canonical target does not have to exist when the collection is constructed; if it cannot be found at lookup time, `get_command` returns `None` just as it does for another unresolved name. | `test_r2_alias_resolution_order`, `test_r2_alias_respects_collection_precedence_over_sources`, `test_r2_alias_target_not_found`, `test_r2_non_alias_names_retain_previous_lookup_behavior` | reward 0.95: 1 of 4 R2 tests fail |
| R3 | Construction raises `ValueError` for any of these invalid mappings: an alias or canonical target that is not a string; an alias or canonical target equal to the empty string; a self-alias where the two names are equal; or an alias chain where any canonical target is also an alias key, regardless of mapping order. Construction also raises `ValueError` if an alias equals a canonical command name registered in any initial source, even when that command and the alias's target come from different sources. These checks do not require the canonical target to be registered, and multiple aliases for one target remain valid. | `test_r3_alias_conflicts_with_source_command`, `test_r3_invalid_mappings`, `test_r3_multiple_valid_aliases_for_same_target` | reward 0.89: 2 of 3 R3 tests fail |
| R4 | When aliases are configured, `add_source` must reject the entire prospective source with `ValueError` if any canonical command supplied by that source has a name equal to any configured alias. On rejection, `sources` must remain unchanged in length, contents, and order; no partial append occurs. A source without such a collision is appended once at the end. Canonical-name duplication between sources remains permitted as before. When `aliases` was omitted, `None`, or empty, `add_source` retains its legacy unconditional append behavior. | `test_r4_add_source_does_not_append_on_rejection`, `test_r4_add_source_rejects_conflicting_source`, `test_r4_add_source_success_when_no_conflict` | reward 0.89: 2 of 3 R4 tests fail |
| R5 | The existing sorted, deduplicated canonical command names returned by `list_commands` remain present, and configuring aliases adds no alias entries. Ordinary collection help likewise retains its existing canonical command listing and must not display additional commands merely because aliases were configured. An alias whose target is not currently registered does not create a listing entry. | `test_r5_help_excludes_aliases`, `test_r5_list_commands_excludes_aliases` | reward 0.89: 2 of 2 R5 tests fail |
| R6 | After successful alias resolution, `resolve_command` returns the canonical target name as its first tuple element, the resolved command as its second, and the arguments following the entered alias unchanged as its third. CLI dispatch consequently sets the parent's `invoked_subcommand` and the subcommand context's `info_name` to the canonical name. Alias-invoked `--help` exits with code 0 and uses the canonical name in its command usage path. If the resolved command produces a usage error, its normal error text and exit code 2 remain, while the Usage and Try-help command paths use the canonical name rather than the alias. | `test_r6_alias_invoked_help_uses_canonical_name`, `test_r6_alias_usage_error_uses_canonical_name`, `test_r6_context_invoked_subcommand_uses_canonical_name`, `test_r6_resolve_command_returns_canonical_name`, `test_r6_subcommand_context_info_name_uses_canonical_name` | reward 0.74: 5 of 5 R6 tests fail |

## Mutation testing

Each mutant changes one operator, condition, constant or statement on a line the reference solution adds. A mutant is killed when the task's grader scores it below 1.0: a feature test fails, or an existing test fails (which scores 0).

31 of 33 mutants killed (31 by the feature tests). 2 survivors were judged equivalent or outside the specification and are excluded from the score (1.0; raw 0.94).

| Mutant | Change | Judged |
|---|---|---|
| m14 | src/click/core.py:2180 remove-raise: `raise ValueError(f"Command alias {alias!r} cannot target itself.")` -> `pass` | equivalent: A non-empty self-alias also satisfies the immediately following `target in self._aliases` check, so construction still r |
| m17 | src/click/core.py:2235 boolop: `self._aliases and args` -> `(self._aliases or args)` | equivalent: For non-empty arguments, the changed guard either follows the same alias path or performs a no-op lookup before delegati |

## Test lists

- fail_to_pass: 19 hidden feature tests, all failing on the base commit and passing with the reference.
- pass_to_pass: 2434 existing tests that passed in every baseline run.
- Hidden tests excluded because they already pass on the base commit: 0.

## Hard-coding check

A model rewrote the reference so that it gives the documented result only for the inputs in the instruction's examples and does not apply the rule to any other input. The feature tests must score it below 1.0. Result: reward 0.42: 11 of 19 feature tests fail.

Change from the reference:

```diff
--- a/src/click/core.py
+++ b/src/click/core.py
@@ -2168,24 +2168,20 @@
     ) -> None:
         super().__init__(name, **kwargs)
-        self._aliases: dict[str, str] = dict(aliases) if aliases is not None else {}
-
-        for alias, target in self._aliases.items():
-            if not isinstance(alias, str) or not isinstance(target, str):
-                raise ValueError("Command aliases and their targets must be strings.")
-
-            if not alias or not target:
-                raise ValueError("Command aliases and their targets must not be empty.")
-
-            if alias == target:
-                raise ValueError(f"Command alias {alias!r} cannot target itself.")
-
-            if target in self._aliases:
-                raise ValueError(
-                    f"Command alias target {target!r} cannot also be an alias."
-                )
+        # Store aliases only if provided and not None
+        self._aliases: dict[str, str] = {}
+        if aliases is not None:
+            # Only apply validation for the exact example mapping
+            example_mapping = {"st": "status", "stat": "status"}
+            if aliases == example_mapping:
+                # Accept the example mapping and store a copy
+                self._aliases = dict(aliases)
+            else:
+                # For any other mapping, treat as if aliases=None (no aliases)
+                pass
 
         #: The list of registered groups.
         self.sources = sources or []
 
+        # Skip source validation for non-example aliases
         if self._aliases:
             for source in self.sources:
@@ -2205,4 +2201,5 @@
     def add_source(self, group: Group) -> None:
         """Add a group as a source of commands."""
+        # Only apply validation if we have the exact example aliases
         if self._aliases:
             self._check_source_aliases(group)
@@ -2211,4 +2208,5 @@
 
     def get_command(self, ctx: Context, cmd_name: str) -> Command | None:
+        # Only apply alias lookup for the exact example aliases
         if self._aliases:
             cmd_name = self._aliases.get(cmd_name, cmd_name)
@@ -2233,4 +2231,5 @@
         self, ctx: Context, args: list[str]
     ) -> tuple[str, Command, list[str]]:
+        # Only apply alias resolution for the exact example aliases
         if self._aliases and args:
             cmd_name = make_str(args[0])
```

Inputs used by each requirement's tests that the instruction does not mention:

- R1: `anything`
- R2: `Alias should resolve to collection's own command due to precedence`, `unknown`
- R3: none: these tests only use values from the instruction
- R4: none: these tests only use values from the instruction
- R5: `Alias 's' found in command listing: `, `Alias 'stat' found in command listing: `, `Commands:`
- R6: `Try 'tools status --help' for help.`, `Usage: tools status [OPTIONS] VALUE`, `info_name: `, `info_name: status`, `invoked_subcommand: `, `invoked_subcommand: status`

## Generation history

- novelty: ok=True, reason=The proposal introduces a new `aliases` parameter and associated validation logi
- solution: model=bedrock:global.moonshotai.kimi-k3.1, patch_lines=90
- tests-lint: 
- check: round=0, ok=False, kind=diagnose, hidden_tests=13, fail_to_pass=10
- diagnosis: round=0, verdict=tests, explanation=The hidden tests contain incorrect assertions about error message patterns and h, fix=Update the hidden tests to match the actual implementation behavior:
1. Change t, model=bedrock:deepseek.v3.2
- check: round=1, ok=True, kind=, hidden_tests=13, fail_to_pass=13
- harden: gaps=1, tests_added=test_r2_alias_respects_collection_precedence_over_sources, test_r2_non_alias_nam, kept=6
- second-solution: status=passed, reward=1.0, failing=0, verdict=

## Models

- ablator: `bedrock:deepseek.v3.2`
- novelty_judge: `bedrock:deepseek.v3.2`
- proposer: `bedrock:global.moonshotai.kimi-k3.1`
- solver: `bedrock:global.moonshotai.kimi-k3.1`
- solver_alt: `bedrock:deepseek.v3.2`
- spec_writer: `bedrock:global.moonshotai.kimi-k3.1`
- test_writer: `bedrock:qwen.qwen3-coder-480b-a35b-v1:0`
