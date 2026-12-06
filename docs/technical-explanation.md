# taskproof: technical explanation

This document covers the design decisions, assumptions, reused components, model choices and the task variation strategy, as the participant guide asks.

## 1. Goal

The pipeline produces feature-development tasks for evaluating AI coding agents, in Harbor 0.25 format, from one repository pinned at one commit. A generated task is only useful if its grade can be trusted, so most of the code checks tasks rather than writes them. Models write the proposals, specifications, solutions and tests. Whether a task is accepted is decided by running its own grader, never by a model saying the task is correct.

## 2. Pipeline

```
setup      clone at the base commit, pin upstream main, ast code map, 3 baseline runs
plan       choose (work area, behaviour axis) pairs
propose    one concrete feature per pair, with probe strings and touched symbols
novelty    git grep in the base commit and upstream main, then a judge reads the source
spec       numbered requirements, exact interface and messages -> instruction.md
solve      SEARCH/REPLACE edits on the base source -> solution.patch
tests      hidden tests from the instruction and the public API only, then static rules
check      hidden tests on base and with the patch; full suite with the patch
repair     judge picks solution, tests or spec; that artifact is regenerated (3 rounds)
ablate     per requirement, a variant that leaves that requirement out
loophole   a variant that handles only the instruction's examples (hard-coded results)
mutate     AST mutants of added lines; survivors judged; gaps become new tests
second     an independent solution from another model must score 1.0
accept     variety and leak checks, package, replay nop/oracle from the package files
report     per-task evidence and a run summary; complete runs are published
harbor     official nop/oracle checks with Harbor (CI)
```

`src/taskproof/pipeline.py` holds the loop, `generate.py` the model stages, `validate.py` the execution checks, and `grader/grade.py` the scoring code that ships inside every task.

## 3. Design decisions

**One grader for every check.** The pipeline validates a candidate with the same `tests/grader/grade.py` that Harbor later runs inside the task container. Each check (base commit, reference, mutants, left-out variants, second solution) calls that grader with a different patch applied. A difference between "validated by the pipeline" and "graded by Harbor" can then only come from the environment, and the `ci` workflow runs both.

**Scoring follows the participant guide exactly.** The reward is 0.0 if any pass-to-pass test fails; otherwise it is the share of fail-to-pass tests that pass. A pass-to-pass test that is skipped (Click skips some tests by platform) does not count as a failure; one that fails, errors or does not run does. The grader always writes `reward.txt`, so a crash gives 0.0 with the reason in `grading.json` rather than a null reward.

**Tamper resistance in a shared verifier.** Harbor 0.25 can grade in a separate container, but that container does not receive the agent's working tree, so a repository-modifying task would score 0.0 even for the oracle. taskproof uses shared verification, as Harbor's own feature-task example (`examples/tasks/deepswe_tomlkit-toml-table-converters`) does, and declares it in `[metadata.harbor.lint] ignore = ["shared-verifier"]`. To limit tampering, the grader restores `tests/`, `pyproject.toml` and every tracked `conftest.py` to the base commit, deletes untracked `conftest.py`, `pytest.ini`, `tox.ini`, `setup.cfg` and `sitecustomize.py` files, passes the pytest configuration explicitly, disables plugin autoloading and clears `PYTEST_ADDOPTS`. Any listed test that does not run counts as failed. The environment fetches only the base commit and removes the git remote, so the agent cannot read later upstream commits.

**Independent tests.** The test writer sees the instruction and an outline of the public API at the base commit. It never sees the reference solution. Tests must import new names inside each test function, so a missing name fails only the tests that use it and partial credit stays meaningful. Each test name starts with `test_r<N>_`, which gives the requirement-to-test table and lets the pipeline count tests per requirement.

**Edits, not diffs, from models.** Models reply with SEARCH/REPLACE blocks. The pipeline applies them to the file text (tolerating trailing whitespace) and produces the patch with `git diff`. A block that does not match is reported back with the closest line in the file. Models are never asked to write unified diffs, which they get wrong often.

