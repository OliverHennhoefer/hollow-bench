#!/usr/bin/env python3
"""Label every 10-round interval of every run (writes quality.json per run)."""
import argparse, asyncio
from pathlib import Path
from hollowbench import metrics
from hollowbench.config import api_key, load_config
from hollowbench.llm import make_backend
from hollowbench.quality import judge_run


async def main(a):
    cfg = load_config(a.config)
    metrics.configure(cfg)
    spec = cfg["judge_models"]["quality_judge"]
    be = make_backend(spec, api_key(cfg, "judge_models"), asyncio.Semaphore(16))
    runs = sorted(Path(a.results or cfg["experiment"]["output_dir"], "runs").glob("*/seed*"))
    if a.complete_only:  # judge only finished runs that have no quality.json yet
        import json
        R = cfg["experiment"]["rounds"]
        runs = [r for r in runs if not (r / "quality.json").exists()
                and json.loads((r / "state.json").read_text())["round"] >= R]
    res = await asyncio.gather(*(judge_run(r, be, spec, max_words=cfg["scoring"].get("health_check_max_words", 3000),
                                            mode=cfg["protocol"].get("mode", "paper")) for r in runs))
    for r, q in zip(runs, res):
        print(r.parent.name, r.name, "broken:", "".join("x" if i["broken"] else "." for i in q),
              " repetition:", "".join("r" if i["repetition_loop"] else "." for i in q))

if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--config", default="config.yaml")
    p.add_argument("--results")
    p.add_argument("--complete-only", action="store_true")
    asyncio.run(main(p.parse_args()))
