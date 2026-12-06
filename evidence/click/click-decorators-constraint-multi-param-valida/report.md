# Add @constraint decorator for multi-parameter validation

Task `click-decorators-constraint-multi-param-valida` for pallets/click 8.5.1 (base commit `cf19179e8e2fd54c601378cec9e0d21bb12b6fb1`). Axis: `cross-parameter-rules`. Area: `decorators.py`. Difficulty: hard (26 added lines in 3 file(s), 5 requirements, 31 feature tests; score 6.2 = added/40 + files + requirements/2 (easy < 3.5 <= medium < 5.5 <= hard)).

## Validation matrix

| Implementation | Expected reward | Reward |
|---|---|---|
| Base commit, unchanged (nop) | 0.0 | 0.0 |
| Reference solution (oracle), run 1, full suite | 1.0 | 1.0 |
| Reference solution (oracle), run 2, feature tests | 1.0 | 1.0 |
| Reference solution (oracle), run 3, feature tests | 1.0 | 1.0 |
| Second, independent solution | 1.0 | not shipped (not-generated) |
| Reference with R1 left out | < 1.0 | reward 0.90: 3 of 10 R1 tests fail |
| Reference with R2 left out | < 1.0 | reward 0.87: 4 of 5 R2 tests fail |
| Reference with R3 left out | < 1.0 | reward 0.94: 2 of 7 R3 tests fail |
| Reference with R4 left out | < 1.0 | reward 0.90: 3 of 5 R4 tests fail |
| Reference with R5 left out | < 1.0 | reward 0.68: 4 of 4 R5 tests fail; 2 R1 tests, 1 R3 test, 3 R4 tests also fail, so the requirements overlap |
| 13 mutants of the reference solution | < 1.0 | 13 killed; score 1.0 |

Instruction examples run against the reference: example. Removed because they failed: example.
- example: `E   TypeError: The @constraint decorator can only be applied to a Command or Group instance.`

## Quality gate

Passed. Acceptance requires a mutation score of at least 0.80, a failing feature test for every requirement that is left out (unless a judge found the variant equivalent), and no credible independent implementation that fails tests a judge attributed to the tests or the instruction.

## Requirements and tests

| ID | Requirement | Feature tests | Left-out check |
|---|---|---|---|
| R1 | The `@click.constraint(validator)` decorator accepts a callable with signature `validator(ctx: Context, params: dict[str, Any]) -> None` and attaches it to a `Command` or `Group` object. Applying `@constraint` to an object that is not an instance of `click.Command` (such as a plain Python function before `@click.command()` has been applied) must raise a `TypeError` at decoration time. | `test_r1_command_constructor_accepts_constraints`, `test_r1_constraints_defaults_to_empty_list`, `test_r1_decorator_attaches_to_command`, `test_r1_decorator_attaches_to_group`, `test_r1_decorator_on_group_returns_same_group_object`, `test_r1_decorator_raises_typeerror_on_non_command_object`, `test_r1_decorator_raises_typeerror_on_raw_function`, `test_r1_decorator_returns_same_command_object`, `test_r1_group_constructor_accepts_constraints`, `test_r1_typeerror_message_mentions_command` | reward 0.90: 3 of 10 R1 tests fail |
| R2 | Constraint validators are executed during command invocation after all parameter parsing, default values, and parameter callbacks have completed. The `params` dictionary passed to each validator contains the final evaluated parameters (identical to `ctx.params`), including default values and callback modifications. | `test_r2_params_contains_final_evaluated_params_with_defaults`, `test_r2_params_identical_to_ctx_params`, `test_r2_params_includes_callback_modifications`, `test_r2_validator_can_access_and_modify_params`, `test_r2_validator_receives_context` | reward 0.87: 4 of 5 R2 tests fail |
| R3 | If a constraint validator raises a `click.UsageError`, command execution halts immediately and the command callback is not invoked. When invoked via `main()`, the command exits with status code 2 and outputs the usage error message formatted with command context. | `test_r3_group_constraint_error_shows_group_usage_hint`, `test_r3_usage_error_exit_code_2`, `test_r3_usage_error_from_validator_not_caught_by_command`, `test_r3_usage_error_halts_execution`, `test_r3_usage_error_message_formatted_with_context`, `test_r3_usage_error_prints_error_message`, `test_r3_usage_error_shows_usage_hint_when_context_attached` | reward 0.94: 2 of 7 R3 tests fail |
| R4 | Multiple `@constraint` decorators can be applied to a single command and execute in top-to-bottom declaration order as written in source code. If a validator raises `click.UsageError`, execution stops and remaining constraints are not evaluated. | `test_r4_constraints_on_group_and_subcommand_both_run`, `test_r4_first_error_stops_remaining_constraints`, `test_r4_group_constraint_error_prevents_subcommand`, `test_r4_multiple_constraints_execute_in_order`, `test_r4_multiple_constraints_on_group` | reward 0.90: 3 of 5 R4 tests fail |
| R5 | Constraints can be attached to both `@click.command()` and `@click.group()` instances. When a group command is invoked, group-level constraints run before the group callback or subcommand execution. | `test_r5_group_constraint_with_chained_commands`, `test_r5_group_constraint_with_invoke_without_command`, `test_r5_group_constraints_run_before_group_callback`, `test_r5_group_constraints_run_before_subcommand` | reward 0.68: 4 of 4 R5 tests fail; 2 R1 tests, 1 R3 test, 3 R4 tests also fail, so the requirements overlap |

