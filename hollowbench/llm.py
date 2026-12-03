"""Model backends. A model spec is a dict: provider, model, thinking
(adaptive|disabled), effort, max_tokens, optional temperature."""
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


def make_backend(spec: dict, api_key: str | None, semaphore: asyncio.Semaphore):
    if spec.get("provider", "anthropic") == "anthropic":
        return AnthropicBackend(api_key, semaphore=semaphore)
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
    pin, pout = prices.get(model, (0.0, 0.0))
    return input_tokens / 1e6 * pin + output_tokens / 1e6 * pout
