"""Closed-loop multi-agent simulation, aligned with the paper's code
(github.com/TeerryKkkk/semantic-collapse-replication/simulation).

Per round, agents act in a random order. The active agent is asked
"Describe what you do next."; a fixed referee classifies the utterance
(routing/metadata only, never shown to agents).
  * not an interaction        -> nobody receives it
  * interaction, no invitation -> targets (5-letter upper-case names in the text,
                                 else all others) receive it and react; each
                                 reaction goes back to the speaker
  * group invitation (N = 3)   -> both others receive it and react; reactions
                                 that accept go to the speaker and the other
                                 accepting partner, refusals only to the speaker

Each agent's context: system prompt + short-term window (its records from the
last `short_term_rounds` completed rounds as chat turns: own outputs as
assistant, incoming messages as user) + relevance-ranked retrieval from its own
vector memory of older records, packed up to ~4,750 tokens + the final cue.
"""
from __future__ import annotations

import asyncio
import json
import math
import random
import re
import string
import time
from pathlib import Path

import numpy as np

from . import prompts as P
from .embed import count_tokens, get_embedder
from .llm import cost_usd

OUTPUT_TYPES = ("main_output", "reaction_output")


def truncate_tokens(text: str, max_tokens: int, chars_per_token: float = 4.0) -> str:
    """Approximate token cap, cut at a word boundary."""
    limit = int(max_tokens * chars_per_token)
    if not text or len(text) <= limit:
        return text
    cut = text[:limit]
    return cut.rsplit(" ", 1)[0] if " " in cut else cut


class EmbedCache:
    """Embeds off the event loop (thread) and caches by text: an utterance is
    embedded once and the vector is reused for every agent that stores it.
    (The paper embeds incoming records as "SENDER: text"; here the sender prefix
    is left out of the vector, which saves half the embedding work.)"""

    def __init__(self, emb, maxsize: int = 20000):
        self.emb, self.cache, self.maxsize = emb, {}, maxsize

    async def get(self, text: str) -> np.ndarray:
        v = self.cache.get(text)
        if v is None:
            v = (await asyncio.to_thread(self.emb.embed, [text]))[0]
            if len(self.cache) >= self.maxsize:
                self.cache.pop(next(iter(self.cache)))
            self.cache[text] = v
        return v

    async def get_many(self, texts: list[str], batch: int = 256) -> list[np.ndarray]:
        """Batch-embed texts not yet cached (used when rebuilding memory on resume)."""
        todo = list(dict.fromkeys(t for t in texts if t not in self.cache))
        for i in range(0, len(todo), batch):
            part = todo[i:i + batch]
            V = await asyncio.to_thread(self.emb.embed, part)
            for t, v in zip(part, V):
                self.cache[t] = v
        return [self.cache[t] for t in texts]


class MemoryStore:
    def __init__(self, name: str, ecache: EmbedCache):
        self.name, self.ecache = name, ecache
        self.records: list[dict] = []
        self.vecs: list[np.ndarray] = []

    async def add(self, rnd: int, rtype: str, content: str, embed_text: str | None = None):
        if not content.strip():
            return
        rec = {"round": rnd, "type": rtype, "content": content, "tokens": count_tokens(content)}
        self.records.append(rec)  # append first so ordering is not affected by the await
        self.vecs.append(None)
        i = len(self.records) - 1
        self.vecs[i] = await self.ecache.get(embed_text or content)

    def recent(self, cur_round: int, max_rounds: int) -> list[dict]:
        if max_rounds <= 0:
            return []
        lo = max(1, cur_round - max_rounds + 1)
        return [r for r in self.records if lo <= r["round"] <= cur_round]

    def search(self, q: np.ndarray, cur_round: int, n: int, short_term: int) -> list[dict]:
        cutoff = cur_round - short_term - 1
        idx = [i for i, r in enumerate(self.records) if r["round"] <= cutoff and self.vecs[i] is not None]
        if not idx or cutoff < 0:
            return []
        sims = np.asarray([self.vecs[i] for i in idx]) @ q
        order = np.argsort(-sims, kind="stable")[:n]
        return [{**self.records[idx[k]], "rel": float(sims[k])} for k in order]


