Write the task specification that an AI coding agent will receive. The agent sees only this text and the repository at {{workdir}}. It never sees the tests or a solution.

Feature proposal:
{{proposal}}

Relevant source at the base commit:
```
{{source}}
```
{{feedback}}
Rules:
- Describe observable behaviour only: inputs, outputs, return values, raised exceptions, exit codes and printed text. Do not explain how to implement it and do not name private helpers.
- Give the exact public interface the tests will use: import path, name, parameters and defaults. Names, signatures, base classes and exports belong in "interface", not in the requirements.
- Number the requirements R1, R2, ... (3 to 6). Each describes behaviour a test can observe by calling the interface, must be independently testable and must not overlap another.
- When the feature adds to an existing result (for example new keys in a dict that existing code already fills), say that the existing content stays and specify only what is new. Never give a complete expected value that depends on existing fields you have not seen in the source above.
- When a requirement involves an error, give the exception type, or for command-line errors the exit code and the exact message text that must appear.
- Cover boundaries and invalid input explicitly and say what happens in each case. Leave nothing to guess.
- Existing behaviour must stay unchanged when the new feature is not used. Say so in the constraints.
- Examples show usage and results only, never implementation code.

Facts about the repository's existing tests. A requirement that conflicts with them cannot be implemented without breaking those tests:
{{code_guidance}}

Return only JSON:
{
  "title": "...",
  "background": "2-4 sentences on the relevant existing behaviour",
  "summary": "what to build, in 2-3 sentences",
  "interface": ["`{{package}}.Name(param=default)` defined in `{{source_root}}/module.py` and exported from `{{package}}`"],
  "requirements": [{"id": "R1", "text": "...", "example": "optional: one input and its result"}],
  "messages": ["exact user-visible message templates, if any"],
  "constraints": ["..."],
  "example": "short Python usage example without implementation"
}
