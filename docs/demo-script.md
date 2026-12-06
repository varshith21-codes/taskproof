# Walkthrough video outline (about 5 minutes)

Record the screen with the repository open. Keep a terminal and the browser side by side.

## 1. The problem (30 s)

Show `README.md`. Say what the factory produces: Harbor tasks for Click 8.5.1 at commit `cf19179e…`, each with an instruction, a reference patch, hidden tests and an environment. The point is that every grade can be trusted, so most of the pipeline checks tasks instead of writing them.

## 2. One task (60 s)

Open `tasks/click/<task>/`:

- `instruction.md`: numbered requirements, the exact interface, the messages.
- `solution/solution.patch` and `solution_2.patch`: two implementations from different models.
- `tests/test_tp_<feature>.py`: test names start with the requirement they check.
- `tests/fail_to_pass.json` and `pass_to_pass.json`: the new tests and the 2,434 existing ones that pass in the task image.
- `task.toml`: `base_commit`, licence, the models that produced the task.

## 3. The pipeline running (90 s)

Run the dry run, which needs no keys:

```bash
taskproof run --fixture fixtures/click-dry-run --tasks 1 --executor local
```

Narrate the console lines: baseline runs, plan, proposal, novelty verdict, specification, solution, tests, `check ok`, the three left-out-requirement variants and the examples-only implementation, `measured: mutants=22, killed=20, ablations_detected=3, examples_only=detected`, the judge marking two survivors as gaps, hardening, `killed=22`, the second solution, and the final nop 0.0 / oracle 1.0. In the task's `report.md`, the "Hard-coding check" section shows the examples-only implementation's diff and its reward of 0.50.

If time allows, show the start of a real run in the GitHub Actions log of the `factory` workflow.

## 4. The evidence (60 s)

Open `evidence/click/summary.md`: the table of accepted tasks (nop, oracle, second solution, mutants killed, left-out requirements detected), the similarity matrix, the Harbor results and the rejected candidates with reasons.

Open one `evidence/click/<task>/report.md`: the validation matrix, the requirement-to-test table, a surviving mutant and how it was judged, the quality gate, the generation history.

Open `evidence/click/rejected/`: a candidate the quality gate turned down, with its mutation score and the requirements no test noticed. This shows the factory rejecting its own weak output.

## 5. Official checks (40 s)

Show the Harbor step in the Actions log, or run it:

```bash
harbor run -p tasks/click/<task> -a nop    -k 1 -o jobs/nop    --no-delete -y   # 0.0
harbor run -p tasks/click/<task> -a oracle -k 1 -o jobs/oracle --no-delete -y   # 1.0
```

## 6. Variety and limits (30 s)

Point at the axes in `taskproof.toml` and the similarity matrix: the five tasks touch different modules and add different kinds of rules. Mention the limits from the technical explanation: shared verifier, model quality and acceptance rate, local executor without isolation.

## 7. Repeatability and a real agent (30 s)

Point out that every model reply is recorded in `cache/click/`, so the `replay` workflow can repeat the run with no API keys and compare the packages file for file. Then show the `blind-solve` run in Actions (run 47673400116): a real coding agent, `mini-swe-agent` with DeepSeek V3.2, solved a task through Harbor with reward 1.0.
