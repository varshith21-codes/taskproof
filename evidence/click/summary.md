# taskproof run: pallets/click 8.5.1

Generated 2026-12-06 10:50:53 from base commit `cf19179e8e2fd54c601378cec9e0d21bb12b6fb1` with the `docker` executor and model mode `auto`, in 157 min.

Baseline: 3 runs of the existing suite; outcome counts {'passed': 2434, 'xfailed': 1, 'skipped': 24}; 0 flaky and 0 pre-existing failures excluded.

## Accepted tasks (5)

Every accepted task passed nop 0.0 and oracle 1.0 three times from its packaged files, a mutation score of at least 0.80, a failing feature test for each left-out requirement, and a similarity of at most 0.50 to the other tasks.

| Task | Axis | Area | Reqs | F2P | nop | oracle | 2nd solution | Mutants killed | Score | Left-out reqs detected | Difficulty |
|---|---|---|---|---|---|---|---|---|---|---|---|
| `click-add-regex-param-type` | value-parsing | types.py | 4 | 25 | 0.0 | 1.0 1.0 1.0 | passed | 10/12 | 0.83 | 4/4 | medium |
| `click-group-command-aliases` | lookup-dispatch | core.py:Group | 6 | 13 | 0.0 | 1.0 1.0 1.0 | passed | 19/20 | 0.95 | 6/6 | medium |
| `click-decorators-constraint-multi-param-valida` | cross-parameter-rules | decorators.py | 5 | 31 | 0.0 | 1.0 1.0 1.0 | not-generated | 13/13 | 1.0 | 5/5 | hard |
| `click-expand-args-from-file-utility` | input-expansion | utils.py | 5 | 47 | 0.0 | 1.0 1.0 1.0 | failed | 11/11 | 1.0 | 5/5 | medium |
| `click-argument-separator-parsing` | value-parsing | core.py:Argument | 6 | 11 | 0.0 | 1.0 1.0 1.0 | passed | 14/14 | 1.0 | 6/6 | medium |

## Similarity between accepted tasks

0.5 × text cosine + 0.3 × overlap of changed functions + 0.2 × same axis. Candidates above the threshold are rejected.

| | T1 | T2 | T3 | T4 | T5 |
|---|---|---|---|---|---|
| T1 `click-add-regex-param-type` | 1.0 | 0.01 | 0.06 | 0.05 | 0.27 |
| T2 `click-group-command-aliases` | 0.01 | 1.0 | 0.13 | 0.03 | 0.02 |
| T3 `click-decorators-constraint-multi-param-valida` | 0.06 | 0.13 | 1.0 | 0.07 | 0.03 |
| T4 `click-expand-args-from-file-utility` | 0.05 | 0.03 | 0.07 | 1.0 | 0.11 |
| T5 `click-argument-separator-parsing` | 0.27 | 0.02 | 0.03 | 0.11 | 1.0 |

## Official Harbor checks

| Task | nop | oracle | oracle, solution 2 |
|---|---|---|---|
| `click-add-regex-param-type` | 0.0 | 1.0 | 1.0 |
| `click-argument-separator-parsing` | 0.0 | 1.0 | 1.0 |
| `click-decorators-constraint-multi-param-valida` | 0.0 | 1.0 | n/a |
| `click-expand-args-from-file-utility` | 0.0 | 1.0 | n/a |
| `click-group-command-aliases` | 0.0 | 1.0 | 1.0 |

## Rejected candidates (10)

