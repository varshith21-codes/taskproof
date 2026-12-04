Write the hidden test file for this task. The tests decide whether an implementation meets the specification below. You have not seen any implementation, so test the specified behaviour only.

=== SPECIFICATION GIVEN TO THE AGENT ===
{{instruction}}
=== END SPECIFICATION ===

Public API at the base commit (the feature does not exist yet):
```
{{outline}}
```

Example of this repository's test style:
```python
{{style}}
```

Rules:
- One file, `{{test_path}}`, using pytest. {{runner_hint}}
- Name every test `test_r<N>_<what>`, where R<N> is the single requirement it checks. Write at least {{per_req}} tests for each requirement.
- Import new names inside each test function, never at module level, so a missing name fails only the tests that use it. Module-level imports may only be pytest, the standard library and names that exist today.
- Use only the interface in the specification. Do not rely on private attributes, helper names or message wording beyond the exact messages the specification quotes.
- Check only what the specification states. Where it describes part of a result (some keys of a dict, part of a message, part of the help text), check those parts, not equality with a complete value.
- For every requirement, use at least one input that does not appear in the specification's examples, so hard-coding the examples cannot pass.
- Tests must be deterministic and fast: no network, no sleeping, no randomness, files only under `tmp_path`.
- Warnings are errors in this repository's pytest configuration.
- Every test must fail on the base commit, where the feature is missing, and pass on any correct implementation.
{{feedback}}
Return only the Python file, in one ```python block.
