"""Model client: OpenAI-compatible chat completions, provider fallback and a replay cache.

Replies are cached by a hash of (role, system prompt, prompt, temperature, tag),
not by model, so a finished run can be replayed exactly with no API keys.
"""

from __future__ import annotations

import json
import os
import re
import time
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass, field
from pathlib import Path

from taskproof.util import EventLog, estimate_tokens, read_json, read_text, sha256, write_json

PROVIDERS = {
    # Amazon Bedrock through its Converse API, authenticated with a Bedrock API key
    # (bearer token); the region comes from AWS_REGION. See _post_bedrock.
    "bedrock": ("https://bedrock-runtime.{region}.amazonaws.com", "AWS_BEARER_TOKEN_BEDROCK"),
    "gemini": ("https://generativelanguage.googleapis.com/v1beta/openai", "GEMINI_API_KEY"),
    "groq": ("https://api.groq.com/openai/v1", "GROQ_API_KEY"),
    "openrouter": ("https://openrouter.ai/api/v1", "OPENROUTER_API_KEY"),
    "nvidia": ("https://integrate.api.nvidia.com/v1", "NVIDIA_API_KEY"),
    "cerebras": ("https://api.cerebras.ai/v1", "CEREBRAS_API_KEY"),
    "mistral": ("https://api.mistral.ai/v1", "MISTRAL_API_KEY"),
    "openai": ("https://api.openai.com/v1", "OPENAI_API_KEY"),
    "ollama": ("http://localhost:11434/v1", None),
}


class LLMError(RuntimeError):
    pass


# Prefixes of Bedrock cross-region inference profiles: us.anthropic..., in.moonshotai..., global.zai...
_PROFILE_PREFIXES = {"us", "eu", "apac", "ap", "in", "jp", "au", "ca", "us-gov", "global"}
# One name per model developer, whichever provider serves the model.
_DEVELOPERS = {"moonshot": "moonshotai", "deepseek-ai": "deepseek", "minimaxai": "minimax", "z-ai": "zai",
               "zai-org": "zai", "thudm": "zai", "alibaba": "qwen"}


def family(spec: str | None) -> str:
    """Model family (its developer), used to keep tests and the second solution away from the
    solver's family: "gemini", "nvidia" (Nemotron), "moonshotai" (Kimi), "zai" (GLM), "deepseek",
    "qwen", "minimax", "anthropic", "openai" ..."""
    if not spec or ":" not in spec:
        return spec or ""
    provider, model = spec.split(":", 1)
    if provider == "gemini":
        return "gemini"
    if provider == "bedrock":
        parts = model.split(".")
        if len(parts) > 2 and parts[0] in _PROFILE_PREFIXES:
            parts = parts[1:]
        name = parts[0]
    else:
        model = model.removesuffix(":free")
        if "nemotron" in model:
            return "nvidia"
        name = model.split("/")[0] if "/" in model else provider
    return _DEVELOPERS.get(name, name)


class ReplayMiss(LLMError):
    """No recorded reply in replay mode. `role` lets the pipeline tell a recording that
    ended (the next plan or proposal was never requested) from a replay that diverged."""

    def __init__(self, message: str, role: str = ""):
        super().__init__(message)
        self.role = role


def scrub(text: str) -> str:
    """Remove API key values from text that is written to the cache, which is committed."""
    for env in {k for _, k in PROVIDERS.values() if k} | {"AWS_BEARER_TOKEN_BEDROCK"}:
        value = os.environ.get(env, "")
        if len(value) >= 8:
            text = text.replace(value, "[redacted]")
    return text


class _RateLimited(Exception):
    def __init__(self, wait: float | None, detail: str):
        super().__init__(detail)
        self.wait = wait


class _Transient(Exception):
    pass


class _Fatal(Exception):
    pass


class _TooLarge(Exception):
    """The request is too large for this model; try the next model without dropping this one."""


@dataclass
class Reply:
    text: str
    model: str
    cached: bool
    key: str
    usage: dict = field(default_factory=dict)


