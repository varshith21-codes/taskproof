Implement the following feature in the {{repo}} repository.

=== TASK ===
{{instruction}}
=== END TASK ===

Current source files (complete text at the base commit):
{{files}}

Reply with SEARCH/REPLACE edit blocks in exactly this format:

FILE: path/relative/to/the/repository/root.py
<<<<<<< SEARCH
exact lines copied from the current file, enough of them to be unique
=======
the new lines
>>>>>>> REPLACE

Rules:
- Edit library code under {{source_root}}/ only. Never edit or add tests.
- SEARCH text must match the current file exactly, including indentation. Keep each block small.
- To create a new file, leave the SEARCH section empty.
- Follow the style of the surrounding code and keep existing behaviour unchanged.
- Export new public names from {{package_init}} when the interface says they are exported.

Facts about the repository's existing tests, which must keep passing:
{{code_guidance}}
{{extra}}
Return only the edit blocks.
