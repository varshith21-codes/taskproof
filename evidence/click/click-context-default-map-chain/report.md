# Add default_map_chain to Context for layered configuration precedence

Task `click-context-default-map-chain` for pallets/click 8.5.1 (base commit `cf19179e8e2fd54c601378cec9e0d21bb12b6fb1`). Axis: `configuration-precedence`. Area: `core.py:Context`. Difficulty: medium (39 added lines in 1 file(s), 4 requirements, 9 feature tests; score 4.0 = added/40 + files + requirements/2 (easy < 3.5 <= medium < 5.5 <= hard)).

## Validation matrix

| Implementation | Expected reward | Reward |
|---|---|---|
| Base commit, unchanged (nop) | 0.0 | 0.0 |
| Reference solution (oracle), run 1, full suite | 1.0 | 1.0 |
| Reference solution (oracle), run 2, feature tests | 1.0 | 1.0 |
| Reference solution (oracle), run 3, feature tests | 1.0 | 1.0 |
| Second, independent solution (`SOLUTION=2`) | 1.0 | 1.0 |
| Reference with R1 left out | < 1.0 | reward 0.78: 2 of 2 R1 tests fail |
| Reference with R2 left out | < 1.0 | reward 0.78: 1 of 2 R2 tests fail; 1 R3 test also fails, so the requirements overlap |
| Reference with R3 left out | < 1.0 | no usable variant was generated |
| Reference with R4 left out | < 1.0 | reward 0.78: 1 of 2 R4 tests fail; 1 R3 test also fails, so the requirements overlap |
| 28 mutants of the reference solution | < 1.0 | 27 killed; score 1.0 |

## Requirements and tests

| ID | Requirement | Feature tests | Left-out check |
|---|---|---|---|
| R1 | `Context.__init__` accepts an optional `default_map_chain` parameter. If `default_map_chain` is provided and is not a `collections.abc.Sequence` (e.g. an integer), or if any item within the sequence is not a `collections.abc.Mapping`, `Context.__init__` raises a `TypeError`. | `test_r1_rejects_non_mapping_items`, `test_r1_rejects_non_sequence_chain` | reward 0.78: 2 of 2 R1 tests fail |
| R2 | The `Context.default_map_chain` read-only property returns a `tuple` of mappings representing the effective precedence order. Mappings from `default_map_chain` appear first in sequence order. If `default_map` is also provided, it is appended as the final, lowest-precedence element. If `default_map_chain` is `None` or omitted, the property returns a 1-tuple containing `default_map` if `default_map` is set, or an empty tuple `()` if neither is set. | `test_r2_property_handles_none_empty_and_omitted_chains`, `test_r2_property_orders_sources_and_is_read_only` | reward 0.78: 1 of 2 R2 tests fail; 1 R3 test also fails, so the requirements overlap |
| R3 | `Context.lookup_default(name, call=True)` checks each mapping in `default_map_chain` in precedence order (from first to last element) and returns the value from the first mapping containing key `name` where the value is neither `None` nor `click.parser.UNSET`. If `call=True` and the value is a callable, `lookup_default` returns the result of calling the callable with no arguments; if `call=False`, it returns the callable object. | `test_r3_empty_chain_consults_default_map`, `test_r3_lookup_prefers_first_real_value_and_falls_back`, `test_r3_lookup_skips_unset_and_controls_callable_evaluation` | no usable variant was generated |
| R4 | If `name` is not present in any mapping in `default_map_chain`, or if all matching entries are `None` or `click.parser.UNSET`, `Context.lookup_default(name)` returns `None`. | `test_r4_all_none_or_unset_entries_return_none`, `test_r4_missing_name_returns_none` | reward 0.78: 1 of 2 R4 tests fail; 1 R3 test also fails, so the requirements overlap |

## Mutation testing

Each mutant changes one operator, condition, constant or statement on a line the reference solution adds. A mutant is killed when the task's grader scores it below 1.0: a feature test fails, or an existing test fails (which scores 0).

27 of 28 mutants killed (27 by the feature tests). 1 survivors were judged equivalent or outside the specification and are excluded from the score (1.0; raw 0.96).

| Mutant | Change | Judged |
|---|---|---|
| m1 | src/click/core.py:517 remove-raise: `raise TypeError("default_map_chain must be a sequence of mappings")` -> `pass` | equivalent: Passing a non-sequence (such as an integer) causes `enumerate()` to raise a `TypeError` anyway, satisfying the requireme |

## Test lists

- fail_to_pass: 9 hidden feature tests, all failing on the base commit and passing with the reference.
- pass_to_pass: 2434 existing tests that passed in every baseline run.
- Hidden tests excluded because they already pass on the base commit: 0.

## Hard-coding check

Inputs used by each requirement's tests that the instruction does not mention:

- R1: `17`, `invalid`, `not-a-mapping`
- R2: `east`, `empty-list`, `empty-tuple`, `legacy`, `region`, `tier`, `with-default`
- R3: `120`, `42`, `90`, `answer`, `called`, `empty-chain`, `enabled`, `fallback-token`, `from-chain`, `from-default`, `generated-token`, `lower-precedence`
- R4: `absent`, `empty-values`, `missing`, `other`

## Generation history

- novelty: ok=True, reason=The default_map_chain parameter, property, and layered lookup behavior do not ex
- solution: model=nvidia:nvidia/nemotron-3-ultra-550b-a55b, patch_lines=96
- check: round=0, ok=True, kind=, hidden_tests=9, fail_to_pass=9
- second-solution: status=passed, reward=1.0, failing=0, verdict=

## Models

- ablator: `gemini:gemini-3.5-flash-lite`
- novelty_judge: `nvidia:nvidia/nemotron-3.5-super-vl-120b-a12b`
- proposer: `nvidia:nvidia/nemotron-3-ultra-550b-a55b`
- solver: `nvidia:nvidia/nemotron-3-ultra-550b-a55b`
- solver_alt: `nvidia:nvidia/nemotron-3.5-super-vl-120b-a12b`
- spec_writer: `gemini:gemini-3.6-flash`
- test_writer: `nvidia:moonshotai/kimi-k3.1-pro`
