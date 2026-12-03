#!/usr/bin/env python3
"""Embed the memory records of unfinished runs ahead of a resume, saving in
small batches (memvec_<k>.npz next to state.json) so the work survives
interruptions. The simulation loads these files on resume."""
import argparse, json, sys
from pathlib import Path
import numpy as np
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from hollowbench.config import load_config
from hollowbench.embed import get_embedder

p = argparse.ArgumentParser()
p.add_argument("--config", default="config.yaml")
p.add_argument("--batch", type=int, default=128)
a = p.parse_args()
cfg = load_config(a.config)
emb = get_embedder(cfg)
R = cfg["experiment"]["rounds"]
for st in sorted(Path(cfg["experiment"]["output_dir"], "runs").glob("*/seed*/state.json")):
    s = json.loads(st.read_text())
    if s["round"] >= R:
        continue
    d = st.parent
    done = set()
    for f in d.glob("memvec_*.npz"):
        done.update(np.load(f, allow_pickle=True)["texts"].tolist())
    bodies = [r["content"].split(":", 1)[1].strip() if r["type"] == "incoming_msg" and ":" in r["content"] else r["content"]
              for recs in s["memory"].values() for r in recs]
    todo = [t for t in dict.fromkeys(bodies) if t not in done]
    k = len(list(d.glob("memvec_*.npz")))
    print(d, "todo", len(todo), flush=True)
    for i in range(0, len(todo), a.batch):
        part = todo[i:i + a.batch]
        np.savez(d / f"memvec_{k:04d}.npz", texts=np.array(part, dtype=object), vecs=emb.embed(part))
        k += 1
        print(d.name, i + len(part), "/", len(todo), flush=True)
