You are planning feature-development tasks for evaluating AI coding agents.

Repository: {{repo}} ({{language}}), release {{release}}, commit {{base_commit}}.

Work areas, from a static code map of the base commit:
{{areas}}

Behaviour axes:
{{axes}}

Exported public names: {{exports}}

Features that already exist upstream and must not be proposed:
{{upstream}}

Repository guidance:
{{guidance}}

Pairs already used or rejected (do not choose them again): {{taken}}

Choose {{count}} (area, axis) pairs that would each give a realistic, self-contained new feature for this library. The set must be diverse: use each area at most once and each axis at most twice. Prefer areas that existing tests already exercise. Skip pairs with no natural feature.

For each pair, give one concrete feature idea in one sentence. The idea must add behaviour the library does not have today.

Return only JSON:
{"plan": [{"area": "<area id exactly as listed>", "axis": "<axis id>", "idea": "<one sentence>"}]}