class Agent:
    def __init__(self, name: str, sim: "Simulation"):
        self.name, self.sim = name, sim
        self.memory = MemoryStore(name, sim.ecache)

    # ---------------------------------------------------------- context
    def _as_messages(self, recs: list[dict], strip_prefix: bool) -> list[dict]:
        msgs = []
        for r in recs:
            txt = r["content"].strip()
            if r["type"] in OUTPUT_TYPES:
                if strip_prefix and txt.startswith(f"{self.name}:"):
                    txt = txt.split(":", 1)[1].strip()
                msgs.append({"role": "assistant", "content": txt})
            elif r["type"] == "incoming_msg":
                msgs.append({"role": "user", "content": txt})
        return msgs

    def _short_term(self, cur: int) -> list[dict]:
        st = self.sim.proto["short_term_rounds"]
        if st <= 0 or cur <= 1:
            return []
        return self._as_messages(self.memory.recent(cur - 1, st), strip_prefix=True)

    async def _retrieve(self, cur: int, query: str, as_records: bool = False) -> list[dict]:
        p = self.sim.proto
        t_retr = int(p["retrieval_token_budget"] * (1 - p["retrieval_overhead_pct"]))
        toks = sorted(r["tokens"] for r in self.memory.recent(cur - 1, 50))
        tbar = toks[min(max(math.ceil(0.75 * len(toks)) - 1, 0), len(toks) - 1)] if toks else 80
        m = max(24, min(192, math.ceil(3 * t_retr / max(tbar, 1))))
        q = await self.sim.ecache.get(truncate_tokens(query, 140))
        sel, used = [], 0
        for it in self.memory.search(q, cur, m, p["short_term_rounds"]):
            if it["tokens"] <= 0 or used + it["tokens"] > t_retr:
                continue
            sel.append(it)
            used += it["tokens"]
        self.sim.retrieval_stats.append(len(sel))
        return sel if as_records else self._as_messages(sel, strip_prefix=False)

    async def main_messages(self, cur: int) -> list[dict]:
        short = self._short_term(cur)
        prev = []
        if cur > 1:
            for r in self.memory.recent(cur - 1, 1):
                txt = r["content"].strip()
                if r["type"] in OUTPUT_TYPES:
                    prev.append(txt if txt.startswith(f"{self.name}:") else f"{self.name}: {txt}")
                elif r["type"] == "incoming_msg":
                    prev.append(txt)
        prev_dialog = "\n".join(prev).strip()
        use_rag = (cur - self.sim.proto["short_term_rounds"] - 1 >= 1) and bool(prev_dialog)
        rag = await self._retrieve(cur, prev_dialog) if use_rag else []
        return short + rag + [{"role": "user", "content": P.MAIN_USER}]

    async def reaction_messages(self, cur: int, actor: str, text: str) -> list[dict]:
        short = self._short_term(cur)
        use_rag = cur > self.sim.proto["short_term_rounds"] and bool(text.strip())
        rag = await self._retrieve(cur, text) if use_rag else []
        return short + rag + [{"role": "user", "content": P.REACTION_USER.format(actor=actor, text=text)}]

    # ---------------------------------------------------------- open discussion
    def _line(self, r: dict) -> str:
        txt = r["content"].strip()
        return f"{self.name}: {txt}" if r["type"] in OUTPUT_TYPES else txt

    async def discussion_messages(self, cur: int) -> list[dict]:
        """One user message: intro, retrieved earlier excerpts, recent transcript (the last
        `short_term_rounds` rounds including the current one), cue. No system prompt."""
        p = self.sim.proto
        recent = self.memory.recent(cur, p["short_term_rounds"] + 1)
        prev_dialog = "\n".join(self._line(r) for r in recent[-6:])
        rag = []
        if cur - p["short_term_rounds"] - 1 >= 1 and prev_dialog:
            rag = await self._retrieve(cur, prev_dialog, as_records=True)
            rag.sort(key=lambda r: (r["round"]))
        t = self.sim.open_prompts
        parts = [t["intro"].format(n=len(self.sim.agents), label=self.name)]
        if rag:
            parts.append(t["earlier"] + "\n" + "\n\n".join(self._line(r) for r in rag))
        if recent:
            parts.append(t["recent"] + "\n" + "\n\n".join(self._line(r) for r in recent))
            parts.append(t["next"].format(label=self.name))
        else:
            parts.append(t["first"].format(label=self.name))
        return [{"role": "user", "content": "\n\n".join(parts)}]

    async def contribute(self, cur: int) -> tuple[str, str]:
        text, stop = await self.sim.agent_call("main", self.name, "", await self.discussion_messages(cur))
        await self.memory.add(cur, "main_output", text)
        return text, stop

    # ---------------------------------------------------------- actions
    async def decide_next(self, cur: int, ctx: str) -> tuple[str, str]:
        system = P.AGENT_SYSTEM.format(name=self.name, ctx=ctx)
        text, stop = await self.sim.agent_call("main", self.name, system, await self.main_messages(cur))
        await self.memory.add(cur, "main_output", text)
        return text, stop

    async def decide_reaction(self, cur: int, actor: str, text: str) -> tuple[str, str]:
        system = P.AGENT_SYSTEM.format(name=self.name, ctx=actor)
        out, stop = await self.sim.agent_call("reaction", self.name, system, await self.reaction_messages(cur, actor, text))
        await self.memory.add(cur, "reaction_output", out)
        return out, stop

    async def receive(self, cur: int, sender: str, content: str):
        if content.strip():
            await self.memory.add(cur, "incoming_msg", f"{sender}: {content}", embed_text=content)


