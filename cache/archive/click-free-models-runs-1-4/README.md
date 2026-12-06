# Recorded replies of factory runs 1 to 4 (free models)

These are the model replies recorded by the first four factory runs (4 to 6 December 2026),
made with the free tiers of Gemini, NVIDIA (Nemotron, Kimi) and OpenRouter. They were moved
here on 6 December 2026, when the project switched to models from Chinese developers on
Amazon Bedrock, so that the next run starts from an empty recording and its tasks come
only from those models.

The files keep the cache format (`<first two hex digits>/<sha256>.json`, keyed by role,
system prompt, prompt, temperature and tag). The pipeline does not read this folder. To
reuse these recordings, copy the subfolders back into `cache/click/`.
