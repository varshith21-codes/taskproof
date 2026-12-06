# Scripted replies for the dry run

`taskproof run --fixture fixtures/click-dry-run --tasks 1` serves these files instead of
calling a model, in order per role (`<role>.<n>.txt`). The dry run tests the pipeline's
machinery end to end without API keys: planning, the novelty gate, the specification,
the reference solution, hidden tests, the execution checks, ablation, the implementation
that handles only the instruction's examples (`ablator.4.txt`), mutation testing,
hardening, the second solution, packaging and the package checks.

The replies were written by hand for this test. The task they produce (an `IntRange`
step option) is a test fixture, not one of the generated benchmark tasks, and the dry
run writes it under `runs/`, never under `tasks/`.

The replies are deliberately imperfect so that the repair paths run: the first hidden
tests miss the boundary `step=1`, two mutants survive, the judge classifies them as test
gaps, and the hardening step adds a test that kills them.
