# Add command alias support to Group for dispatch resolution

Task `click-group-command-aliases` for pallets/click 8.5.1 (base commit `cf19179e8e2fd54c601378cec9e0d21bb12b6fb1`). Axis: `lookup-dispatch`. Area: `core.py:Group`. Difficulty: medium (35 added lines in 1 file(s), 6 requirements, 13 feature tests; score 4.9 = added/40 + files + requirements/2 (easy < 3.5 <= medium < 5.5 <= hard)).

## Validation matrix

| Implementation | Expected reward | Reward |
|---|---|---|
| Base commit, unchanged (nop) | 0.0 | 0.0 |
| Reference solution (oracle), run 1, full suite | 1.0 | 1.0 |
| Reference solution (oracle), run 2, feature tests | 1.0 | 1.0 |
| Reference solution (oracle), run 3, feature tests | 1.0 | 1.0 |
| Second, independent solution (`SOLUTION=2`) | 1.0 | 1.0 |
| Reference with R1 left out | < 1.0 | reward 0.23: 2 of 2 R1 tests fail; 2 R3 tests, 1 R4 test, 2 R5 tests, 3 R6 tests also fail, so the requirements overlap |
| Reference with R2 left out | < 1.0 | reward 0.92: 1 of 3 R2 tests fail |
| Reference with R3 left out | < 1.0 | reward 0.92: 1 of 2 R3 tests fail |
| Reference with R4 left out | < 1.0 | reward 0.92: 1 of 1 R4 tests fail |
| Reference with R5 left out | < 1.0 | reward 0.85: 2 of 2 R5 tests fail |
| Reference with R6 left out | < 1.0 | reward 0.85: 2 of 3 R6 tests fail |
| 20 mutants of the reference solution | < 1.0 | 19 killed; score 0.95 |

Instruction examples run against the reference: R1, R2, R3, R4, R5, example. Removed because they failed: R1, R2, R3, R4, R5.
- R1: `E   NameError: name 'Group' is not defined`
- R2: `E   NameError: name 'Group' is not defined`
- R3: `E   NameError: name 'Group' is not defined`
- R4: `E   NameError: name 'Group' is not defined`
- R5: `E   NameError: name 'Group' is not defined`

## Quality gate

Passed. Acceptance requires a mutation score of at least 0.80, a failing feature test for every requirement that is left out (unless a judge found the variant equivalent), and no credible independent implementation that fails tests a judge attributed to the tests or the instruction.

## Requirements and tests

| ID | Requirement | Feature tests | Left-out check |
|---|---|---|---|
| R1 | Group.__init__ accepts an optional aliases parameter (Mapping[str, str] / None = None) and stores it as a mutable dict attribute self.aliases. When aliases is None, self.aliases is an empty dict. The aliases mapping maps alias names to canonical command names. | `test_r1_init_explicit`, `test_r1_init_none` | reward 0.23: 2 of 2 R1 tests fail; 2 R3 tests, 1 R4 test, 2 R5 tests, 3 R6 tests also fail, so the requirements overlap |
| R2 | Group.add_alias(alias, command_name) registers a new alias mapping. If alias already exists in self.aliases and maps to a different command_name, raises click.UsageError with message 'Alias {alias!r} already exists for command {existing_command!r}.'. If alias maps to the same command_name, the call succeeds silently. The command_name does not need to exist in self.commands at registration time. | `test_r2_add_alias_conflict`, `test_r2_add_alias_new`, `test_r2_add_alias_same` | reward 0.92: 1 of 3 R2 tests fail |
| R3 | Group.get_command(ctx, cmd_name) returns the command for cmd_name if it is a canonical command name. If cmd_name is not a canonical command but is a key in self.aliases, returns the command for the aliased canonical name (self.commands[self.aliases[cmd_name]]). Returns None if neither a command nor an alias matches. The original self.commands dict is not modified. | `test_r3_get_command_alias`, `test_r3_get_command_missing` | reward 0.92: 1 of 2 R3 tests fail |
| R4 | Group.resolve_command(ctx, args) resolves an alias in args[0] before looking up the command. If args[0] is an alias, the returned tuple contains the canonical command name (not the alias) as the first element, the command object as the second, and args[1:] as the third. The original args list is not modified. If args[0] is not an alias or command, existing behavior applies (token normalization, NoSuchCommand error). | `test_r4_resolve_command_alias` | reward 0.92: 1 of 1 R4 tests fail |
| R5 | Group.list_commands(ctx) returns only canonical command names (keys of self.commands), sorted. Aliases are not included in the returned list. This maintains backward compatibility with help and completion. | `test_r5_list_commands_empty`, `test_r5_list_commands_sorted_canonical_only` | reward 0.85: 2 of 2 R5 tests fail |
| R6 | Group.format_commands(ctx, formatter) displays each canonical command with its help text as before. Additionally, for each alias that points to a displayed command, a row is added with the alias name and help text '{alias} (alias for {canonical})'. Aliases are listed after their canonical command. Hidden commands and their aliases are not displayed. | `test_r6_format_commands_alias_column_width`, `test_r6_format_commands_hides_hidden`, `test_r6_format_commands_shows_alias_help` | reward 0.85: 2 of 3 R6 tests fail |