- `mutually-exclusive-option` (core.py:Option, cross-parameter-rules), at stage spec: validation still failing after 3 repair rounds: the change breaks 72 existing tests: tests/test_basic.py::test_evaluation_order, tests/test_basic.py::test_flag_value_dual_options[ \u1555( \u141b )\u1557 -args14- \u1555( \u141b )\u1557 ], tests/test_basic.py::test_flag_value_dual_options[12.3-args20-
- `add-max-retries-to-prompt` (termui.py, stateful-interaction), at stage validated: tests are too weak: mutation score 0.53 is below 0.80; test gaps remain for m1, m6, m7, m8, m12, m14, m15; no feature test fails when these requirements are left out: R3, R4, R5, R6
- `add-args-file-prefix-optionparser` (parser.py, input-expansion), at stage spec: validation still failing after 3 repair rounds: 7 hidden tests fail with the reference implementation
- `add-default-map-chain-to-context` (core.py:Context, configuration-precedence), at stage validated: tests are too weak: no feature test fails when these requirements are left out: R3
- `parameter-to-info-dict-introspection` (core.py:Parameter, introspection), at stage proposed: already exists: The Parameter.to_info_dict() method and its subclass overrides (such as Option.to_info_dict()) already exist in click to provide structured metadata introspection.
- `add-suggestions-attribute-to-exceptions` (exceptions.py, error-reporting), at stage spec: the reference change adds only 4 lines of code (at least 12 are required), too small for a feature-development task
- `helpformatter-write-grid` (formatting.py, output-formatting), at stage validated: tests are too weak: mutation score 0.74 is below 0.80; test gaps remain for m2, m4, m7, m8, m9, m11, m12, m15
- `cli-runner-get-commands-introspection` (testing.py, introspection), at stage spec: validation still failing after 3 repair rounds: 3 hidden tests fail with the reference implementation
- `command-config-sources` (core.py:Command, configuration-precedence), at stage proposed: GenerationError: the specification is not a JSON object
- `commandcollection-prefix-disambiguation` (core.py:CommandCollection, lookup-dispatch), at stage spec: LLMError: no model answered for role 'solver': gemini:gemini-3.8-flash: network error: The read operation timed out | openrouter:nvidia/nemotron-3-ultra-550b-a55b:free: output limit reached after 414 visible tokens | gemini:gemini-3.5-flash: HTTP 503: [{
  "error": {
    "code": 503,
    "message": 

## Model usage

| Role / model | Calls | From cache | Prompt tokens | Completion tokens |
|---|---|---|---|---|
| ablator / gemini:gemini-3.1-flash-lite | 3 | 3 | 0 | 0 |
| ablator / gemini:gemini-3.5-flash-lite | 37 | 15 | 185042 | 5711 |
| ablator / openrouter:openrouter/free | 4 | 4 | 0 | 0 |
| judge / gemini:gemini-3.1-flash-lite | 5 | 5 | 0 | 0 |
| judge / gemini:gemini-3.5-flash | 1 | 1 | 0 | 0 |
| judge / gemini:gemini-3.5-flash-lite | 36 | 17 | 86292 | 3222 |
| judge / openrouter:openrouter/free | 1 | 1 | 0 | 0 |
| planner / gemini:gemini-3.6-flash | 1 | 1 | 0 | 0 |
| planner / nvidia:nvidia/nemotron-3-ultra-550b-a55b | 2 | 0 | 4461 | 8543 |
| proposer / gemini:gemini-3.5-flash-lite | 1 | 0 | 2003 | 328 |
| proposer / gemini:gemini-3.6-flash | 1 | 1 | 0 | 0 |
| proposer / nvidia:nvidia/nemotron-3-ultra-550b-a55b | 11 | 6 | 11648 | 4877 |
| proposer / openrouter:nvidia/nemotron-3-ultra-550b-a55b:free | 1 | 1 | 0 | 0 |
| proposer / openrouter:openrouter/free | 1 | 1 | 0 | 0 |
| solver / gemini:gemini-3.5-flash | 4 | 0 | 39474 | 3427 |
| solver / gemini:gemini-3.6-flash | 10 | 6 | 47501 | 4291 |
| solver / nvidia:nvidia/nemotron-3-ultra-550b-a55b | 8 | 7 | 8497 | 13289 |
| solver / openrouter:nvidia/nemotron-3-ultra-550b-a55b:free | 2 | 1 | 3701 | 9203 |
| solver_alt / gemini:gemini-3.5-flash-lite | 6 | 2 | 35850 | 4583 |
| solver_alt / nvidia:minimaxai/minimax-m3.1-flash | 1 | 1 | 0 | 0 |
| solver_alt / nvidia:nvidia/nemotron-3-ultra-550b-a55b | 4 | 1 | 27130 | 5119 |
| solver_alt / nvidia:nvidia/nemotron-3.5-super-vl-120b-a12b | 1 | 0 | 7592 | 2289 |
| spec_writer / gemini:gemini-3.5-flash | 1 | 0 | 6788 | 992 |
| spec_writer / gemini:gemini-3.6-flash | 5 | 2 | 14963 | 3002 |
| spec_writer / nvidia:nvidia/nemotron-3-ultra-550b-a55b | 7 | 6 | 1755 | 2638 |
| spec_writer / openrouter:nvidia/nemotron-3-ultra-550b-a55b:free | 2 | 1 | 2170 | 1311 |
| test_writer / gemini:gemini-3.5-flash-lite | 27 | 18 | 39815 | 4628 |
| test_writer / nvidia:minimaxai/minimax-m3.1-flash | 2 | 2 | 0 | 0 |
| test_writer / nvidia:nvidia/nemotron-3-ultra-550b-a55b | 16 | 5 | 47674 | 53699 |
| test_writer / openrouter:nvidia/nemotron-3-ultra-550b-a55b:free | 3 | 3 | 0 | 0 |
