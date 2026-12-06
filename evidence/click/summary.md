# taskproof run: pallets/click 8.5.1

Generated 2026-12-06 16:59:01 from base commit `cf19179e8e2fd54c601378cec9e0d21bb12b6fb1` with the `docker` executor and model mode `auto`, in 30 min.

Baseline: 3 runs of the existing suite; outcome counts {'passed': 2434, 'xfailed': 1, 'skipped': 24}; 0 flaky and 0 pre-existing failures excluded.

## Accepted tasks (5)

Every accepted task passed nop 0.0 and oracle 1.0 three times from its packaged files, a mutation score of at least 0.80, a failing feature test for each left-out requirement, a failing feature test for an implementation that handles only the instruction's examples, and a similarity of at most 0.50 to the other tasks.

| Task | Axis | Area | Reqs | F2P | nop | oracle | 2nd solution | Mutants killed | Score | Left-out reqs detected | Examples-only impl. | Difficulty |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| `click-add-json-parameter-type` | value-parsing | types.py | 6 | 15 | 0.0 | 1.0 1.0 1.0 | failed | 3/4 | 1.0 | 4/6 | 0.60 | medium |
| `click-powershell-completion-result-backend` | output-formatting | shell_completion.py | 6 | 15 | 0.0 | 1.0 1.0 1.0 | passed | 19/19 | 1.0 | 5/6 | 0.40 | hard |
| `click-command-get-parameter-lookup` | introspection | core.py:Command | 6 | 14 | 0.0 | 1.0 1.0 1.0 | passed | 12/12 | 1.0 | 6/6 | 1.0 | medium |
| `click-command-collection-aliases` | lookup-dispatch | core.py:CommandCollection | 6 | 19 | 0.0 | 1.0 1.0 1.0 | passed | 31/33 | 1.0 | 5/6 | 0.42 | medium |
| `click-source-aware-mutually-exclusive` | cross-parameter-rules | decorators.py | 6 | 16 | 0.0 | 1.0 1.0 1.0 | failed | 35/40 | 0.97 | 4/6 | 0.81 | hard |

## Similarity between accepted tasks

0.5 × text cosine + 0.3 × overlap of changed functions + 0.2 × same axis. Candidates above the threshold are rejected.

| | T1 | T2 | T3 | T4 | T5 |
|---|---|---|---|---|---|
| T1 `click-add-json-parameter-type` | 1.0 | 0.09 | 0.10 | 0.03 | 0.12 |
| T2 `click-powershell-completion-result-backend` | 0.09 | 1.0 | 0.04 | 0.03 | 0.03 |
| T3 `click-command-get-parameter-lookup` | 0.10 | 0.04 | 1.0 | 0.09 | 0.12 |
| T4 `click-command-collection-aliases` | 0.03 | 0.03 | 0.09 | 1.0 | 0.09 |
| T5 `click-source-aware-mutually-exclusive` | 0.12 | 0.03 | 0.12 | 0.09 | 1.0 |

## Official Harbor checks

| Task | nop | oracle | oracle, solution 2 |
|---|---|---|---|
| `click-add-json-parameter-type` | 0.0 | 1.0 | n/a |
| `click-command-collection-aliases` | 0.0 | 1.0 | 1.0 |
| `click-command-get-parameter-lookup` | 0.0 | 1.0 | 1.0 |
| `click-powershell-completion-result-backend` | 0.0 | 1.0 | 1.0 |
| `click-source-aware-mutually-exclusive` | 0.0 | 1.0 | n/a |

## Rejected candidates (8)

- `option-conflicts-with` (core.py:Option, cross-parameter-rules), at stage spec: GenerationError: solver: no applicable patch after repairs: block 1 (src/click/core.py): SEARCH text was not found exactly. Closest line in the file: 'for param in iter_params_for_processing(param_order, self.get_params(ctx)):'.
- `prompt-confirm-max-attempts` (termui.py, stateful-interaction), at stage spec: validation still failing after 4 repair rounds: 3 hidden tests fail with the reference implementation
- `group-subcommand-aliases` (core.py:Group, lookup-dispatch), at stage spec: validation still failing after 4 repair rounds: 1 hidden tests fail with the reference implementation
- `command-argument-file-expansion` (parser.py, input-expansion), at stage spec: validation still failing after 4 repair rounds: 2 hidden tests fail with the reference implementation
- `context-default-map-factories` (core.py:Context, configuration-precedence), at stage validated: tests are too weak: no feature test fails when these requirements are left out: R3, R4
- `option-help-sections` (formatting.py, output-formatting), at stage spec: validation still failing after 4 repair rounds: 2 hidden tests fail with the reference implementation
- `bad-parameter-conversion-details` (exceptions.py, error-reporting), at stage spec: GenerationError: solution repair failed: block 1 (src/click/core.py): SEARCH text was not found exactly. Closest line in the file: 'except BadParameter as e:'.
- `argument-envvar-fallbacks` (core.py:Argument, configuration-precedence), at stage spec: the reference change adds only 9 lines of code (at least 12 are required), too small for a feature-development task

## Model usage

| Role / model | Calls | From cache | Prompt tokens | Completion tokens |
|---|---|---|---|---|
| ablator / bedrock:deepseek.v3.2 | 42 | 6 | 355671 | 51648 |
| judge / bedrock:deepseek.v3.2 | 47 | 45 | 13723 | 443 |
| planner / bedrock:global.moonshotai.kimi-k3.1 | 2 | 2 | 0 | 0 |
| proposer / bedrock:global.moonshotai.kimi-k3.1 | 13 | 13 | 0 | 0 |
| solver / bedrock:global.moonshotai.kimi-k3.1 | 39 | 39 | 0 | 0 |
| solver_alt / bedrock:deepseek.v3.2 | 7 | 6 | 8587 | 2879 |
| spec_writer / bedrock:global.moonshotai.kimi-k3.1 | 13 | 13 | 0 | 0 |
| strength_judge / bedrock:global.moonshotai.kimi-k3.1 | 6 | 0 | 42 | 55028 |
| test_writer / bedrock:qwen.qwen3-coder-480b-a35b-v1:0 | 32 | 26 | 22715 | 2893 |
