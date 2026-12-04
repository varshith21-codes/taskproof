Some hidden tests for this task are wrong. Rewrite the test file.

=== SPECIFICATION ===
{{instruction}}
=== END SPECIFICATION ===

What went wrong:
{{problems}}

Current test file:
```python
{{tests}}
```

Keep every rule of the original brief: one requirement per test, names `test_r<N>_<what>`, at least {{per_req}} tests per requirement, new names imported inside the test functions, only specified behaviour, deterministic, and every test must fail when the feature is missing. {{runner_hint}}

Return the complete corrected file in one ```python block.
