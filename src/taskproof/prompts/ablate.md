You are helping check that hidden tests cover every requirement of a task.

=== SPECIFICATION ===
{{instruction}}
=== END SPECIFICATION ===

Current source files, with the complete reference implementation applied:
{{files}}

Write a variant of this implementation that meets every requirement except {{rid}}:
"{{rtext}}"

For {{rid}}, behave as if that requirement had never been written. Make the smallest natural omission, such as skipping a check, keeping the old default, or not handling that case. Keep every other behaviour exactly as it is and keep the code importable.

Reply with SEARCH/REPLACE blocks against the files above:

FILE: path/relative/to/the/repository/root.py
<<<<<<< SEARCH
exact current lines
=======
new lines
>>>>>>> REPLACE

Return only the edit blocks.