**Repair with a diagnosis.** When hidden tests fail with the reference, a judge reads the specification, patch, tests and failures and says which artifact is wrong. The pipeline then fixes only that artifact. A specification rewrite also regenerates the solution and tests. Repairs are bounded (4 rounds, at most one specification rewrite). A repair prompt shows the latest failures, so a repair could bring back an earlier problem; in one run, repairs alternated between fixing a feature test and re-breaking an existing one. Each solution repair therefore also lists the existing tests that any earlier version broke. The target adapter (`targets/click.toml`, `code_guidance`) adds facts about Click's existing tests to the specification, solution and repair prompts: `test_light_imports` allows only a fixed set of standard-library modules at import time, and tests compare `to_info_dict()`, help and prompt text exactly. Each of these facts broke existing tests in an earlier run. When pytest stops before running any test (for example an `ImportError` while it loads `conftest.py`), the end of the pytest output goes into the repair prompt, because there is no per-test failure text to show. If a minority of hidden tests still fail after the last round, the judge is asked once more; when it blames the tests, those tests are removed and every check runs again, so each requirement must still have a test that fails on the base commit. A failure blamed on the specification is not rescued this way, because removing tests would leave the faulty instruction in the package.

**Size floor.** A reference change must add at least 12 lines of code (`min_patch_lines`, blank lines and comments not counted). In the second full run, a candidate that copied the existing `possibilities` attribute of `NoSuchOption` and `NoSuchCommand` to a new `suggestions` attribute passed every check with a 4-line change; such a task tests little beyond a rename.

**Test strength measured four ways.**

- *Mutation testing* (`mutate.py`) changes one operator, condition, constant or statement on a line the reference adds. Replacements are made in the source text, so the rest of the file is untouched. Mutants run against the feature tests first; a survivor then runs against the full suite, because the task's grader also gives 0.0 when an existing test breaks. Survivors go to a judge that labels them equivalent, unspecified (behaviour the instruction does not define) or a gap. Equivalent and unspecified mutants are excluded from the score and listed with the reason.
- *Left-out requirements* (`ablate`): for each requirement, a model writes a variant of the reference that drops only that requirement. The variant must score below 1.0 through a failing test of that requirement. When it also fails another requirement's tests, the report says the requirements overlap. A variant that is not detected is treated like a surviving mutant.
- *An examples-only implementation* (`loophole`): a model rewrites the reference so that it returns or raises what the instruction's examples show for exactly those inputs, and does not apply the rule to any other input. At least one feature test must fail on it; otherwise an agent could pass by hard-coding the examples. An undetected variant goes to the same judge and the same hardening as a surviving mutant. The variant's diff and reward are in each task's report.
- *A second solution* from a different model family implements the task from the instruction alone. Tests that pass only one of two reasonable implementations check internals or behaviour the instruction leaves open. When the second solution breaks no existing test but fails feature tests, a judge decides whether the solution, the tests or the instruction is wrong. Tests it blames are rewritten and re-validated. If an implementation that already passes at least 75% of the feature tests still fails them, those tests are removed and the task is checked and measured again. The passing second solution ships as `solution_2.patch` and is selectable with `--ae SOLUTION=2`, the mechanism from Harbor's `hello-world-multiple-solutions` example.

Gaps found by any of these become new tests (`harden`), for two rounds, and for up to two more rounds while the tests would still fail the quality gate's mutation or left-out-requirement checks. The new tests go through the same checks: a new test that fails with the reference is dropped, one that already passes on the base commit is not counted, and if the checks still fail the tests are restored to their previous version. The task is then measured again. The second solution runs after the last hardening round, so it is graded against the final tests.

**Judging what the tests miss.** Surviving mutants, undetected left-out-requirement variants and an undetected examples-only implementation all go to one judge (the `strength_judge` role), because the quality gate counts its verdicts. It sees the instruction, the reference patch and each variant's diff, and it may call something a gap only with a concrete input and the two different results; those go into the hardening prompt. A gap verdict is then checked by execution: if, after the two regular hardening rounds, tests written for that gap all pass on the variant, the judge looks again with those tests as evidence, before any extra round. Both verdicts are kept in the task's evidence (`hardening_classes`, with `first_verdict` and `rechecked`). This was added after the first full run with Bedrock models, where the gate rejected six candidates whose variants DeepSeek V3.2 had judged to be test gaps. Several of those variants could not be observed by any test: one dropped `ensure_ascii=True`, which is already the default of `json.dumps`; another returned `"\n".join([])` instead of `""`; a third removed a `get_metavar` method whose result Click already derives from the type's name. Four hardening rounds could not "detect" them. The judge is now Kimi K3.1, and the ablation prompt requires a variant to change an observable result for an input its requirement covers.

