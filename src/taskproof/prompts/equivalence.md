Changed versions of a reference implementation passed every hidden test: small mutants, versions written to leave out one requirement, or a version that handles only the instruction's examples. Decide for each one whether that shows a gap in the tests.

=== SPECIFICATION ===
{{instruction}}
=== END SPECIFICATION ===

The reference implementation, as a patch against the original library:
```diff
{{reference}}
```

Changed versions that passed every hidden test (each diff is against the reference):
{{mutants}}
{{evidence}}
Classify each one:
- "equivalent": no input allowed by the specification gives a different observable result (return value, raised exception, printed output, exit code, help text). Typical cases: removing an argument that equals the function's default value (for example `ensure_ascii=True` in `json.dumps`), removing a copy or a check whose effect other code already guarantees, joining an empty list instead of returning an empty string, or a value the library already falls back to on its own.
- "unspecified": it changes only behaviour that the specification does not define, such as inputs it never mentions.
- "gap": there is a concrete input, allowed by the specification, on which the specification requires a result that this version does not give.

Before you answer "gap", work out the exact input and the result each version gives, using the reference patch, the diff and your knowledge of the library's existing code. If you cannot name an input on which the two results differ, the answer is not "gap". When evidence above shows that tests written for an earlier gap verdict all pass on the changed version, check again whether the difference can be observed at all.

Return only JSON:
{"mutants": [{"id": "<id>", "class": "equivalent" or "unspecified" or "gap", "reason": "...", "input": "for gaps: a concrete call or command line", "reference_result": "for gaps: what the reference gives", "variant_result": "for gaps: what the changed version gives"}]}
