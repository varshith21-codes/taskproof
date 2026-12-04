Decide whether a proposed feature already exists in {{repo}} at release {{release}} or upstream, or is really a bug fix.

Proposal:
{{proposal}}

Relevant source at the base commit:
```
{{source}}
```

Search hits for the proposal's probe strings in the base commit and upstream ({{upstream_ref}}):
{{hits}}

"exists" is true if users can already get this behaviour through a public API, even under another name.
"bug_fix" is true if the change mainly corrects behaviour that is documented or clearly intended today.

Return only JSON:
{"exists": true or false, "bug_fix": true or false, "reason": "one or two sentences"}
