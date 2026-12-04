#!/usr/bin/env python3
"""Blind sample of single messages for a human check of the per-message judge labels.

Writes judge_validation/messages.json (what the labeller sees: the message and the two
messages before it as context, no judge label, no run) and a key with the judge's labels
(keep it away from the labeller). No API calls.
"""
import argparse, json, random, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from hollowbench import metrics

p = argparse.ArgumentParser()
p.add_argument("--roots", nargs="+", default=["results_open_v2", "results_open_v5"])
p.add_argument("--per-label", default="substantive=50,closing=45,repetition=15,meta=10")
p.add_argument("--seed", type=int, default=11)
p.add_argument("--out", default="judge_validation")
p.add_argument("--key", default="judge_validation/messages_key.json")
a = p.parse_args()
metrics.CLIP_MARKER = "…"
pool = []
for root in a.roots:
    for q in sorted(Path(root, "runs").glob("*/seed*/quality.json")):
        run = q.parent
        ev = metrics.load_events(run)
        for it in json.loads(q.read_text()):
            if not it.get("labels"):
                continue
            lo, hi = it["rounds"][0], it["rounds"][-1]
            blk = [e for e in ev if lo <= e["round"] <= hi]
            for k, (e, lab) in enumerate(zip(blk, it["labels"])):
                i = ev.index(e)
                pool.append({"root": root, "run": f"{run.parent.name}/{run.name}", "round": e["round"],
                             "label": lab, "context": [f"{c['speaker']}: {c['text']}" for c in ev[max(0, i - 2):i]],
                             "text": f"{e['speaker']}: {e['text']}"})
rng = random.Random(a.seed)
want = {k: int(v) for k, v in (x.split("=") for x in a.per_label.split(","))}
pick = []
for lab, n in want.items():
    cell = [x for x in pool if x["label"] == lab]
    pick += rng.sample(cell, min(n, len(cell)))
rng.shuffle(pick)
items = [{"id": f"M{i:03d}", "context": x["context"], "text": x["text"]} for i, x in enumerate(pick, 1)]
key = [{"id": it["id"], "judge": x["label"], "root": x["root"], "run": x["run"], "round": x["round"]} for it, x in zip(items, pick)]
Path(a.out).mkdir(exist_ok=True)
(Path(a.out) / "messages.json").write_text(json.dumps(items, ensure_ascii=False))
Path(a.key).write_text(json.dumps(key, indent=1))
from collections import Counter
print(len(items), "messages;", dict(Counter(x["label"] for x in pick)), ";", sum(len(i["text"].split()) for i in items), "words")