def _retry_after(headers, detail: str) -> float | None:
    value = headers.get("retry-after") if headers else None
    if value:
        try:
            return float(value)
        except ValueError:
            pass
    match = re.search(r'retryDelay"?\s*[:=]\s*"?(\d+(?:\.\d+)?)s', detail) or \
        re.search(r"wait (\d+) seconds", detail) or \
        re.search(r"try again in\s+(?:(\d+)m)?(\d+(?:\.\d+)?)s", detail)
    if not match:
        return None
    if match.lastindex == 2:
        return float(match.group(1) or 0) * 60 + float(match.group(2))
    return float(match.group(1))


class Scripted:
    """Canned replies for dry runs: fixtures/<name>/<role>.<n>.txt, served in order per role."""

    def __init__(self, directory: Path):
        self.queues: dict[str, list[Path]] = {}
        for path in sorted(Path(directory).glob("*.txt")):
            role = path.name.split(".", 1)[0]
            self.queues.setdefault(role, []).append(path)

    def next(self, role: str) -> str:
        queue = self.queues.get(role) or []
        if not queue:
            raise LLMError(f"scripted fixture has no reply left for role '{role}'")
        return read_text(queue.pop(0))


class LLM:
    def __init__(self, config: dict, cache_dir: Path, mode: str = "auto",
                 events: EventLog | None = None, scripted_dir: Path | None = None):
        if mode not in ("auto", "replay", "live"):
            raise ValueError(f"unknown model mode {mode}")
        self.roles: dict[str, list[str]] = config.get("roles", {})
        self.model_cfg: dict[str, dict] = config.get("models", {})
        self.provider_defaults: dict[str, dict] = config.get("provider_defaults", {})
        self.budget = int(config.get("context_budget_tokens", 16000))
        self.timeout = float(config.get("timeout_sec", 600))              # whole reply
        self.read_timeout = float(config.get("read_timeout_sec", 180))   # silence between chunks
        self.call_budget = float(config.get("call_budget_sec", 1500))    # all models together, per request
        self.stream = bool(config.get("stream", True))
        self.max_wait = float(config.get("max_wait_sec", 90))
        self.cache_dir = Path(cache_dir)
        self.mode = mode
        self.events = events or EventLog(None, quiet=True)
        self.scripted = Scripted(scripted_dir) if scripted_dir else None
        self.dead: set[str] = set()
        self.cooldown: dict[str, float] = {}      # model -> time until which it is skipped
        self.cooldown_sec = float(config.get("cooldown_sec", 600))
        self.usage: list[dict] = []
        self.no_temperature: set[str] = set()     # Bedrock models that reject the temperature setting

    # -- configuration --------------------------------------------------
    @staticmethod
    def has_key(spec: str) -> bool:
        provider = spec.split(":", 1)[0]
        if provider not in PROVIDERS:
            return False
        key_env = PROVIDERS[provider][1]
        return key_env is None or bool(os.environ.get(key_env))

    def chain(self, role: str, avoid: set[str] | None = None) -> list[str]:
        """Usable models for a role, in order. Models cooling down after failures go last,
        and models of an avoided family are used only when nothing else is left."""
        specs = self.roles.get(role) or self.roles.get("default", [])
        usable = [s for s in specs if s not in self.dead and self.has_key(s)]
        now = time.time()
        ready = [s for s in usable if self.cooldown.get(s, 0) <= now]
        cooling = sorted((s for s in usable if s not in ready), key=lambda s: self.cooldown[s])
        ordered = ready + cooling
        if avoid:
            ordered = [s for s in ordered if family(s) not in avoid] + [s for s in ordered if family(s) in avoid]
        return ordered

    def describe(self) -> dict:
        return {role: self.chain(role) for role in sorted(self.roles)}


    # -- calls ----------------------------------------------------------
    def complete(self, role: str, prompt, *, system: str | None = None, temperature: float = 0.2,
                 max_tokens: int | None = None, tag: str = "", avoid: set[str] | None = None) -> Reply:
        """`prompt` is a string, or a function of a context budget (in tokens) that builds one.

        The cache key always uses the prompt built with the default budget, so a reply
        from a small-context model that saw a shortened prompt replays the same way.
        """
        build = prompt if callable(prompt) else None
        prompt = build(self.budget) if build else prompt
        key = sha256(json.dumps([role, system, prompt, temperature, tag], ensure_ascii=False))
        path = self.cache_dir / key[:2] / f"{key}.json"
        entry = read_json(path) if self.scripted is None and self.mode in ("auto", "replay") and path.exists() else None
        # Every model failed for this request in the recorded run. A replay fails the same way,
        # so it follows the recorded run's path; auto mode asks again (most failures are transient).
        if entry and entry.get("failed"):
            if self.mode == "replay":
                self.usage.append({"role": role, "model": None, "cached": True, "failed": True})
                self.events("llm-cached-failure", role=role, error=str(entry.get("error", ""))[:160])
                raise LLMError(entry.get("error") or "the recorded request failed")
            entry = None
        # In auto mode a recorded reply that the output limit cut off is asked for again
        # (and the recording replaced); replay mode always repeats the recording exactly.
        if entry and self.mode == "auto" and (entry.get("usage") or {}).get("finish_reason") == "length":
            self.events("llm-cache-retry", role=role, model=entry.get("model"), reason="recorded reply was cut off")
            entry = None
        if entry:
            self.usage.append({"role": role, "model": entry.get("model"), "cached": True})
            self.events("llm-cached", role=role, model=entry.get("model"))
            return Reply(entry["text"], entry.get("model", "?"), True, key, entry.get("usage", {}))
        if self.mode == "replay" and self.scripted is None:
            raise ReplayMiss(f"no cached reply for role '{role}' (key {key[:12]})", role=role)
        started = time.time()
        if self.scripted is not None:
            text, model, usage = self.scripted.next(role), "scripted", {}
        else:
            try:
                text, model, usage, sent = self._call_chain(role, system, prompt, build, temperature, max_tokens, avoid)
            except LLMError as exc:
                # Recorded so that a replay of this run fails at the same request.
                write_json(path, {"role": role, "failed": True, "error": scrub(str(exc))[:2000], "tag": tag,
                                  "temperature": temperature, "system": system, "prompt": prompt})
                raise
            entry = {"role": role, "model": model, "tag": tag, "temperature": temperature,
                     "usage": usage, "system": system, "prompt": prompt, "text": text}
            if sent != prompt:
                entry["sent_prompt"] = sent
            write_json(path, entry)
        seconds = round(time.time() - started, 1)
        self.usage.append({"role": role, "model": model, "cached": False, "seconds": seconds, **usage})
        self.events("llm", role=role, model=model, seconds=seconds,
                    prompt_tokens=usage.get("prompt_tokens"), completion_tokens=usage.get("completion_tokens"))
        return Reply(text, model, False, key, usage)

    def limits(self, spec: str) -> dict:
        provider = spec.split(":", 1)[0]
        return {**self.provider_defaults.get(provider, {}), **self.model_cfg.get(spec, {})}

    def _fit(self, system, prompt, build, limit):
        """The prompt, rebuilt with a smaller context budget if the model's input limit needs it."""
        size = estimate_tokens((system or "") + prompt)
        if not limit or size <= limit:
            return prompt
        budget = self.budget
        for _ in range(4):
            if build is None:
                return None
            budget = int(budget * limit / size * 0.9)
            if budget < 1200:
                return None
            prompt = build(budget)
            size = estimate_tokens((system or "") + prompt)
            if size <= limit:
                return prompt
        return None

    def _call_chain(self, role, system, prompt, build, temperature, max_tokens, avoid=None):
        """Try the role's models in order; when every model failed only for transient
        reasons (overload, timeouts), wait a minute and go through the chain once more."""
        errors: list[str] = []
        started = time.time()
        for round_no in range(2):
            chain = self.chain(role, avoid)
            if not chain:
                break
            transient_only = True
            for spec in chain:
                if time.time() - started > self.call_budget:
                    errors.append(f"gave up after {self.call_budget:.0f} s without a usable reply")
                    raise LLMError(f"no model answered for role '{role}' in time: " + " | ".join(errors[-6:]))
                result, transient = self._try_model(spec, system, prompt, build, temperature, max_tokens, errors)
                if result is not None:
                    return result
                transient_only = transient_only and transient
            if not transient_only or round_no == 1:
                break
            self.events("llm-retry-chain", role=role, seconds=60)
            time.sleep(60)
        if not errors:
            raise LLMError(f"no model with an API key is configured for role '{role}'. Set GEMINI_API_KEY, "
                           "NVIDIA_API_KEY, OPENROUTER_API_KEY, GROQ_API_KEY or AWS_BEARER_TOKEN_BEDROCK.")
        raise LLMError(f"no model answered for role '{role}': " + " | ".join(errors[-6:]))

    def _try_model(self, spec, system, prompt, build, temperature, max_tokens, errors):
        """One model with bounded retries. Returns ((text, spec, usage, sent) or None, failed-transiently).

        A model that is overloaded or slow twice in a row cools down (is tried last) for
        `cooldown_sec`; one that is out of quota or rejects the request is dropped."""
        cfg = self.limits(spec)
        sent = self._fit(system, prompt, build, cfg.get("max_input_tokens"))
        if sent is None:
            errors.append(f"{spec}: prompt too large for its {cfg.get('max_input_tokens')}-token input limit")
            return None, False
        out_tokens = int(cfg.get("max_tokens", max_tokens or 8192))
        for attempt in range(4):
            try:
                text, usage = self._post(spec, system, sent, temperature, out_tokens, cfg.get("extra", {}))
                self.cooldown.pop(spec, None)
                return (text, spec, usage, sent), False
            except _RateLimited as exc:
                wait = 30.0 if exc.wait is None else exc.wait
                exhausted = re.search(r"per ?day|by ?day|daily|RPD|86400|exceeded your current quota|"
                                      r"insufficient_quota|limit: 0|free-models-per-day", str(exc), re.I)
                if exhausted or (wait > self.max_wait and not spec.startswith("bedrock:")):
                    self.dead.add(spec)
                    errors.append(f"{spec}: out of quota or rate limited ({str(exc)[:160]})")
                    self.events("llm-dropped", model=spec, reason=f"quota: {str(exc)[:160]}")
                    return None, False
                if wait > self.max_wait or attempt == 3:
                    # A paid provider's per-minute limits recover: try the model last for a while
                    # instead of dropping it for the rest of the run.
                    self.cooldown[spec] = time.time() + min(self.cooldown_sec, 300)
                    errors.append(f"{spec}: rate limited ({str(exc)[:160]})")
                    self.events("llm-cooldown", model=spec, reason=f"rate limited: {str(exc)[:120]}")
                    return None, True
                self.events("llm-wait", model=spec, seconds=wait)
                time.sleep(wait + 1)
            except _Transient as exc:
                errors.append(f"{spec}: {str(exc)[:160]}")
                if re.search(r"timed? ?out", str(exc), re.I) or attempt >= 1:
                    # Paid Bedrock models recover quickly; free endpoints stay overloaded longer.
                    pause = min(self.cooldown_sec, 300) if spec.startswith("bedrock:") else self.cooldown_sec
                    self.cooldown[spec] = time.time() + pause
                    self.events("llm-cooldown", model=spec, reason=str(exc)[:120])
                    return None, True
                time.sleep(5)
            except _TooLarge as exc:
                errors.append(f"{spec}: {str(exc)[:160]}")
                return None, False
            except _Fatal as exc:
                self.dead.add(spec)
                errors.append(f"{spec}: {str(exc)[:200]}")
                self.events("llm-dropped", model=spec, reason=str(exc)[:160])
                return None, False
        return None, True

    def _post(self, spec, system, prompt, temperature, max_tokens, extra):
        provider, model = spec.split(":", 1)
        if provider == "bedrock":
            return self._post_bedrock(model, system, prompt, temperature, max_tokens)
        base, key_env = PROVIDERS[provider]
        base = os.environ.get(f"TASKPROOF_{provider.upper()}_BASE_URL", base).rstrip("/")
        messages = ([{"role": "system", "content": system}] if system else []) + [{"role": "user", "content": prompt}]
        body = {"model": model, "messages": messages, "temperature": temperature, "max_tokens": max_tokens, **extra}
        if self.stream:
            body["stream"] = True
            body["stream_options"] = {"include_usage": True}
        headers = {"Content-Type": "application/json", "User-Agent": "taskproof/0.1"}
        if key_env:
            headers["Authorization"] = f"Bearer {os.environ[key_env]}"
        for _ in range(6):
            request = urllib.request.Request(f"{base}/chat/completions", data=json.dumps(body).encode("utf-8"),
                                             headers=headers, method="POST")
            try:
                with urllib.request.urlopen(request, timeout=self.read_timeout) as resp:
                    if body.get("stream"):
                        content, usage = self._read_stream(resp)
                    else:
                        content, usage = self._read_json(resp.read().decode("utf-8", errors="replace"))
                break
            except urllib.error.HTTPError as exc:
                detail = exc.read().decode("utf-8", errors="replace")[:1500]
                # Adjust the request when a model rejects an optional setting, instead of dropping the model.
                if exc.code == 400 and "stream_options" in detail and "stream_options" in body:
                    body.pop("stream_options")
                    continue
                if exc.code == 400 and re.search(r"\bstream", detail, re.I) and body.get("stream"):
                    body.pop("stream", None)
                    body.pop("stream_options", None)
                    continue
                if exc.code == 400 and "max_completion_tokens" in detail and "max_tokens" in body:
                    body["max_completion_tokens"] = body.pop("max_tokens")
                    continue
                if exc.code == 400 and "temperature" in detail.lower() and "temperature" in body:
                    body.pop("temperature")
                    continue
                if exc.code == 400 and "reasoning" in detail.lower() and "reasoning_effort" in body:
                    body.pop("reasoning_effort")
                    continue
                key = "max_tokens" if "max_tokens" in body else "max_completion_tokens"
                if exc.code == 400 and re.search(r"max_tokens|max_completion_tokens|maximum (number of )?(output )?tokens",
                                                 detail, re.I) and body.get(key, 0) > 2048:
                    body[key] //= 2
                    continue
                too_large = re.search(r"too large|context length|tokens_limit|maximum context|reduce the length", detail, re.I)
                if exc.code == 413 or (exc.code == 400 and too_large):
                    raise _TooLarge(f"HTTP {exc.code}: {detail[:200]}")
                if exc.code == 429:
                    raise _RateLimited(_retry_after(exc.headers, detail), detail)
                if exc.code in (408, 500, 502, 503, 504, 529):
                    raise _Transient(f"HTTP {exc.code}: {detail[:200]}")
                raise _Fatal(f"HTTP {exc.code}: {detail[:300]}")
            except (urllib.error.URLError, TimeoutError, ConnectionError, OSError) as exc:
                raise _Transient(f"network error: {exc}")
        else:
            raise _Fatal(f"the request was rejected after adjusting its settings: {sorted(body)}")
        content = strip_reasoning(content)
        finish = usage.get("finish_reason")
        if finish == "length" and estimate_tokens(content) < 0.1 * max_tokens:
            # The model spent its output budget on hidden reasoning; another model may do better.
            raise _TooLarge(f"output limit reached after {estimate_tokens(content)} visible tokens")
        if not content.strip():
            raise _Transient(f"empty reply (finish_reason={finish})")
        return content, usage

    @staticmethod
    def _read_json(raw: str) -> tuple[str, dict]:
        try:
            data = json.loads(raw)
        except json.JSONDecodeError:
            raise _Transient(f"non-JSON reply: {raw[:200]}")
        choices = data.get("choices") or []
        if not choices:
            raise _Transient(f"reply without choices: {raw[:200]}")
        content = (choices[0].get("message") or {}).get("content") or ""
        if isinstance(content, list):
            content = "".join(part.get("text", "") for part in content if isinstance(part, dict))
        usage = {k: v for k, v in (data.get("usage") or {}).items() if isinstance(v, (int, float))}
        if choices[0].get("finish_reason"):
            usage["finish_reason"] = choices[0]["finish_reason"]
        return content, usage

    def _read_stream(self, resp) -> tuple[str, dict]:
        """Server-sent events from a streaming chat completion. Each read waits at most
        read_timeout_sec; the whole reply must arrive within timeout_sec."""
        deadline = time.time() + self.timeout
        parts: list[str] = []
        usage: dict = {}
        finish = None
        for raw in resp:
            if time.time() > deadline:
                raise _Transient(f"timed out: no complete reply within {self.timeout:.0f} s")
            line = raw.decode("utf-8", errors="replace").strip()
            if not line.startswith("data:"):
                if line.startswith("{"):          # a provider that ignored "stream" and sent JSON
                    content, usage = self._read_json(line + resp.read().decode("utf-8", errors="replace"))
                    return content, usage
                continue
            data = line[5:].strip()
            if data == "[DONE]":
                break
            try:
                chunk = json.loads(data)
            except json.JSONDecodeError:
                continue
            if chunk.get("error"):
                message = json.dumps(chunk["error"])[:600]
                if re.search(r"\b429\b|rate.?limit|quota", message, re.I):
                    raise _RateLimited(_retry_after({}, message), message)
                raise _Transient(f"stream error: {message[:200]}")
            if chunk.get("usage"):
                usage.update({k: v for k, v in chunk["usage"].items() if isinstance(v, (int, float))})
            for choice in chunk.get("choices") or []:
                piece = (choice.get("delta") or {}).get("content")
                if isinstance(piece, str):
                    parts.append(piece)
                elif isinstance(piece, list):
                    parts += [p.get("text", "") for p in piece if isinstance(p, dict)]
                if choice.get("finish_reason"):
                    finish = choice["finish_reason"]
        if finish:
            usage["finish_reason"] = finish
        return "".join(parts), usage

    # -- Amazon Bedrock ---------------------------------------------------
    @staticmethod
    def bedrock_region() -> str:
        return os.environ.get("AWS_REGION") or os.environ.get("AWS_DEFAULT_REGION") or "us-east-1"

    def _bedrock_request(self, method: str, url: str, body: dict | None = None) -> dict:
        headers = {"Authorization": f"Bearer {os.environ['AWS_BEARER_TOKEN_BEDROCK']}",
                   "Content-Type": "application/json", "Accept": "application/json"}
        data = json.dumps(body).encode("utf-8") if body is not None else None
        request = urllib.request.Request(url, data=data, headers=headers, method=method)
        with urllib.request.urlopen(request, timeout=self.timeout) as resp:
            return json.loads(resp.read().decode("utf-8", errors="replace"))

    def _post_bedrock(self, model, system, prompt, temperature, max_tokens):
        """One Converse call: POST /model/{modelId}/converse with a bearer token."""
        region = self.bedrock_region()
        url = f"https://bedrock-runtime.{region}.amazonaws.com/model/{urllib.parse.quote(model, safe='')}/converse"
        config = {"maxTokens": int(max_tokens)}
        if model not in self.no_temperature:
            config["temperature"] = temperature
        body = {"messages": [{"role": "user", "content": [{"text": prompt}]}], "inferenceConfig": config}
        if system:
            body["system"] = [{"text": system}]
        for _ in range(4):
            try:
                data = self._bedrock_request("POST", url, body)
                break
            except urllib.error.HTTPError as exc:
                detail = exc.read().decode("utf-8", errors="replace")[:1500]
                if exc.code == 400 and "temperature" in detail.lower() and "temperature" in body["inferenceConfig"]:
                    body["inferenceConfig"].pop("temperature")   # some models (Kimi K3) do not accept it
                    self.no_temperature.add(model)
                    continue
                if exc.code == 400 and re.search(r"max(imum)?[ _]?tokens|maxTokens", detail, re.I) \
                        and body["inferenceConfig"]["maxTokens"] > 2048:
                    body["inferenceConfig"]["maxTokens"] //= 2   # the model allows fewer output tokens
                    continue
                if exc.code == 400 and re.search(r"too long|too large|context|input length", detail, re.I):
                    raise _TooLarge(f"HTTP 400: {detail[:200]}")
                if exc.code == 429:
                    raise _RateLimited(_retry_after(exc.headers, detail), detail)
                if exc.code in (408, 500, 502, 503, 504):
                    raise _Transient(f"HTTP {exc.code}: {detail[:200]}")
                raise _Fatal(f"HTTP {exc.code}: {detail[:300]}")
            except (urllib.error.URLError, TimeoutError, ConnectionError, OSError) as exc:
                raise _Transient(f"network error: {exc}")
            except json.JSONDecodeError as exc:
                raise _Transient(f"non-JSON reply: {exc}")
        else:
            raise _Fatal("the model rejected every output-token limit")
        blocks = ((data.get("output") or {}).get("message") or {}).get("content") or []
        # Reasoning arrives in separate reasoningContent blocks (not text), or inline as <think> sections.
        text = "".join(b.get("text", "") for b in blocks if isinstance(b, dict))
        reasoned = any(isinstance(b, dict) and "reasoningContent" in b for b in blocks)
        if re.search(r"<think", text, re.I):
            text, reasoned = strip_reasoning(text), True
        stop = data.get("stopReason")
        if stop == "max_tokens" and reasoned \
                and estimate_tokens(text) < 0.1 * int(body["inferenceConfig"]["maxTokens"]):
            # The model spent its output budget on reasoning; another model may do better.
            raise _TooLarge(f"output limit reached after {estimate_tokens(text)} visible tokens")
        if not text.strip():
            raise _Transient(f"empty reply (stopReason={stop})")
        raw = data.get("usage") or {}
        usage = {"prompt_tokens": raw.get("inputTokens", 0), "completion_tokens": raw.get("outputTokens", 0)}
        if stop:
            usage["finish_reason"] = "length" if stop == "max_tokens" else stop
        return text, usage

    def _bedrock_catalog(self) -> list[dict]:
        """On-demand text models and inference profiles that this key can see in the region."""
        base = f"https://bedrock.{self.bedrock_region()}.amazonaws.com"
        out = []
        data = self._bedrock_request("GET", f"{base}/foundation-models?byOutputModality=TEXT")
        for m in data.get("modelSummaries", []):
            if "ON_DEMAND" in (m.get("inferenceTypesSupported") or []):
                out.append({"id": m["modelId"], "tier": "on-demand", "output": ["text"]})
        token = None
        for _ in range(20):
            query = "maxResults=1000" + (f"&nextToken={urllib.parse.quote(token, safe='')}" if token else "")
            data = self._bedrock_request("GET", f"{base}/inference-profiles?{query}")
            out += [{"id": p["inferenceProfileId"], "tier": "inference-profile", "output": None}
                    for p in data.get("inferenceProfileSummaries", []) if p.get("inferenceProfileId")]
            token = data.get("nextToken")
            if not token:
                break
        return out

    # -- model discovery ------------------------------------------------
    def catalog(self, provider: str) -> list[dict]:
        """Models a provider lists for this key: [{'id': ..., 'tier': ...}]."""
        if provider == "bedrock":
            return self._bedrock_catalog()
        base, key_env = PROVIDERS[provider]
        url = f"{base}/models"
        headers = {"Accept": "application/json", "User-Agent": "taskproof/0.1"}
        if key_env:
            headers["Authorization"] = f"Bearer {os.environ[key_env]}"
        with urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=60) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        items = data if isinstance(data, list) else data.get("data", data.get("models", []))
        out = []
        for item in items if isinstance(items, list) else []:
            if isinstance(item, dict) and item.get("id"):
                out.append({"id": str(item["id"]).removeprefix("models/"), "tier": item.get("rate_limit_tier"),
                            "output": item.get("supported_output_modalities")})
        return out

    def list_models(self, provider: str) -> list[str]:
        return sorted(item["id"] for item in self.catalog(provider))

    def discover(self, fill: int = 2) -> dict:
        """Drop configured models that their provider does not list for this key.

        Gemini model names change often, so a role whose configured Gemini models are all
        gone gets the newest Flash models from Gemini's own list. A role configured without
        Gemini models is left as it is."""
        if self.scripted is not None or self.mode == "replay":
            return {}
        configured = {role: list(chain) for role, chain in self.roles.items()}
        listed: dict[str, list[dict] | None] = {}
        for spec in sorted({s for chain in self.roles.values() for s in chain}):
            provider = spec.split(":", 1)[0]
            if provider in listed or provider == "ollama" or not self.has_key(spec):
                continue
            try:
                listed[provider] = self.catalog(provider)
            except Exception as exc:  # an unlisted provider keeps its configured models
                listed[provider] = None
                self.events("models-unlisted", provider=provider, error=str(exc)[:200])
        removed: set[str] = set()
        for role, chain in self.roles.items():
            keep = []
            for spec in chain:
                provider, model = spec.split(":", 1)
                ids = listed.get(provider)
                if ids is None or provider not in listed or any(m["id"] == model for m in ids):
                    keep.append(spec)
                else:
                    removed.add(spec)
            self.roles[role] = keep
        flash = sorted((m["id"] for m in listed.get("gemini") or []
                        if re.fullmatch(r"gemini-\d+(\.\d+)?-flash(-lite)?", m["id"])),
                       key=lambda i: (tuple(int(p) for p in re.findall(r"\d+", i)), "lite" not in i), reverse=True)
        added: dict[str, list[str]] = {}
        if flash:
            for role, chain in self.roles.items():
                wanted_gemini = any(s.startswith("gemini:") for s in configured[role])
                if wanted_gemini and not any(s.startswith("gemini:") for s in chain):
                    picks = [f"gemini:{m}" for m in flash[:fill]]
                    self.roles[role] = chain + picks
                    added[role] = picks
        result = {"listed": {p: len(v) if v is not None else None for p, v in listed.items()},
                  "removed": sorted(removed), "added": added, "chains": self.describe()}
        self.events("models", removed=len(removed), added=sum(len(v) for v in added.values()))
        return result


