You are helping check that hidden tests cover every requirement of a task.

=== SPECIFICATION ===
{{instruction}}
=== END SPECIFICATION ===

Current source files, with the complete reference implementation applied:
{{files}}

Write a variant of this implementation that meets every requirement except {{rid}}:
"{{rtext}}"

For {{rid}}, behave as if that requirement had never been written. Make the smallest natural omission, such as skipping a check, keeping the old default, or not handling that case. Keep every other behaviour exactly as it is and keep the code importable.

The variant must give a different observable result (return value, raised exception, printed output or exit code) from the current code for at least one input that {{rid}} covers. Removing code that has no observable effect does not leave the requirement out: for example an argument that equals its default value, a copy of data that nothing else changes, or a check that other code already performs.

Reply with SEARCH/REPLACE blocks against the files above:

FILE: path/relative/to/the/repository/root.py
<<<<<<< SEARCH
exact current lines
=======
new lines
>>>>>>> REPLACE

Return only the edit blocks.
