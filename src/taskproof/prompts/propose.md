You are designing one feature-development task for evaluating AI coding agents on {{repo}} ({{language}}) at release {{release}}.

Area: {{area}}
Axis: {{axis}}
Starting idea: {{idea}}

Public API of the area at the base commit:
```
{{outline}}
```

Package exports: {{exports}}

Already exists upstream (do not propose): {{upstream}}

Ideas already rejected or taken (do not repeat): {{taken}}

Repository guidance:
{{guidance}}

Refine the idea into one feature. It must:
- add behaviour that does not exist yet. Not a bug fix, refactor, rename, performance change or documentation-only change;
- stay backward compatible: existing calls behave exactly as before, and the new behaviour is opt-in through a new parameter, class, function or method;
- need roughly 30-150 changed lines of library code, mostly in this area;
- be testable through the public API with pytest: deterministic, no network, no TTY, no sleeping, files only in a temporary directory;
- have 3 to 6 requirements, each independently testable, covering normal use, boundaries and invalid input.

Return only JSON:
{
  "title": "imperative title, under 70 characters",
  "slug": "kebab-case-id",
  "summary": "two sentences: what users can do after the change",
  "public_api": ["exact new names or signatures"],
  "touched_symbols": ["qualified names from the outline that the change edits, e.g. IntRange.__init__"],
  "novelty_probes": ["3-6 identifiers or phrases that would appear in the source if the feature already existed"],
  "requirements": ["one sentence per requirement"]
}