**Quality gate.** The measurements decide acceptance. A task is accepted only if its mutation score is at least 0.8 (killed mutants over all mutants except those a judge finds equivalent or unspecified), every left-out-requirement variant fails a test of its requirement (unless a judge finds the variant equivalent), the examples-only implementation fails a feature test (`loophole_check`), and no credible second implementation fails tests that a judge attributed to the tests or the instruction. The first full run accepted one task, `add-max-retries-to-prompt`, with a mutation score of 0.53 and four requirements whose removal no test noticed: its tests fed prompts so few inputs that running out of input aborted the command whether or not the retry limit worked. The gate was added after that run, so such a task is now rejected or strengthened.

**Example check.** The instruction's usage example and any requirement example written as Python are executed against the reference implementation, with the package already imported. An example that raises an error it does not mention is removed from the instruction before packaging; examples that need interactive input or names from the usage example are skipped. In the first full run, one generated usage example stacked `@click.group()` on top of `@click.command()` and failed with `TypeError`; this check now removes such examples.

**Hard-coding check.** The test-writing prompt requires each requirement to be tested with at least one input that is not in the instruction's examples, and the examples-only implementation (above) proves by execution that hard-coding the examples does not pass. The evidence also lists, for each requirement, the literals its tests use that the instruction does not mention.

**Variety by construction and by measurement.** See section 6.