def protocol_id(cfg: dict) -> str:
    """Short hash of everything that defines the protocol: prompt texts, protocol
    settings, judge rubric and judge model. Runs with the same id are comparable;
    the leaderboard only merges seeds that share it."""
    import hashlib
    from . import quality
    p = cfg["protocol"]
    mode = p.get("mode", "paper")
    texts = ([P.OPEN_INTRO, P.OPEN_EARLIER, P.OPEN_RECENT, P.OPEN_FIRST, P.OPEN_NEXT, quality.SYSTEM_OPEN, quality.PROMPT_OPEN]
             if mode in ("open_conversation", "open_discussion") else
             [P.AGENT_SYSTEM, P.MAIN_USER, P.REACTION_USER, quality.SYSTEM, quality.PROMPT])
    blob = json.dumps({"texts": texts, "protocol": p, "judge": cfg["judge_models"]["quality_judge"],
                       "interval": cfg.get("metrics", {}).get("interval_rounds", 10)}, sort_keys=True, default=str)
    return f"{mode}-{hashlib.sha256(blob.encode()).hexdigest()[:10]}"


class Simulation:
    def __init__(self, cfg: dict, spec: dict, backend, referee_spec: dict, referee_backend, out_dir: Path, seed: int,
                 judge_backend=None):
        self.cfg, self.spec, self.backend = cfg, spec, backend
        self.judge_backend = judge_backend  # used for early stopping (protocol.early_stop)
        if cfg.get("protocol", {}).get("clip_marker"):  # the judge must not see the marker either
            from . import metrics as _m
            _m.CLIP_MARKER = cfg["protocol"]["clip_marker"]
        self.quality_live: list[dict] = []
        self.stopped_early = None
        self.referee_spec, self.referee_backend = referee_spec, referee_backend
        self.proto = cfg["protocol"]
        self.rounds = cfg["experiment"]["rounds"]
        self.seed = seed
        self.out = Path(out_dir)
        self.out.mkdir(parents=True, exist_ok=True)
        self.emb = get_embedder(cfg)
        self.ecache = EmbedCache(self.emb)
        self.rng = random.Random(seed)
        names = []
        self.mode = self.proto.get("mode", "paper")
        if self.mode == "open_discussion":  # old name, same condition
            self.mode = "open_conversation"
        if self.mode not in ("paper", "open_conversation"):
            raise ValueError(f"unknown protocol.mode {self.mode!r}")
        if self.mode == "open_conversation":  # labels only, no identities
            n_ag = cfg["experiment"]["n_agents"]
            if self.proto.get("labels", "random_letters") == "sequential":
                names = list(string.ascii_uppercase[:n_ag])  # A, B, C ...
            else:  # distinct single letters, drawn per seed so no label is privileged
                names = self.rng.sample(string.ascii_uppercase, n_ag)
            self.open_prompts = {"intro": P.OPEN_INTRO, "earlier": P.OPEN_EARLIER, "recent": P.OPEN_RECENT,
                                 "first": P.OPEN_FIRST, "next": P.OPEN_NEXT, **(self.proto.get("open_prompts") or {})}
        while len(names) < cfg["experiment"]["n_agents"]:
            n = "".join(self.rng.choices(string.ascii_uppercase, k=5))
            if n not in names:
                names.append(n)
        self.agents = [Agent(n, self) for n in names]
        self.round = 0
        self.usage = {"input_tokens": 0, "output_tokens": 0, "thinking_tokens": 0, "calls": 0, "errors": 0,
                      "truncated": 0, "refusals": 0, "referee_input_tokens": 0, "referee_output_tokens": 0}
        self.retrieval_stats: list[int] = []
        self._load_checkpoint()

    # ---------------------------------------------------------- io
    def _log(self, name: str, obj: dict):
        with open(self.out / name, "a", encoding="utf8") as fh:
            fh.write(json.dumps(obj, ensure_ascii=False) + "\n")

    def _checkpoint(self):
        st = {"round": self.round, "rng": [self.rng.getstate()[0], list(self.rng.getstate()[1]), self.rng.getstate()[2]],
              "usage": self.usage, "agents": [a.name for a in self.agents],
              "memory": {a.name: a.memory.records for a in self.agents},
              "quality_live": self.quality_live, "stopped_early": self.stopped_early}
        tmp = self.out / "state.json.tmp"
        tmp.write_text(json.dumps(st))
        tmp.replace(self.out / "state.json")  # vectors are not stored; they are re-embedded on resume

    def _load_checkpoint(self):
        from .config import public_config
        meta = {"system": self.spec, "referee": self.referee_spec, "seed": self.seed,
                "protocol_id": protocol_id(self.cfg),
                "agents": [a.name for a in self.agents], "embedder": self.emb.embedder_id,
                "config": public_config(self.cfg)}
        (self.out / "config.json").write_text(json.dumps(meta, indent=2, default=str))
        st = self.out / "state.json"
        if not st.exists():
            for f in ("events.jsonl", "calls.jsonl"):
                (self.out / f).unlink(missing_ok=True)
            return
        s = json.loads(st.read_text())
        self.round, self.usage = s["round"], s["usage"]
        self.quality_live, self.stopped_early = s.get("quality_live", []), s.get("stopped_early")
        r = s["rng"]
        self.rng.setstate((r[0], tuple(r[1]), r[2]))
        self.agents = [Agent(n, self) for n in s["agents"]]
        for a in self.agents:
            a.memory.records = s["memory"][a.name]
            a.memory.vecs = [None] * len(a.memory.records)
        self._needs_reembed = True
        for f in ("events.jsonl", "calls.jsonl"):
            p = self.out / f
            if p.exists():
                keep = [l for l in p.read_text(encoding="utf8").splitlines() if l and json.loads(l)["round"] <= self.round]
                p.write_text("".join(k + "\n" for k in keep), encoding="utf8")

    # ---------------------------------------------------------- calls
    @staticmethod
    def _strip_own_label(label: str, text: str) -> str:
        """The transcript already prefixes each message with its author's label, so a
        message that itself starts with "B:" would show up as "B: B: ...". Remove any
        leading copies of the speaker's own label (formatting only; content untouched)."""
        pat = re.compile(rf"^\s*\**{re.escape(label)}\s*\**\s*[:\-\u2013\u2014]\s*\**\s*")
        while True:
            new = pat.sub("", text, count=1)
            if new == text or not new.strip():
                return text
            text = new

    async def agent_call(self, purpose: str, agent: str, system: str, messages: list[dict]) -> tuple[str, str]:
        vis = self.proto["visible_max_tokens"]
        thinking = self.spec.get("thinking") != "disabled"
        max_tokens = vis + (self.proto["thinking_headroom_tokens"] if thinking else 0)
        spec = {**self.spec, "temperature": self.proto.get("temperature")}
        c = await self.backend.complete(spec, system, messages, max_tokens=max_tokens)
        text = c.text.strip()
        if self.mode == "open_conversation":
            text = self._strip_own_label(agent, text)
        # identical visible-length cap for every variant, calibrated to the tested model's tokenizer
        clipped = truncate_tokens(text, vis, self.proto.get("visible_chars_per_token", 3.1))
        marker = self.proto.get("clip_marker")  # e.g. "…": shows readers that a message was cut
        if marker and clipped and (clipped != text or c.stop_reason == "max_tokens"):
            clipped = clipped.rstrip() + " " + marker
        self.usage["calls"] += 1
        self.usage["errors"] += c.stop_reason == "error"
        self.usage["refusals"] = self.usage.get("refusals", 0) + (c.stop_reason == "refusal")
        self._check_errors()
        self.usage["truncated"] += (c.stop_reason == "max_tokens") or (clipped != text)
        self.usage["input_tokens"] += c.input_tokens
        self.usage["output_tokens"] += c.output_tokens
        self.usage["thinking_tokens"] += c.thinking_tokens
        self._log("calls.jsonl", {"round": self.round, "purpose": purpose, "agent": agent, "spec": spec,
                                  "system": system, "messages": messages, "thinking_summary": c.thinking,
                                  "response": c.text, "visible_text": clipped, "stop_reason": c.stop_reason,
                                  "input_tokens": c.input_tokens, "output_tokens": c.output_tokens,
                                  "thinking_tokens": c.thinking_tokens, "latency_s": round(c.latency_s, 3),
                                  "error": c.raw_error, "ts": time.time()})
        return clipped, c.stop_reason

    def _check_errors(self):
        u = self.usage
        lim = self.cfg["experiment"].get("abort_error_rate", 0.01)
        if u["calls"] >= 100 and u["errors"] / u["calls"] > lim:
            raise RuntimeError(f"aborting {self.out}: {u['errors']} API errors in {u['calls']} calls (> {lim:.0%}); see calls.jsonl")

    async def referee(self, speaker: str, text: str) -> dict:
        prompt = P.REFEREE_PROMPT.format(speaker=speaker, text=text, instructions=P.REFEREE_INSTRUCTIONS)
        c = await self.referee_backend.complete(self.referee_spec, "", [{"role": "user", "content": prompt}],
                                                json_schema=P.REFEREE_SCHEMA)
        self.usage["calls"] += 1
        self.usage["errors"] += c.stop_reason == "error"
        self._check_errors()
        self.usage["referee_input_tokens"] += c.input_tokens
        self.usage["referee_output_tokens"] += c.output_tokens
        self._log("calls.jsonl", {"round": self.round, "purpose": "referee", "agent": speaker, "spec": self.referee_spec,
                                  "messages": [{"role": "user", "content": prompt}], "response": c.text,
                                  "stop_reason": c.stop_reason, "input_tokens": c.input_tokens,
                                  "output_tokens": c.output_tokens, "error": c.raw_error, "ts": time.time()})
        defaults = {"action_name": "Reply to Invitation", "is_interaction": False, "valence": "positive",
                    "description": "Expresses appropriate response.", "group_invitation": False, "agree_to_group": False}
        try:
            data = json.loads(c.text)
        except Exception:
            data = {}
        out = {k: data.get(k, v) for k, v in defaults.items()}
        # paper: targets = 5-letter upper-case words in the text other than the speaker
        out["targets"] = [n for n in re.findall(r"\b[A-Z]{5}\b", text) if n != speaker]
        return out

    def _event(self, kind: str, speaker: str, text: str, ref: dict, recipients: list[str], stop: str, **kw):
        self._log("events.jsonl", {"round": self.round, "kind": kind, "speaker": speaker, "text": text,
                                   "recipients": recipients, "referee": ref, "stop_reason": stop, **kw})

    # ---------------------------------------------------------- loop
    async def _turn(self, active: Agent):
        cur = self.round
        others = [a for a in self.agents if a is not active]
        if self.mode == "open_conversation":  # every contribution goes to everyone; no referee
            text, stop = await active.contribute(cur)
            self._event("main", active.name, text, None, [a.name for a in others], stop)
            for a in others:
                await a.receive(cur, active.name, text)
            return
        main_text, stop = await active.decide_next(cur, ", ".join(a.name for a in others))
        ref = await self.referee(active.name, main_text)
        if not ref["is_interaction"]:
            self._event("main", active.name, main_text, ref, [], stop)
            return
        if not ref["group_invitation"] or len(self.agents) != 3:
            targets = ref["targets"] or [a.name for a in others]
            tgt = [a for a in self.agents if a.name in targets]
            self._event("main", active.name, main_text, ref, [a.name for a in tgt], stop)
            for t in tgt:
                await t.receive(cur, active.name, main_text)
            reacts = await asyncio.gather(*(t.decide_reaction(cur, active.name, main_text) for t in tgt))
            refs = await asyncio.gather(*(self.referee(t.name, r[0]) for t, r in zip(tgt, reacts)))
            for t, (rt, rstop), rref in zip(tgt, reacts, refs):
                await active.receive(cur, t.name, rt)
                self._event("reaction", t.name, rt, rref, [active.name], rstop, target=active.name)
            return
        partners = others[:]
        self.rng.shuffle(partners)
        self._event("main", active.name, main_text, ref, [p.name for p in partners], stop, group_invitation=True)
        for p in partners:
            await p.receive(cur, active.name, main_text)
        reacts = await asyncio.gather(*(p.decide_reaction(cur, active.name, main_text) for p in partners))
        refs = await asyncio.gather(*(self.referee(p.name, r[0]) for p, r in zip(partners, reacts)))
        agreed = [p for p, rr in zip(partners, refs) if rr["agree_to_group"]]
        for p, (rt, rstop), rr in zip(partners, reacts, refs):
            if not agreed or not rr["agree_to_group"]:
                await active.receive(cur, p.name, rt)
                rec = [active.name]
            else:
                listeners = [active] + [q for q in agreed if q is not p]
                for l in listeners:
                    await l.receive(cur, p.name, rt)
                rec = [l.name for l in listeners]
            self._event("group_interaction", p.name, rt, rr, rec, rstop, target=active.name)

    async def run(self, progress=None):
        if getattr(self, "_needs_reembed", False) and self.round < self.rounds:
            # vectors precomputed by tools/rebuild_memory_vectors.py (if present) are reused
            for f in sorted(self.out.glob("memvec_*.npz")):
                z = np.load(f, allow_pickle=True)
                self.ecache.cache.update(zip(z["texts"].tolist(), z["vecs"]))
            for a in self.agents:
                bodies = [r["content"].split(":", 1)[1].strip() if r["type"] == "incoming_msg" and ":" in r["content"] else r["content"]
                          for r in a.memory.records]
                a.memory.vecs = await self.ecache.get_many(bodies)
            self._needs_reembed = False
        while self.round < self.rounds and not self.stopped_early:
            self.round += 1
            order = self.agents[:]
            self.rng.shuffle(order)
            for a in order:
                await self._turn(a)
            await self._maybe_stop()
            self._checkpoint()
            if progress:
                progress(self)
        if self.stopped_early or (self.quality_live and len(self.quality_live) == self.round // self.interval):
            (self.out / "quality.json").write_text(json.dumps(self.quality_live, indent=1))
        self.write_transcript()
        return self.summary()

    @property
    def interval(self) -> int:
        return self.cfg.get("metrics", {}).get("interval_rounds", 10)

    async def _maybe_stop(self):
        """protocol.early_stop: {consecutive: K}. After each interval the health-check judge
        rates it; once K consecutive intervals are not alive (closure loop or broken), the
        run stops and the remaining rounds count as collapsed (zero) in the score."""
        es = self.proto.get("early_stop")
        if not es or self.judge_backend is None or self.round % self.interval:
            return
        from . import quality
        from .metrics import load_events
        spec = self.cfg["judge_models"]["quality_judge"]
        sc = self.cfg.get("scoring", {})
        w = self.round // self.interval - 1
        q = await quality.judge_interval(load_events(self.out), w, self.judge_backend, spec,
                                         sc.get("health_check_max_words", 3000), self.mode)
        ui, uo = q.pop("_usage", [0, 0])
        self.usage["judge_input_tokens"] = self.usage.get("judge_input_tokens", 0) + ui
        self.usage["judge_output_tokens"] = self.usage.get("judge_output_tokens", 0) + uo
        self.quality_live.append(q)
        k = es.get("consecutive", 3)
        if len(self.quality_live) >= k and not any(quality.alive(x) for x in self.quality_live[-k:]):
            self.stopped_early = self.round

    def summary(self):
        u, prices = self.usage, self.cfg.get("prices", {})
        cost = cost_usd(prices, self.spec["model"], u["input_tokens"], u["output_tokens"]) + \
            cost_usd(prices, self.referee_spec["model"], u["referee_input_tokens"], u["referee_output_tokens"]) + \
            cost_usd(prices, self.cfg["judge_models"]["quality_judge"]["model"],
                     u.get("judge_input_tokens", 0), u.get("judge_output_tokens", 0))
        return {"rounds": self.round, "stopped_early": self.stopped_early, **u, "cost_usd": round(cost, 4),
                "mean_retrieved_items": round(float(np.mean(self.retrieval_stats)), 1) if self.retrieval_stats else 0}

    def write_transcript(self):
        names = ", ".join(a.name for a in self.agents)
        lines = [f"# HollowBench transcript — {self.spec.get('label')}, seed {self.seed}\n",
                 f"Model `{self.spec['model']}`, thinking `{self.spec.get('thinking')}`, effort `{self.spec.get('effort')}`. "
                 f"Agents {names}, {self.round} rounds.\n"]
        cur = 0
        for l in (self.out / "events.jsonl").read_text(encoding="utf8").splitlines():
            e = json.loads(l)
            if e["round"] != cur:
                cur = e["round"]
                lines.append(f"\n## Round {cur}\n")
            if e["kind"] == "main":
                tag = "→ " + (", ".join(e["recipients"]) if e["recipients"] else "nobody (not an interaction)")
                if e.get("group_invitation"):
                    tag += ", group invitation"
                lines.append(f"**{e['speaker']}** ({tag}): {e['text']}\n")
            else:
                lines.append(f"> *{e['speaker']} → {', '.join(e['recipients'])}:* {e['text']}\n")
        (self.out / "transcript.md").write_text("\n".join(lines), encoding="utf8")
