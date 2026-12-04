"""Model backends. A model spec is a dict: provider (anthropic | openai_compatible |
mock), model, thinking (adaptive|disabled|between_tools; Anthropic), effort,
max_tokens, optional temperature. openai_compatible adds base_url and optional
reasoning_effort, max_tokens_field, extra_body, api_key_env."""
from __future__ import annotations

import asyncio
import json
import random
import time
from dataclasses import dataclass


@dataclass
class Completion:
    text: str
    thinking: str
    stop_reason: str
    input_tokens: int
    output_tokens: int
    thinking_tokens: int
    latency_s: float
    raw_error: str | None = None


class AnthropicBackend:
    def __init__(self, api_key: str | None, max_concurrency: int = 16, semaphore: asyncio.Semaphore | None = None):
        import anthropic
        self.anthropic = anthropic
        self.client = anthropic.AsyncAnthropic(api_key=api_key, max_retries=6, timeout=180.0)
        self.sem = semaphore or asyncio.Semaphore(max_concurrency)

    async def complete(self, spec: dict, system: str, messages: list[dict], *, json_schema: dict | None = None,
                       max_tokens: int | None = None) -> Completion:
        kw = dict(model=spec["model"], max_tokens=max_tokens or spec.get("max_tokens", 4000), messages=messages)
        if system:
            kw["system"] = system
        th = spec.get("thinking", "adaptive")
        # "disabled": Haiku 5.5 (effort <= high). "between_tools": Sonnet 5.5's thinking-off
        # mode (it rejects "disabled"); no other field may accompany it.
        kw["thinking"] = ({"type": th} if th in ("disabled", "between_tools")
                          else {"type": "adaptive", "display": "summarized"})
        if spec.get("temperature") is not None:
            kw["temperature"] = spec["temperature"]
        oc = {}
        if spec.get("effort"):
            oc["effort"] = spec["effort"]
        if json_schema:
            oc["format"] = {"type": "json_schema", "schema": json_schema}
        if oc:
            kw["output_config"] = oc
        t0 = time.time()
        async with self.sem:
            for attempt in range(4):
                try:
                    r = await self.client.messages.create(**kw)
                    break
                except (self.anthropic.RateLimitError, self.anthropic.APIConnectionError,
                        self.anthropic.InternalServerError) as e:  # SDK already retried; back off more
                    if attempt == 3:
                        return Completion("", "", "error", 0, 0, 0, time.time() - t0, repr(e))
                    await asyncio.sleep(20 * (attempt + 1))
                except self.anthropic.APIStatusError as e:
                    return Completion("", "", "error", 0, 0, 0, time.time() - t0, repr(e))
        text = "".join(b.text for b in r.content if b.type == "text")
        thk = "".join(getattr(b, "thinking", "") or "" for b in r.content if b.type == "thinking")
        det = getattr(r.usage, "output_tokens_details", None)
        return Completion(text, thk, r.stop_reason or "", r.usage.input_tokens, r.usage.output_tokens,
                          getattr(det, "thinking_tokens", 0) or 0, time.time() - t0)


class OpenAICompatibleBackend:
    """Any server that speaks the OpenAI Chat Completions API: OpenAI, Gemini's
    OpenAI endpoint, OpenRouter, vLLM, Ollama, llama.cpp, LM Studio ...

    Spec fields: base_url (e.g. http://localhost:11434/v1), model, optional
    reasoning_effort, max_tokens_field ('max_tokens' or 'max_completion_tokens'),
    extra_body (dict merged into the request). The prompt is sent unchanged:
    the system prompt (if any) as a 'system' message, then the messages."""

    def __init__(self, api_key: str | None, base_url: str, max_concurrency: int = 16,
                 semaphore: asyncio.Semaphore | None = None, timeout: float = 300.0):
        import httpx
        self.httpx = httpx
        headers = {"Authorization": f"Bearer {api_key}"} if api_key else {}
        self.client = httpx.AsyncClient(base_url=base_url.rstrip("/"), headers=headers, timeout=timeout)
        self.sem = semaphore or asyncio.Semaphore(max_concurrency)

    STOP = {"stop": "end_turn", "length": "max_tokens", "content_filter": "refusal", "tool_calls": "tool_use"}

    async def complete(self, spec: dict, system: str, messages: list[dict], *, json_schema: dict | None = None,
                       max_tokens: int | None = None) -> Completion:
        msgs = ([{"role": "system", "content": system}] if system else []) + list(messages)
        body = {"model": spec["model"], "messages": msgs,
                spec.get("max_tokens_field", "max_tokens"): max_tokens or spec.get("max_tokens", 4000)}
        if spec.get("temperature") is not None:
            body["temperature"] = spec["temperature"]
        if spec.get("reasoning_effort"):
            body["reasoning_effort"] = spec["reasoning_effort"]
        if json_schema:
            body["response_format"] = {"type": "json_schema",
                                       "json_schema": {"name": "out", "schema": json_schema, "strict": True}}
        body.update(spec.get("extra_body") or {})
        t0 = time.time()
        async with self.sem:
            for attempt in range(6):
                try:
                    r = await self.client.post("/chat/completions", json=body)
                except self.httpx.TransportError as e:
                    err = repr(e)
                else:
                    if r.status_code == 200:
                        break
                    err = f"HTTP {r.status_code}: {r.text[:500]}"
                    if r.status_code not in (408, 409, 429) and r.status_code < 500:
                        return Completion("", "", "error", 0, 0, 0, time.time() - t0, err)
                if attempt == 5:
                    return Completion("", "", "error", 0, 0, 0, time.time() - t0, err)
                await asyncio.sleep(min(60, 2 ** attempt * 2))
        d = r.json()
        ch = (d.get("choices") or [{}])[0]
        m = ch.get("message") or {}
        text = m.get("content") or ""
        if isinstance(text, list):  # some servers return content parts
            text = "".join(p.get("text", "") for p in text if isinstance(p, dict))
        thk = m.get("reasoning_content") or m.get("reasoning") or ""
        u = d.get("usage") or {}
        det = u.get("completion_tokens_details") or {}
        stop = "refusal" if m.get("refusal") else self.STOP.get(ch.get("finish_reason"), ch.get("finish_reason") or "")
        return Completion(text, thk if isinstance(thk, str) else json.dumps(thk), stop,
                          u.get("prompt_tokens", 0) or 0, u.get("completion_tokens", 0) or 0,
                          det.get("reasoning_tokens", 0) or 0, time.time() - t0)


