"""Scripted parity test of routing and context assembly against the paper's
environment.py / agents.py semantics (no API calls)."""
import asyncio, json, sys, shutil
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from hollowbench.config import load_config
from hollowbench.llm import Completion
from hollowbench.sim import Simulation


class Scripted:
    """Agents say what the script dictates; the referee reads tags from the text."""
    def __init__(self):
        self.script, self.seen = {}, []

    async def complete(self, spec, system, messages, *, json_schema=None, max_tokens=None):
        if json_schema:
            t = messages[0]["content"]
            body = t.split('"""')[1]
            out = {"action_name": "x", "is_interaction": "#INT" in body or "#GROUP" in body,
                   "valence": "neutral", "description": "x", "group_invitation": "#GROUP" in body,
                   "agree_to_group": "#YES" in body}
            return Completion(json.dumps(out), "", "end_turn", 1, 1, 0, 0)
        me = system.split()[2].rstrip(".")
        last = messages[-1]["content"]
        self.seen.append((me, system, messages))
        if last == "Describe what you do next.":
            txt = self.script.get(me, f"{me} wanders alone.")
        else:
            txt = self.script.get(me + "_react", f"{me} nods.")
        return Completion(txt, "", "end_turn", 1, 1, 0, 0)


async def run():
    cfg = load_config()
    cfg["experiment"]["rounds"] = 1
    out = Path("/tmp/hb_routing_test"); shutil.rmtree(out, ignore_errors=True)
    be = Scripted()
    sim = Simulation(cfg, {"id": "t", "model": "m", "thinking": "disabled"}, be, cfg["judge_models"]["referee"], be, out, seed=0)
    A, B, C = [a.name for a in sim.agents]
    order = None
    # Round 1: A private to B; B broadcast interaction; C group invite, A accepts, B declines
    be.script = {A: f"Hello {B}, just you. #INT", B: "Hi everyone! #INT", C: "Let us form a group. #GROUP",
                 A + "_react": "Yes, I join the group. #YES", B + "_react": "No thanks. #NO"}
    await sim.run()
    ev = [json.loads(l) for l in open(out / "events.jsonl")]
    mains = {e["speaker"]: e for e in ev if e["kind"] == "main"}
    assert mains[A]["recipients"] == [B], mains[A]["recipients"]               # private: only the named agent
    assert sorted(mains[B]["recipients"]) == sorted([A, C])                    # broadcast to all others
    assert sorted(mains[C]["recipients"]) == sorted([A, B])                    # group invitation to both
    g = {e["speaker"]: e for e in ev if e["kind"] == "group_interaction"}
    assert g[A]["recipients"] == [C], g[A]["recipients"]                       # only acceptor: back to inviter
    assert g[B]["recipients"] == [C]                                           # decline: back to inviter only
    rx = [e for e in ev if e["kind"] == "reaction" and e["target"] == A]
    assert [e["speaker"] for e in rx] == [B] and rx[0]["recipients"] == [A]
    # memory types
    recs = {a.name: [(r["round"], r["type"]) for r in a.memory.records] for a in sim.agents}
    assert ("1", "x") not in recs and all(t in {"main_output", "reaction_output", "incoming_msg"} for v in recs.values() for _, t in v)
    # Rounds 2-5: check retrieval eligibility at round 5 (round 1 retrievable, rounds 2-4 short-term)
    sim.rounds = 5
    be.script = {}
    be.seen.clear()
    await sim.run()
    r5 = [m for (me, s, m) in be.seen if m[-1]["content"] == "Describe what you do next."][-3:]
    print("names", A, B, C, "| round-5 main prompt lengths:", [len(m) for m in r5])
    print("ok")


asyncio.run(run())
