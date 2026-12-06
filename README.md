# taskproof

taskproof is a task factory for the Innodata AI Hackathon, Track 1 (Coding Task Factory). It reads a repository pinned at a commit, invents realistic feature requests for it, and turns each one into a [Harbor](https://www.harborframework.com/) 0.25 task: an instruction for the coding agent, a reference patch, hidden tests and a Docker environment. A task is kept only after its own grader has been run against the unchanged code, the reference solution, a second independent solution, deliberately broken solutions and solutions that each leave out one requirement.

Target repository: [pallets/click](https://github.com/pallets/click) release 8.5.1, commit `cf19179e8e2fd54c601378cec9e0d21bb12b6fb1`. Every task starts from that commit, where all 2,434 existing tests that run on Linux pass (24 more are skipped on this platform).

## Results

<!-- results:start -->

Latest published run: 2026-12-06 10:50:53 UTC, 5 accepted and 10 rejected candidates, model mode `auto`, `docker` executor, 157 minutes. Full details: [evidence/click/summary.md](evidence/click/summary.md).

| Task | Behaviour axis | Requirements | Feature tests | Mutants killed (score) | Left-out requirements detected | Second solution | Harbor nop | Harbor oracle |
|---|---|---|---|---|---|---|---|---|
| `click-add-regex-param-type` | value-parsing | 4 | 25 | 10/12 (0.83) | 4/4 | passed | 0.0 | 1.0 |
| `click-group-command-aliases` | lookup-dispatch | 6 | 13 | 19/20 (0.95) | 6/6 | passed | 0.0 | 1.0 |
| `click-decorators-constraint-multi-param-valida` | cross-parameter-rules | 5 | 31 | 13/13 (1.0) | 5/5 | not-generated | 0.0 | 1.0 |
| `click-expand-args-from-file-utility` | input-expansion | 5 | 47 | 11/11 (1.0) | 5/5 | failed | 0.0 | 1.0 |
| `click-argument-separator-parsing` | value-parsing | 6 | 11 | 14/14 (1.0) | 6/6 | passed | 0.0 | 1.0 |

Rejected candidates:

- `mutually-exclusive-option`: validation still failing after 3 repair rounds: the change breaks 72 existing tests: tests/test_basic.py::test_evaluation_order, tests/test_basic.py::test_flag_value_dual_options[ \u1555( \u141b )\u1557 -args14- \u1555( ...
- `add-max-retries-to-prompt`: tests are too weak: mutation score 0.53 is below 0.80; test gaps remain for m1, m6, m7, m8, m12, m14, m15; no feature test fails when these requirements are left out: R3, R4, R5, R6
- `add-args-file-prefix-optionparser`: validation still failing after 3 repair rounds: 7 hidden tests fail with the reference implementation
- `add-default-map-chain-to-context`: tests are too weak: no feature test fails when these requirements are left out: R3
- `parameter-to-info-dict-introspection`: already exists: The Parameter.to_info_dict() method and its subclass overrides (such as Option.to_info_dict()) already exist in click to provide structured metadata introspection.
- `add-suggestions-attribute-to-exceptions`: the reference change adds only 4 lines of code (at least 12 are required), too small for a feature-development task
- `helpformatter-write-grid`: tests are too weak: mutation score 0.74 is below 0.80; test gaps remain for m2, m4, m7, m8, m9, m11, m12, m15
- `cli-runner-get-commands-introspection`: validation still failing after 3 repair rounds: 3 hidden tests fail with the reference implementation
- `command-config-sources`: GenerationError: the specification is not a JSON object
- `commandcollection-prefix-disambiguation`: LLMError: no model answered for role 'solver': gemini:gemini-3.8-flash: network error: The read operation timed out | openrouter:nvidia/nemotron-3-ultra-550b-a55b:free: output limit reached after 414 visible tokens | gem...

<!-- results:end -->

## What a task looks like

```
tasks/click/click-<feature>/
├── instruction.md            the only file the evaluated agent sees
├── task.toml                 metadata; [metadata] base_commit is the full 40-character hash
├── environment/Dockerfile    Click checked out at base_commit, upstream history removed
├── solution/
│   ├── solve.sh              applies solution.patch (SOLUTION=2 applies solution_2.patch)
│   ├── solution.patch        reference implementation
│   └── solution_2.patch      second implementation from a different model, when one passed
└── tests/
    ├── test.sh               Harbor's verifier entry point
    ├── test_tp_<feature>.py  hidden feature tests, one requirement per test
    ├── fail_to_pass.json     feature tests: fail on base_commit, pass with the feature
    ├── pass_to_pass.json     existing tests that must keep passing
    ├── config.json           grader settings
    └── grader/               scoring code (standard library only)
```

The grader first resets Click's own tests and pytest configuration to the base commit, so an agent cannot weaken them. It then adds the hidden tests, runs pytest and applies the participant guide's rule: the reward is 0.0 if any pass-to-pass test fails, otherwise the share of fail-to-pass tests that pass.

## How a task is checked

| Check | Requirement for acceptance |
|---|---|
| Baseline | The existing suite runs 3 times on the base commit. Tests that change outcome are marked flaky and left out. |
| Novelty | The proposal's probe strings are searched with `git grep` in the base commit and in upstream `main`, then a judge model reads the related source. Features that exist, even under another name, and bug fixes are rejected. |
| Size | The reference change adds at least 12 lines of code, not counting blank lines and comments, so a task is more than a new name for existing behaviour. |
| Test rules | Static checks on the hidden tests: every test names the requirement it checks, new names are imported inside the tests, only the public API is used, no sleeping, network or randomness. |
| Fail on base | Every fail-to-pass test fails on the unchanged commit. |
| Pass with the reference | Every hidden test passes with the reference patch and no existing test breaks. |
| Requirement coverage | Each requirement keeps at least one fail-to-pass test. |
| Left-out requirement | For each requirement, a model writes a version of the reference that leaves out only that requirement. Every such version must score below 1.0 through a failing test of that requirement, unless a judge finds it equivalent to the reference. |
| Examples-only implementation | A model rewrites the reference so that it gives the documented result only for the inputs in the instruction's examples and does not apply the rule to any other input. It must score below 1.0, so an agent cannot pass by hard-coding the examples. |
| Mutation testing | Mutants of the lines the reference adds (flipped comparisons, removed raises, changed constants and more) run against the grader. At least 80% of them must score below 1.0, not counting mutants a judge finds equivalent or outside the instruction. Survivors that are test gaps get new tests, for 2 rounds and up to 2 more while the task would still fail the quality gate, and the task is measured again. |
| Second solution | A model from a different family implements the task from the instruction alone. When it breaks no existing test but fails feature tests, a judge decides whether it or the tests are wrong. Tests the judge blames are rewritten; if a credible implementation (reward 0.75 or more) still fails them, they are removed and the task is checked and measured again. A second solution that scores 1.0 ships as `solution_2.patch`. |
| Quality gate | The four checks above are acceptance requirements, not just measurements: a task with weaker tests is rejected, and the reason is kept with the rejected candidates. |
| Variety | Similarity to already accepted tasks stays at or below 0.5 (0.5 × text cosine + 0.3 × overlap of changed functions + 0.2 × same behaviour axis). |
| Leak check | The instruction must not contain lines of the solution or names of its private helpers. |
| Example check | The instruction's code examples are run against the reference implementation. An example that fails is removed, so the agent is never shown code that contradicts the graded behaviour. |
| Package replay | Using only the packaged files: unchanged code scores 0.0, the oracle scores 1.0 three times, and solution 2 scores 1.0. |
| Harbor | `harbor run -a nop` gives 0.0 and `harbor run -a oracle` gives 1.0, the participant guide's commands. |

Failures go to a repair loop with at most 3 rounds. A judge decides whether the solution, the tests or the specification is wrong, and that artifact is regenerated with the evidence. If a minority of hidden tests still fail after the last round and the judge blames the tests, they are removed and every check runs again. Candidates that still fail are rejected and kept in `evidence/click/rejected/`.

## Quick start

Requirements: Python 3.11 or newer and Git. Docker is optional. Harbor is needed only for the official checks.

```bash
git clone <this repository> && cd taskproof
pip install -e .
python -m unittest discover -s tests        # unit tests, no Docker or keys
```

### Dry run, no keys and no Docker

```bash
taskproof run --fixture fixtures/click-dry-run --tasks 1 --executor local
```

This runs every stage on Click with scripted model replies (`fixtures/click-dry-run/`). The replies are deliberately imperfect, so the repair paths run: two mutants survive the first tests, the judge marks them as test gaps, and hardening adds the missing test. Results land in `runs/click-<timestamp>/`. Dry runs are never published to `tasks/`. It takes about 5 minutes on a laptop.

### Generate the tasks on GitHub Actions (recommended)

Actions provides Docker and Harbor, so nothing has to be installed locally.

1. Push this repository to GitHub.
2. Add the model key as a repository secret (**Settings → Secrets and variables → Actions**). The configured models are on Amazon Bedrock: add a Bedrock API key as `AWS_BEARER_TOKEN_BEDROCK` and the region as the repository variable `AWS_REGION` (this project uses `ap-south-1`). `NVIDIA_API_KEY` (build.nvidia.com, free) adds the last-resort fallbacks. The free providers used during development (`GEMINI_API_KEY`, `OPENROUTER_API_KEY`, `GROQ_API_KEY`) still work when their models are added to the role lists in `taskproof.toml`.
3. Optional: run **Actions → models → Run workflow** to see which models the keys reach.
4. Run **Actions → factory → Run workflow**. It generates the tasks, validates them in Docker, runs the official Harbor checks and commits `tasks/`, `evidence/` and `cache/` back to the branch.

The `ci` workflow runs the unit tests, the dry run in Docker and the Harbor checks on the dry-run task for every push.

### Generate locally

```bash
export AWS_BEARER_TOKEN_BEDROCK=... AWS_REGION=ap-south-1   # optional: NVIDIA_API_KEY for the fallbacks
taskproof models                     # which models these keys can use
taskproof run --tasks 5              # Docker executor when Docker is available
taskproof run --tasks 5 --executor local   # git worktree and a virtualenv, no Docker
```

The local executor grades in a git worktree with a virtualenv. It does not isolate generated code; it only removes variables that look like secrets from the environment. Use Docker for untrusted runs. On a machine with OneDrive or a similar sync tool, set `TASKPROOF_WORK_DIR` to a folder outside it.

### Official Harbor checks

```bash
pip install "harbor==0.25.*"         # needs Docker running
taskproof harbor tasks/click --evidence evidence/click/harbor.json
# the same commands by hand:
harbor run -p tasks/click/<task> -a nop    -k 1 -o jobs/nop    --no-delete -y
harbor run -p tasks/click/<task> -a oracle -k 1 -o jobs/oracle --no-delete -y
```

### Replay a recorded run

Every model reply is stored in `cache/click/`, keyed by a hash of the role and the prompt. A request that failed on every model is recorded as a failure, so a replay fails at the same request and takes the same path as the recorded run.

```bash
taskproof run --models replay --executor docker --run-name replay --no-publish
python scripts/compare_tasks.py runs/click-replay/tasks tasks/click
```

The first command repeats the recorded run without API keys; every check runs again. It stops where the recording ends (the next plan or proposal was never requested), and it exits with an error if it reaches any other request the recording does not contain. The second command checks that the replayed task packages match the published ones file for file. On GitHub, **Actions → replay → Run workflow** runs both with no keys set.

With `--models auto` (the default) a run reuses every recorded reply and calls a model only for new prompts or for requests that failed before, so a run that stopped (quota, time limit, network) continues where it left off. Replays are exact when they use the same executor kind as the recording; the factory workflow records with Docker.

To check packaged tasks again without Harbor: `taskproof validate tasks/click`.

## Commands

| Command | What it does |
|---|---|
| `taskproof run` | Generate, validate and package tasks. `--tasks N`, `--models auto\|replay\|live`, `--executor auto\|docker\|local`, `--fixture DIR`, `--no-publish`, `--max-minutes M` (start no new candidate after M minutes). |
| `taskproof baseline` | Clone the target and run its suite on the base commit. |
| `taskproof validate PATH...` | Replay the nop and oracle checks from packaged files. |
| `taskproof harbor PATH...` | Run `harbor lint` and the official nop and oracle checks, and merge the results into the evidence. |
| `taskproof models` | Show which API keys are set and which model each role will use. |

## Configuration

- `taskproof.toml`: run limits, model chains per role, free-tier request limits and the behaviour axes.
- `targets/click.toml` and `targets/click.Dockerfile`: everything specific to Click (commit, image, pytest version, paths, guidance for the models). Another Python repository needs only a new pair of files.

## Outputs

- `tasks/click/`: the accepted task packages.
- `evidence/click/summary.md`: validation matrix for every task, similarity matrix, Harbor results, rejected candidates and model usage. `summary.json` holds the same data.
- `evidence/click/<task>/report.md` and `validation.json`: requirement-to-test table, left-out-requirement results, every mutant and how it was judged, the generation history and logs of the package checks.
- `evidence/click/harbor/`: Harbor lint output and verifier logs.
- `cache/click/`: recorded model replies for replay.

## Models

Each role (planner, proposer, spec writer, solver, test writer, second solver, judge, strength judge, ablator) has an ordered list of models in `taskproof.toml`. GitHub Models is not an option: GitHub retired it on 30 July 2026.

The configuration uses only models from Chinese developers, on Amazon Bedrock in `ap-south-1` (the project's AWS account has no access to Claude or other US models): Kimi K3.1 (Moonshot AI) for planning, specifications, the reference solution and judging what the tests miss; Qwen3 Coder 480B for the hidden tests; DeepSeek V3.2 for the second solution, the variants and the judges; GLM-5, GLM-4.7 Flash, Qwen3 235B, MiniMax M2.5 and Kimi K2.5 as fallbacks on Bedrock. Kimi K3.1 Pro and MiniMax M3.1 Flash on NVIDIA's free endpoint come last, for the case that Bedrock fails. Bedrock is called through the Converse API with the Bedrock API key in `AWS_BEARER_TOKEN_BEDROCK`; the region comes from `AWS_REGION`. Run `taskproof models --provider bedrock` with the key set to see which model IDs it can use.

The free providers used during development (Gemini, NVIDIA's Nemotron, OpenRouter, Groq) are still supported through their OpenAI-compatible endpoints with streamed replies; add their models to the role lists to use them. Their recorded replies from the first four runs are kept in `cache/archive/` and are not read. Models without a key are skipped, a model that is out of quota is dropped for the rest of the run, and prompts shrink their source context to fit small input limits. The test writer and the second solver prefer models from another developer than the solver. The models that produced each task are recorded in its `task.toml` and evidence.

## Submission contents

| Deliverable (participant guide) | Where |
|---|---|
| Runnable source code with setup and execution instructions | `src/taskproof/`, this README, `.github/workflows/` |
| Sample outputs: task packages tied to the starting commit | `tasks/click/` (each `task.toml` records `base_commit`) |
| Validation evidence: logs, metrics, failure cases, manual fixes | `evidence/click/summary.md`, `evidence/click/<task>/`, `evidence/click/harbor/`, `evidence/click/rejected/`; no manual fixes were made |
| Mutation testing | `evidence/click/<task>/report.md`, section "Mutation testing" |
| Repeatability | **Actions → replay**: the recorded run repeated with no API keys, compared file for file with `tasks/click/` (`scripts/compare_tasks.py`) |
| Optional: evaluating a coding agent | **Actions → blind-solve** and `evidence/click/blind-solve/`: `mini-swe-agent` with a Bedrock model attempts every task through Harbor |
| Technical explanation | [docs/technical-explanation.md](docs/technical-explanation.md) |
| Walkthrough demo | outline in [docs/demo-script.md](docs/demo-script.md) |
| Declared models and tools | `taskproof.toml`, each task's `task.toml` (`[metadata] models`), technical explanation section 7 |

## Documentation

- [docs/technical-explanation.md](docs/technical-explanation.md): design decisions, assumptions, reused components, model choices and the variation strategy.
- [docs/demo-script.md](docs/demo-script.md): outline for the walkthrough video.

## Licence

MIT. Generated tasks contain patches to Click, which is BSD-3-Clause.
