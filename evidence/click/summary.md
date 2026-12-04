# taskproof run: pallets/click 8.5.1

Generated 2026-12-04 18:43:45 from base commit `cf19179e8e2fd54c601378cec9e0d21bb12b6fb1` with the `docker` executor and model mode `auto`, in 124 min.

Baseline: 3 runs of the existing suite; outcome counts {'passed': 2434, 'xfailed': 1, 'skipped': 24}; 0 flaky and 0 pre-existing failures excluded.

## Accepted tasks (5)

| Task | Axis | Area | Reqs | F2P | nop | oracle | 2nd solution | Mutants killed | Score | Left-out reqs detected | Difficulty |
|---|---|---|---|---|---|---|---|---|---|---|---|
| `click-add-regex-param-type` | value-parsing | types.py | 4 | 26 | 0.0 | 1.0 1.0 1.0 | failed | 11/12 | 0.92 | 4/4 | medium |
| `click-add-max-retries-to-prompt` | stateful-interaction | termui.py | 6 | 13 | 0.0 | 1.0 1.0 1.0 | passed | 8/15 | 0.53 | 2/6 | medium |
| `click-group-command-aliases` | lookup-dispatch | core.py:Group | 6 | 26 | 0.0 | 1.0 1.0 1.0 | passed | 28/29 | 0.97 | 6/6 | medium |
| `click-context-default-map-chain` | configuration-precedence | core.py:Context | 4 | 9 | 0.0 | 1.0 1.0 1.0 | passed | 27/28 | 1.0 | 3/4 | medium |
| `click-parameter-validation-rules-introspection` | introspection | core.py:Parameter | 6 | 21 | 0.0 | 1.0 1.0 1.0 | failed | 18/18 | 1.0 | 5/6 | medium |

## Similarity between accepted tasks

0.5 × text cosine + 0.3 × overlap of changed functions + 0.2 × same axis. Candidates above the threshold are rejected.

| | T1 | T2 | T3 | T4 | T5 |
|---|---|---|---|---|---|
| T1 `click-add-regex-param-type` | 1.0 | 0.03 | 0.01 | 0.02 | 0.05 |
| T2 `click-add-max-retries-to-prompt` | 0.03 | 1.0 | 0.01 | 0.03 | 0.03 |
| T3 `click-group-command-aliases` | 0.01 | 0.01 | 1.0 | 0.03 | 0.02 |
| T4 `click-context-default-map-chain` | 0.02 | 0.03 | 0.03 | 1.0 | 0.02 |
| T5 `click-parameter-validation-rules-introspection` | 0.05 | 0.03 | 0.02 | 0.02 | 1.0 |

## Official Harbor checks

| Task | nop | oracle | oracle, solution 2 |
|---|---|---|---|
| `click-add-max-retries-to-prompt` | 0.0 | 1.0 | 1.0 |
| `click-add-regex-param-type` | 0.0 | 1.0 | n/a |
| `click-context-default-map-chain` | 0.0 | 1.0 | 1.0 |
| `click-group-command-aliases` | 0.0 | 1.0 | 1.0 |
| `click-parameter-validation-rules-introspection` | 0.0 | 1.0 | n/a |

## Rejected candidates (2)

- `mutually-exclusive-option` (core.py:Option, cross-parameter-rules), at stage spec: validation still failing after 3 repair rounds: the change breaks 2434 existing tests: tests/test_abort_interrupt.py::test_interrupt_while_exiting_after_success, tests/test_abort_interrupt.py::test_interrupt_while_reporting_abort[body-1], tests/test_abort_interrupt.py::test_interrupt_while_reporting
- `parser-args-file-prefix` (parser.py, input-expansion), at stage spec: validation still failing after 3 repair rounds: 4 hidden tests fail with the reference implementation

## Model usage

| Role / model | Calls | From cache | Prompt tokens | Completion tokens |
|---|---|---|---|---|
| ablator / gemini:gemini-3.1-flash-lite | 14 | 3 | 89650 | 3695 |
| ablator / gemini:gemini-3.5-flash-lite | 6 | 3 | 29580 | 1245 |
| ablator / nvidia:nvidia/nemotron-3.5-super-vl-120b-a12b | 2 | 0 | 19441 | 10901 |
| ablator / openrouter:openrouter/free | 4 | 4 | 0 | 0 |
| judge / gemini:gemini-3.1-flash-lite | 13 | 5 | 45133 | 1673 |
| judge / gemini:gemini-3.5-flash | 1 | 1 | 0 | 0 |
| judge / gemini:gemini-3.5-flash-lite | 5 | 2 | 12919 | 393 |
| judge / nvidia:nvidia/nemotron-3.5-super-vl-120b-a12b | 1 | 0 | 3633 | 534 |
| judge / openrouter:openrouter/free | 2 | 2 | 0 | 0 |
| planner / gemini:gemini-3.6-flash | 1 | 1 | 0 | 0 |
| proposer / gemini:gemini-3.6-flash | 1 | 1 | 0 | 0 |
| proposer / nvidia:nvidia/nemotron-3-ultra-550b-a55b | 3 | 0 | 6946 | 3417 |
| proposer / openrouter:nvidia/nemotron-3-ultra-550b-a55b:free | 2 | 2 | 0 | 0 |
| proposer / openrouter:openrouter/free | 1 | 1 | 0 | 0 |
| solver / gemini:gemini-3.6-flash | 10 | 6 | 39537 | 5714 |
| solver / nvidia:nvidia/nemotron-3-ultra-550b-a55b | 3 | 0 | 23896 | 15004 |
| solver / openrouter:nvidia/nemotron-3-ultra-550b-a55b:free | 1 | 1 | 0 | 0 |
| solver_alt / gemini:gemini-3.5-flash-lite | 2 | 2 | 0 | 0 |
| solver_alt / nvidia:minimaxai/minimax-m3.1-flash | 1 | 0 | 6898 | 12940 |
| solver_alt / nvidia:nvidia/nemotron-3.5-super-vl-120b-a12b | 2 | 0 | 16426 | 22391 |
| spec_writer / gemini:gemini-3.6-flash | 4 | 2 | 10041 | 2382 |
| spec_writer / nvidia:nvidia/nemotron-3-ultra-550b-a55b | 1 | 0 | 4797 | 1923 |
| spec_writer / openrouter:nvidia/nemotron-3-ultra-550b-a55b:free | 2 | 2 | 0 | 0 |
| test_writer / gemini:gemini-3.5-flash-lite | 6 | 5 | 6285 | 213 |
| test_writer / nvidia:minimaxai/minimax-m3.1-flash | 1 | 0 | 3323 | 14321 |
| test_writer / nvidia:moonshotai/kimi-k3.1-pro | 1 | 0 | 2965 | 10623 |
| test_writer / nvidia:nvidia/nemotron-3-ultra-550b-a55b | 10 | 3 | 30487 | 35458 |
| test_writer / openrouter:nvidia/nemotron-3-ultra-550b-a55b:free | 3 | 3 | 0 | 0 |