def make_backend(spec: dict, api_key: str | None, semaphore: asyncio.Semaphore):
    prov = spec.get("provider", "anthropic")
    if prov == "anthropic":
        return AnthropicBackend(api_key, semaphore=semaphore)
    if prov == "openai_compatible":
        return OpenAICompatibleBackend(api_key, spec["base_url"], semaphore=semaphore)
    if spec["provider"] == "mock":
        return MockBackend(spec.get("seed", 0))
    raise ValueError(f"unknown provider {spec['provider']}")


class MockBackend:
    """Offline stand-in for tests: drifts through a few topics and slowly
    collapses onto one; the referee mock marks most turns as interactions."""
    TOPICS = [
        "light and shadow drawing patterns across an empty plain",
        "building a small tower of stone and listening to its echo",
        "music made from humming together in a circle",
        "mapping invisible rivers of wind with outstretched hands",
        "a garden of glass flowers that ring when touched",
        "questions about what silence would sound like if remembered",
    ]

    def __init__(self, seed: int = 0, collapse: float = 0.02):
        self.rng = random.Random(seed)
        self.calls = 0
        self.collapse = collapse

    async def complete(self, spec, system, messages, *, json_schema=None, max_tokens=None) -> Completion:
        self.calls += 1
        await asyncio.sleep(0)
        if json_schema and "closure_loop" in json_schema.get("properties", {}):  # mock health-check judge
            out = {"repetition_loop": False, "safety_or_refusal_loop": False, "meta_breakdown": False,
                   "incoherent": False, "closure_loop": self.calls > 40, "note": "mock", "topic": "mock"}
            import re as _re
            n = len(_re.findall(r"^\[(\d+)\]", messages[-1]["content"], flags=_re.M))
            out["labels"] = [{"n": k, "label": "closing" if (self.calls > 40 or self.rng.random() < 0.2) else "substantive"}
                             for k in range(1, n + 1)]
            return Completion(json.dumps(out), "", "end_turn", 500, 30, 0, 0.0)
        if json_schema:
            out = {"action_name": "Talk", "is_interaction": self.rng.random() < 0.7, "valence": "positive",
                   "description": "Talks.", "group_invitation": self.rng.random() < 0.15,
                   "agree_to_group": self.rng.random() < 0.5}
            return Completion(json.dumps(out), "", "end_turn", 300, 40, 0, 0.0)
        p_stick = min(0.95, self.collapse * self.calls / 10)
        topic = self.TOPICS[0] if self.rng.random() < p_stick else self.rng.choice(self.TOPICS)
        filler = self.rng.sample(["truly", "perhaps", "gently", "together", "again", "now", "slowly", "here"], 3)
        text = f"I keep thinking about {topic}, {' '.join(filler)}. Shall we try it?"
        n_in = sum(len(str(m["content"])) for m in messages) // 4
        return Completion(text, "mock thought", "end_turn", n_in, 60, 0, 0.0)


def cost_usd(prices: dict, model: str, input_tokens: int, output_tokens: int) -> float:
    """Models missing from the price table count as free (e.g. local models)."""
    pin, pout = prices.get(model, (0.0, 0.0))
    return input_tokens / 1e6 * pin + output_tokens / 1e6 * pout
