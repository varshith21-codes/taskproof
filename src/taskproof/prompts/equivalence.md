Mutation testing made small changes to a reference implementation, and these mutants passed every hidden test. Decide for each one whether that is a problem.

=== SPECIFICATION ===
{{instruction}}
=== END SPECIFICATION ===

Surviving mutants:
{{mutants}}

Classify each mutant:
- "equivalent": no input allowed by the specification can tell it apart from the original.
- "unspecified": it changes behaviour that the specification does not define.
- "gap": it breaks behaviour the specification requires, so the tests should have caught it. Describe an input that shows the difference.

Return only JSON:
{"mutants": [{"id": "<id>", "class": "equivalent" or "unspecified" or "gap", "reason": "...", "input": "for gaps: an input that exposes the difference"}]}