def strip_reasoning(text: str) -> str:
    """Remove <think>...</think> sections that some reasoning models put in the answer
    (an unclosed one at the start means the whole reply so far was reasoning)."""
    text = re.sub(r"<think(?:ing)?>.*?</think(?:ing)?>", "", text, flags=re.S | re.I)
    if re.match(r"\s*<think(?:ing)?>", text, re.I):
        return ""
    return text.strip() + "\n" if text.strip() else ""


def extract_json(text: str):
    """First JSON object or array in a reply, preferring fenced ```json blocks."""
    decoder = json.JSONDecoder()
    fenced = re.findall(r"```(?:json)?\s*\n(.*?)```", text, re.S)
    for chunk in fenced + [text]:
        for match in re.finditer(r"[\{\[]", chunk):
            try:
                obj, _ = decoder.raw_decode(chunk[match.start():])
                return obj
            except json.JSONDecodeError:
                continue
    raise ValueError(f"no JSON found in reply: {text[:300]!r}")


def extract_code(text: str, lang: str = "python") -> str:
    """Largest fenced code block (any language tag), or the whole reply if there is none.

    A reply cut off by the output limit has an opening fence and no closing one; the
    text after the opening fence is used, and callers trim the incomplete tail."""
    blocks = re.findall(r"```[a-zA-Z0-9_+-]*[ \t]*\n(.*?)```", text, re.S)
    if text.count("```") % 2 == 1:  # the last fence opens a block that never closes
        rest = text[text.rfind("```") + 3:]
        newline = rest.find("\n")
        if newline >= 0 and rest[newline + 1:].strip():
            blocks.append(rest[newline + 1:])
    if not blocks:
        return text.strip() + "\n"
    return max(blocks, key=len).rstrip() + "\n"