**Replayable runs.** Every model reply is cached under a hash of the role, system prompt, prompt, temperature and a tag. The prompt in the key is always the one built with the default context budget, so a reply from a model that received a shortened prompt still replays. The upstream commit used for the novelty search is pinned in `cache/click/manifest.json`. Failure text that goes into repair prompts is normalized (repository path, object addresses, pytest temporary directories), and pytest runs with `PYTHONHASHSEED=0` so set ordering in assertion messages does not change between runs; replays therefore produce the same prompts. `--models replay` reruns a recorded run with no API keys, and `scripts/compare_tasks.py` checks that the replayed task packages match the published ones file for file (the `replay` workflow runs both). A request that failed on every model is recorded as a failure (with any API key value removed), so a replay fails at the same request and follows the recorded path; `auto` mode asks such a request again. A replay that reaches a new plan round or a new candidate's proposal without a recording has reached the point where the recorded run stopped, for example at its time limit, and ends there; a missing recording anywhere else means the replay diverged, and the command exits with an error. In `auto` mode, a recorded reply that the output limit cut off is requested again rather than replayed. The proposer is told which features earlier candidates proposed, listed in the order they were processed, so a change in one candidate's outcome does not change the prompts of the candidates after it. (Runs 1 and 2 listed accepted candidates first; for run 3, the five run-2 proposer replies affected by the new order were copied to the new prompts' keys and marked with a `rekeyed_from` field. Those recordings are now in `cache/archive/`.)

**Two executors.** `DockerExecutor` builds the task's own `environment/Dockerfile` and grades in a container with `--network none`. `LocalExecutor` grades in a git worktree of the base commit with a virtualenv, for machines without Docker. Both run the same grader. The pristine clone is never modified; worktrees are reset to the base commit before every use.

## 4. Assumptions

- Feature tasks must be backward compatible: new behaviour is opt-in through a new parameter, function, class or method. The specification must say that existing behaviour is unchanged, and the full suite enforces it. Tasks that intentionally change existing behaviour are possible in principle (the affected existing tests would leave pass-to-pass), but this version does not generate them.
- `base_commit` is written under `[metadata]` in `task.toml`, because Harbor's schema accepts arbitrary keys there and an unknown top-level key would fail `harbor lint`'s `unknown-config-field` rule.
- Click's maintainers decline colour, theme and terminal-UI features (FAQ). The target guidance tells the models to avoid them so tasks stay realistic.
- Unreleased changes on Click's `main` (8.6.0: `Parameter.spec`, `CliRunner.invoke(context_settings=...)`, hyphen-aware help wrapping) count as existing features. The novelty gate searches `main` as well as the base commit.
- Tests run through `click.testing.CliRunner`, without a TTY and without network access.
- The task image installs `less`. Without it, 24 of Click's `echo_via_pager` tests fail in a slim Python image; with it, all 2,434 tests that run on Linux pass at the base commit, as the participant guide requires.
- Warnings are errors in Click's pytest configuration; the generated code and tests must not warn.

## 5. Reused components

| Component | Use |
|---|---|
| Harbor 0.25.0 | Task format, `harbor lint`, the official `nop` and `oracle` runs. |
| pytest 9.0.2 | Test runner; the version pinned in Click's own `uv.lock`. |
| `python:3.13.14-slim-trixie` (pinned by digest) | Base image of every task. |
| Git | Clone, worktrees, `git grep` for the novelty gate, `git apply` and `git diff`. |
| Python standard library | Everything else: `ast` for the code map, mutants and test checks; `urllib` for model calls; `difflib`; `tomllib`. taskproof has no runtime dependencies. |
| GitHub Actions | Docker and Harbor for the real runs. |

Ideas taken from public sources: SWE-bench's fail-to-pass and pass-to-pass lists; Harbor's guidance on reward hacking (separate solutions, canary strings, pinned images, no upstream history in the image); mutation testing in general. No code was copied from other hackathon submissions.

## 6. Task variation strategy

Variation is enforced at three points.

1. **Planning.** The code map splits Click into work areas: one per module, and one per large class in `core.py` (`Context`, `Command`, `Group`, `Parameter`, `Option`, `Argument`). The planner pairs areas with nine behaviour axes (`value-parsing`, `cross-parameter-rules`, `stateful-interaction`, `lookup-dispatch`, `output-formatting`, `input-expansion`, `configuration-precedence`, `introspection`, `error-reporting`). Each area is used at most once per plan and each axis at most twice, so tasks differ in the kind of rule they add, not only in names.
2. **Before generation.** A proposal is compared with the accepted tasks on its text before any code is generated.
3. **At acceptance.** Similarity combines the TF-IDF cosine of title, summary and requirements (0.5), the overlap of the functions and classes the reference patch changes (0.3) and whether the axis is the same (0.2). A candidate above 0.5 against any accepted task is rejected. The summary shows the full similarity matrix of the accepted tasks.

Difficulty is measured, not guessed: added lines / 40 + files touched + requirements / 2, with the thresholds in `task.toml`'s `difficulty_explanation`.

## 7. Model choices

The published tasks are generated only by models from Chinese developers (Moonshot AI, Alibaba's Qwen, DeepSeek, Z.AI and MiniMax), served by Amazon Bedrock in `ap-south-1`. The project's AWS account has no access to Claude or other US models. Bedrock is called through its Converse API with a Bedrock API key (`AWS_BEARER_TOKEN_BEDROCK`) as a bearer token, so no AWS SDK is needed.

| Role | Model | Fallbacks | Why |
|---|---|---|---|
| planner, proposer, spec writer | Kimi K3.1 | GLM-5, DeepSeek V3.2, Qwen3 235B | strongest general model available; long context for the code map and source |
| solver (reference solution) | Kimi K3.1 | GLM-5, Qwen3 Coder 480B, DeepSeek V3.2 | strongest coding model available |
| test writer | Qwen3 Coder 480B | GLM-5, DeepSeek V3.2, MiniMax M2.5 | a coding model from a different developer than the solver |
| second solver | DeepSeek V3.2 | GLM-5, Qwen3 235B, MiniMax M2.5 | independent of the solver |
| judge (novelty, diagnosis), ablator | DeepSeek V3.2 | GLM-4.7 Flash, Qwen3 235B, Kimi K2.5 | short, frequent calls |
| strength judge (what the tests miss) | Kimi K3.1 | GLM-5, DeepSeek V3.2 | the quality gate depends on these verdicts |

On 6 December 2026, in `ap-south-1`, each of these models answered a test request, wrote valid SEARCH/REPLACE blocks and returned valid JSON. GLM 5.3 and 5.4 are listed by Bedrock but refused for this account, and every call in `us-west-2` was refused, so neither is configured. Kimi K3.1 is called through the `global.` cross-region inference profile, which exists in every region. It rejects the `temperature` setting, so the client retries without it and leaves it out for that model afterwards. As a last resort, each role ends with the same developers' models on NVIDIA's free endpoint (Kimi K3.1 Pro, MiniMax M3.1 Flash), used only if Bedrock fails.

Each role tries its ordered list from `taskproof.toml`. Models without a key are skipped. A model that rejects the request or has no quota left is dropped for the rest of the run. `HTTP 429` waits honour `Retry-After` up to 90 seconds; a Bedrock model that stays throttled is tried last for five minutes instead of being dropped, because its per-minute limits recover. A model that returns 503 or times out twice is tried last for 30 minutes, and a request that every model fails for such reasons waits a minute and tries the list once more. At startup the factory asks each provider which models the key can use and drops the others. Models from the same developer count as one family whichever provider serves them, so the test writer and the second solver avoid the solver's developer.

The code keeps support for the free providers used during development (Gemini from Google AI Studio, NVIDIA's Nemotron, OpenRouter and Groq, all through OpenAI-compatible endpoints with streamed replies). Adding them to the role lists is enough to use them. The first four factory runs used them; their recorded replies are kept in `cache/archive/click-free-models-runs-1-4/` and are not read by the pipeline, so the published tasks come only from the models above. Gemini model names change often, so a role whose configured Gemini models are all gone gets the newest Flash models from Gemini's list. GitHub Models, an earlier free option, was retired by GitHub on 30 July 2026 and is not used.

Reasoning models count hidden reasoning against the output limit, so Bedrock requests ask for up to 16,384 output tokens (halved automatically when a model allows fewer). A reply cut off by the limit is reported to the model as truncated instead of being applied in part. Prompts are built by functions of a context budget: when a model's input limit is smaller, the prompt is rebuilt with smaller source excerpts (`llm.py`, `context.py`). Source excerpts are exact: complete files when they fit, otherwise the import block plus the focal classes and functions, chosen with `ast`. The models that produced each task are recorded in its `task.toml` and evidence.

## 8. Security

Repository content and generated code are untrusted. The Docker executor grades with `--network none`, read-only mounts for the tests and patches, and a fresh container per run. Model API keys are read from environment variables and are never written to tasks, logs or the cache; the local executor removes variables whose names look like secrets before running tests. Task images contain no credentials, and tests need no network. The local executor runs generated code on the host and is meant for development only.

## 9. Validation evidence

For each accepted task, `evidence/click/<task>/` holds `report.md` (validation matrix, requirement-to-test table, left-out-requirement results, mutants and how survivors were judged, hard-coding check, generation history, models), `validation.json` (the same data) and the grader logs of the package checks. `evidence/click/summary.md` covers the run: baseline counts, per-task results, the similarity matrix, Harbor results, every rejected candidate with its reason, and model usage. `evidence/click/harbor/` keeps the Harbor lint output and verifier logs. The `replay` workflow repeats the published run from `cache/click/` with no API keys and checks with `scripts/compare_tasks.py` that the replayed task packages match `tasks/click/` file for file. The `blind-solve` workflow lets a real coding agent (`mini-swe-agent` through Harbor, with DeepSeek V3.2 on Bedrock) attempt the published tasks from their instructions alone and writes the rewards to `evidence/click/blind-solve/`. It was tested once before the deadline, on a task from an earlier run (`click-add-regex-param-type`, Actions run 47673400116): the agent solved it in 7.5 minutes with reward 1.0, passing 25 of 25 feature tests. It has not yet been run on the final five tasks.

## 10. Manual fixes

None. Every task in `tasks/` was produced by the pipeline; nothing was edited by hand. The dry-run fixture in `fixtures/click-dry-run/` was written by hand to test the pipeline without API keys. The task it produces exists only under `runs/` and is not part of the submitted dataset.

Two maintenance steps touched the recorded model replies, never a task: before run 3, five proposer replies from run 2 were copied to the cache keys of the reordered prompts (see "Replayable runs"); and before the switch to Bedrock, the recordings of runs 1 to 4 were moved to `cache/archive/` so that no reply from those models reaches the published tasks.

## 11. Limitations

- The shared verifier means an agent running as root could in principle tamper with the Python installation in its container. The grader's restore step covers the repository and pytest configuration, not site-packages.
- Model quality limits acceptance rates; rejected candidates and the reasons are reported rather than hidden.
- The first four runs used free tiers, which limited throughput: on 4 December 2026 each Gemini Flash model allowed 20 requests a day, the newest Flash models often answered 503, and NVIDIA's hosted models had no daily cap but often took several minutes per reply or timed out. A five-task run took two to four hours on GitHub Actions. The published run uses paid Bedrock models instead. A run that stops for any reason continues from the recorded replies the next time.
- Only models that the project's AWS account can call are used: models from Chinese developers on Bedrock. Claude and other US models were not available to it.
- The local executor does not isolate generated code.
- Only Python targets with pytest are supported. Adding Zod or jsoncpp would need a grader for vitest or ctest and a target file.
