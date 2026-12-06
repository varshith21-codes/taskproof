You are helping check that hidden tests cannot be passed by an implementation that only handles the examples in a task's instruction.

=== SPECIFICATION ===
{{instruction}}
=== END SPECIFICATION ===

Current source files, with the complete reference implementation applied:
{{files}}

Write a variant that handles only the specification's examples. For exactly the inputs that appear in the examples, it must give the documented result: compare the input with the example values and return or raise what the example shows. For every other input, it must not apply the new rule: accept the value unchanged, skip the check, or keep the old behaviour.

Keep the new names, parameters and signatures from the specification so the code imports and the examples still work, and keep the behaviour that the specification leaves unchanged.

Reply with SEARCH/REPLACE blocks against the files above:

FILE: path/relative/to/the/repository/root.py
<<<<<<< SEARCH
exact current lines
=======
new lines
>>>>>>> REPLACE

Return only the edit blocks.
