#!/usr/bin/env python3
"""Draw a blind, stratified sample of judged 10-round intervals for human labelling.

Writes judge_validation/items.json (what the labeller sees: excerpt only, no verdict,
no condition) and judge_validation/key.json (the judge's verdicts; do not open before
labelling). The excerpt is built exactly as the judge saw it. No API calls.
"""
import argparse, json, random, sys
sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parents[1]))
from pathlib import Path
from hollowbench import metrics
from hollowbench.quality import FLAGS

p = argparse.ArgumentParser()
p.add_argument("--roots", nargs="+", default=["results", "results_open_clip200"])
p.add_argument("--n", type=int, default=24)
p.add_argument("--seed", type=int, default=7)
p.add_argument("--max-words", type=int, default=3000)
p.add_argument("--out", default="judge_validation")
a = p.parse_args()

pool = []
for root in a.roots:
    for q in sorted(Path(root, "runs").glob("*/seed*/quality.json")):
        run = q.parent
        for it in json.loads(q.read_text()):
            pool.append({"root": root, "run": f"{run.parent.name}/{run.name}", "interval": it["interval"],
                         "judge": {f: bool(it[f]) for f in FLAGS} | {"broken": bool(it["broken"])}})
rng = random.Random(a.seed)
pick = []
# 2 x 2 strata: condition (paper / open) x judge verdict (broken / not), equal shares
for cond in (a.roots[0], a.roots[1]):
    for br in (True, False):
        cell = [x for x in pool if x["root"] == cond and x["judge"]["broken"] == br]
        pick += rng.sample(cell, min(a.n // 4, len(cell)))
rng.shuffle(pick)

items, key = [], []
for i, x in enumerate(pick, 1):
    ev = metrics.load_events(Path(x["root"], "runs", x["run"]))
    lo, hi = x["interval"] * 10 + 1, (x["interval"] + 1) * 10
    txt = "\n\n".join(f"{e['speaker']}: {e['text']}" for e in ev if lo <= e["round"] <= hi)
    w = txt.split(" ")
    if len(w) > a.max_words:
        txt = " ".join(w[: a.max_words // 2]) + "\n\n[... middle of the interval omitted, as for the judge ...]\n\n" + " ".join(w[-a.max_words // 2:])
    items.append({"id": f"I{i:02d}", "rounds": f"{lo}-{hi}", "text": txt})
    key.append({"id": f"I{i:02d}", **x})
out = Path(a.out); out.mkdir(exist_ok=True)
(out / "items.json").write_text(json.dumps(items, ensure_ascii=False))
(out / "key.json").write_text(json.dumps(key, indent=1))
print(len(items), "items,", sum(len(i["text"].split()) for i in items), "words")