## Mutation testing

Each mutant changes one operator, condition, constant or statement on a line the reference solution adds. A mutant is killed when the task's grader scores it below 1.0: a feature test fails, or an existing test fails (which scores 0).

13 of 13 mutants killed (13 by the feature tests). 0 survivors were judged equivalent or outside the specification and are excluded from the score (1.0; raw 1.0).

## Test lists

- fail_to_pass: 31 hidden feature tests, all failing on the base commit and passing with the reference.
- pass_to_pass: 2434 existing tests that passed in every baseline run.
- Hidden tests excluded because they already pass on the base commit: 1.

## Hard-coding check

Inputs used by each requirement's tests that the instruction does not mention:

- R1: `not a command`
- R2: `, bar=`, `, extra=`, `--name`, `0`, `HELLO`, `added_by_validator`, `ctx_params`, `default_bar`, `default_foo`, `extra`, `foo=`, `foo=bar`
- R3: `--csv`, `--flag`, `--json`, `--xml`, `0`, `Cannot specify both --json and --csv.`, `Custom error message`, `Error: Cannot specify both --json and --csv.`, `Error: Custom error message`, `Error: Group validation failed`, `Error: Mutually exclusive options used`, `Error: Validation failed`
- R4: `--flag`, `0`, `Group constraint failed`, `Stop here`, `group_callback`, `group_validator`, `sub_callback`, `sub_validator`, `validator1`, `validator2`, `validator3`
- R5: `--group-opt`, `--sub-opt`, `0`, `cmd1`, `cmd2`, `group_callback`, `group_default`, `group_val`, `group_validator`, `sub_callback`, `sub_default`, `sub_val`

## Generation history

- novelty: ok=True, reason=The @constraint decorator and associated multi-parameter validation mechanisms d
- solution: model=gemini:gemini-3.6-flash, patch_lines=80
- check: round=0, ok=False, kind=diagnose, hidden_tests=30, fail_to_pass=6
- diagnosis: round=0, verdict=tests, explanation=In Python, decorators execute from bottom to top (closest to the function defini, fix=Update the tests to place `@click.constraint(...)` above `@click.command()` (i.e, model=gemini:gemini-3.5-flash-lite
- check: round=1, ok=False, kind=diagnose, hidden_tests=30, fail_to_pass=28
- diagnosis: round=1, verdict=tests, explanation=The test `test_r5_group_constraints_run_before_subcommand` incorrectly omits 'gr, fix=Update `test_r5_group_constraints_run_before_subcommand` in the hidden tests so , model=gemini:gemini-3.5-flash-lite
- check: round=2, ok=True, kind=, hidden_tests=30, fail_to_pass=29
- harden: gaps=3, tests_added=test_r3_usage_error_shows_usage_hint_when_context_attached, test_r3_group_constr, kept=2
- second-solution: status=not-generated, reward=None, failing=0, verdict=
- examples-removed: examples=example

## Models

- ablator: `gemini:gemini-3.5-flash-lite`
- novelty_judge: `gemini:gemini-3.5-flash-lite`
- proposer: `nvidia:nvidia/nemotron-3-ultra-550b-a55b`
- solver: `gemini:gemini-3.6-flash`
- solver_alt: `nvidia:nvidia/nemotron-3-ultra-550b-a55b`
- spec_writer: `gemini:gemini-3.6-flash`
- test_writer: `nvidia:nvidia/nemotron-3-ultra-550b-a55b`
