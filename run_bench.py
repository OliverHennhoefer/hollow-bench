#!/usr/bin/env python3
"""Run HollowBench simulations as configured in config.yaml.

  python run_bench.py                         # all variants x all seeds
  python run_bench.py --variants haiku-5.5-low --seeds 0 --rounds 20
  python run_bench.py --mock --rounds 30      # offline test, no API calls

Runs are resumable: re-running continues each run from its last completed round.
"""
import argparse
import asyncio
import json
import os
import time
from pathlib import Path

from hollowbench.config import api_key, load_config, variants
from hollowbench.llm import MockBackend, make_backend
from hollowbench.sim import Simulation


async def main(a):
    cfg = load_config(a.config)
    ex = cfg["experiment"]
    if a.rounds:
        ex["rounds"] = a.rounds
    seeds = a.seeds if a.seeds is not None else ex["seeds"]
    out = Path(a.out or ex["output_dir"])
    sem = asyncio.Semaphore(ex.get("max_concurrency", 32))
    vs = [v for v in variants(cfg) if not a.variants or v["id"] in a.variants]
    referee_spec = cfg["judge_models"]["referee"]
    open_mode = cfg["protocol"].get("mode", "paper") in ("open_conversation", "open_discussion")
    if not a.mock:
        tk, jk = api_key(cfg, "test_models"), api_key(cfg, "judge_models")
        # an openai_compatible variant may name its own key env var; a local server needs none
        need_tk = any(v.get("provider", "anthropic") == "anthropic" for v in vs)
        early = bool(cfg["protocol"].get("early_stop"))
        need_jk = not open_mode or early  # referee (paper protocol) or live judge (early stopping)
        if (need_tk and not tk) or (need_jk and not jk):
            raise SystemExit("Missing API key: set the env vars named in config.yaml "
                             f"({cfg['test_models']['api_key_env']}, {cfg['judge_models']['api_key_env']}) or put them in .env")
    sims = []
    for v in vs:
        for seed in seeds:
            if a.mock:
                be = rb = jb = MockBackend(seed, collapse=0.05)
            else:
                vk = os.environ.get(v["api_key_env"]) if v.get("api_key_env") else tk
                be = make_backend(v, vk, sem)
                rb = None if open_mode else make_backend(referee_spec, jk, sem)
                jb = make_backend(cfg["judge_models"]["quality_judge"], jk, sem) if cfg["protocol"].get("early_stop") else None
            d = out / "runs" / v["id"] / f"seed{seed}"
            sims.append((v["id"], seed, Simulation(cfg, v, be, referee_spec, rb, d, seed, judge_backend=jb)))
    t0 = time.time()

    def progress(_):
        st = {f"{k}/seed{s}": sim.summary() for k, s, sim in sims}
        st["_elapsed_min"] = round((time.time() - t0) / 60, 1)
        st["_total_cost_usd"] = round(sum(v["cost_usd"] for k, v in st.items() if not k.startswith("_")), 3)
        (out / "progress.json").write_text(json.dumps(st, indent=1))
        budget = ex.get("budget_usd")
        if budget and st["_total_cost_usd"] >= budget:
            raise SystemExit(f"budget_usd {budget} reached ({st['_total_cost_usd']:.2f}); stopping (resumable)")

    res = await asyncio.gather(*(sim.run(progress) for _, _, sim in sims), return_exceptions=True)
    for (k, s, _), r in zip(sims, res):
        print(k, s, r if not isinstance(r, Exception) else f"FAILED: {r!r}")
    progress(None)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--config", default="config.yaml")
    p.add_argument("--variants", nargs="*")
    p.add_argument("--seeds", nargs="*", type=int)
    p.add_argument("--rounds", type=int)
    p.add_argument("--out")
    p.add_argument("--mock", action="store_true")
    asyncio.run(main(p.parse_args()))