## Mutation testing

Each mutant changes one operator, condition, constant or statement on a line the reference solution adds. A mutant is killed when the task's grader scores it below 1.0: a feature test fails, or an existing test fails (which scores 0).

19 of 20 mutants killed (16 by the feature tests, 3 by the existing tests). 0 survivors were judged equivalent or outside the specification and are excluded from the score (0.95; raw 0.95).

| Mutant | Change | Judged |
|---|---|---|
| m11 | src/click/core.py:2028 remove-call: `all_names.extend(aliases)` -> `pass` | gap: The list all_names is used to compute the maximum name length for column width padding in format_commands. Omitting alia |

## Test lists

- fail_to_pass: 13 hidden feature tests, all failing on the base commit and passing with the reference.
- pass_to_pass: 2434 existing tests that passed in every baseline run.
- Hidden tests excluded because they already pass on the base commit: 1.

## Hard-coding check

Inputs used by each requirement's tests that the instruction does not mention:

- R1: none: these tests only use values from the instruction
- R2: `Alias 'st' already exists for command 'status'.`, `stat`, `status`
- R3: `mc`, `mycmd`, `unknown`
- R4: `extra`, `mc`, `mycmd`
- R5: `alias_b`, `bar`, `foo`
- R6: `(alias for a)`, `80`, `Canonical help`, `Do stuff`, `do-stuff`, `ds (alias for do-stuff)`, `secret`, `very-long-alias-name`

## Generation history

- novelty: ok=True, reason=Command alias support is a new feature that is not present in click 8.5.1, requi
- solution: model=nvidia:nvidia/nemotron-3-ultra-550b-a55b, patch_lines=93
- check: round=0, ok=False, kind=diagnose, hidden_tests=13, fail_to_pass=11
- diagnosis: round=0, verdict=solution, explanation=In `src/click/core.py`, the reference implementation attempts to access `.name` , fix=In `src/click/core.py`, fix the comprehension to check against the subcommand na, model=gemini:gemini-3.5-flash-lite
- check: round=1, ok=True, kind=, hidden_tests=13, fail_to_pass=12
- harden: gaps=1, tests_added=test_r6_format_commands_alias_column_width, kept=1
- harden: gaps=1, tests_added=test_r6_format_commands_long_alias_column_alignment, test_r6_format_commands_ali, kept=0
- second-solution: status=passed, reward=1.0, failing=0, verdict=
- examples-removed: examples=R1, R2, R3, R4, R5

## Models

- ablator: `gemini:gemini-3.5-flash-lite`
- novelty_judge: `gemini:gemini-3.5-flash-lite`
- proposer: `nvidia:nvidia/nemotron-3-ultra-550b-a55b`
- solver: `nvidia:nvidia/nemotron-3-ultra-550b-a55b`
- solver_alt: `nvidia:minimaxai/minimax-m3.1-flash`
- spec_writer: `nvidia:nvidia/nemotron-3-ultra-550b-a55b`
- test_writer: `gemini:gemini-3.5-flash-lite`
