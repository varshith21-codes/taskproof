A generated task failed validation. Decide which artifact is wrong.

=== SPECIFICATION ===
{{instruction}}
=== END SPECIFICATION ===

Reference implementation (diff against the base commit):
```diff
{{patch}}
```

Hidden tests:
```python
{{tests}}
```

Failures when the tests run against the reference implementation:
{{failures}}

Choose one:
- "solution": the implementation does not do what the specification says.
- "tests": a test checks something the specification does not require, or checks it wrongly.
- "spec": the specification is ambiguous or contradicts itself, so both readings are defensible.

Return only JSON:
{"verdict": "solution" or "tests" or "spec", "explanation": "...", "fix": "concrete instructions for fixing that artifact"}
