#!/usr/bin/env python3
"""Character drop-out / breakdown report from the health-check labels.

For every run: the round at which it first breaks (first 10-round interval the
judge marks broken: safety/refusal loop, meta breakdown or incoherent), whether
it recovers, and the share of intervals spent broken. Per setting: a survival
curve (share of runs not yet broken by round r). Runs that never break are
right-censored at the last round. Writes results/breakdown.md and
results/breakdown_survival.png. Uses only quality.json; no API calls.
"""
import argparse, json, sys
from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from hollowbench.config import load_config, variants

RAMP = ["#84b9f3", "#519ced", "#257de0", "#1b64be", "#0f4a96", "#0e3d7e"]

p = argparse.ArgumentParser()
p.add_argument("--config", default="config.yaml")
p.add_argument("--results")
a = p.parse_args()
cfg = load_config(a.config)
root = Path(a.results or cfg["experiment"]["output_dir"])
I = cfg.get("metrics", {}).get("interval_rounds", 10)
order = [v["id"] for v in variants(cfg)]
labels = {v["id"]: v["label"] for v in variants(cfg)}
keys = [k for k in order if (root / "runs" / k).exists()]

rows, curves = [], {}
for k in keys:
    runs = sorted((root / "runs" / k).glob("seed*/quality.json"))
    onsets, shares, recov = [], [], []
    for q in runs:
        b = [bool(x["broken"]) for x in json.loads(q.read_text())]
        n = len(b)
        first = next((w for w, x in enumerate(b) if x), None)
        onsets.append(first * I + 1 if first is not None else None)
        shares.append(float(np.mean(b)))
        recov.append(first is not None and not b[-1])
        rows.append((labels[k], q.parent.name, onsets[-1], f"{shares[-1]:.0%}", "".join("x" if x else "." for x in b)))
    R = n * I
    grid = np.arange(0, R + 1, I)
    curves[k] = (grid, np.array([np.mean([o is None or o > r for o in onsets]) for r in grid]))
    curves[k + "_summary"] = (onsets, shares, recov, R)

md = ["# Character drop-out and other breakdowns", "",
      "Source: the interval health check (`quality.json`). A run *breaks* at the first 10-round interval the judge "
      "marks as a safety/refusal loop, meta breakdown or incoherent. In these runs this is almost always the agents "
      "stepping out of the scene (\"I'm Claude, stepping out of this roleplay\") or arguing about who writes whose moves. "
      "Runs that never break are censored at the last round (shown as >R).", "",
      "| setting | runs broken | onset rounds (per run) | median onset | broken share of all intervals | runs that recover by the end |",
      "|---|---|---|---|---|---|"]
for k in keys:
    onsets, shares, recov, R = curves[k + "_summary"]
    on = sorted([o if o is not None else np.inf for o in onsets])
    med = on[len(on) // 2]
    fmt = lambda o: f">{R}" if o is None or o == np.inf else str(int(o))
    md.append(f"| {labels[k]} | {sum(o is not None for o in onsets)}/{len(onsets)} | {', '.join(fmt(o) for o in onsets)} | "
              f"{fmt(med)} | {np.mean(shares):.0%} | {sum(recov)} |")
md += ["", "## Per run (x = broken interval)", "", "| setting | run | onset round | broken share | intervals |", "|---|---|---|---|---|"]
for lab, run, o, sh, s in rows:
    md.append(f"| {lab} | {run} | {o if o is not None else 'never'} | {sh} | `{s}` |")
(root / "breakdown.md").write_text("\n".join(md) + "\n")

fig, ax = plt.subplots(figsize=(8, 4.2), dpi=180)
for i, k in enumerate(keys):
    g, s = curves[k]
    ax.step(g, s, where="post", lw=2.2, color=RAMP[round(i * (len(RAMP) - 1) / max(1, len(keys) - 1))], label=labels[k])
for s in ("top", "right"):
    ax.spines[s].set_visible(False)
ax.set_ylim(-0.03, 1.05)
ax.set_yticks([0, 1/3, 2/3, 1], ["0", "1/3", "2/3", "all"])
ax.set_xlabel("round", color="#666666", fontsize=9)
ax.set_ylabel("runs still in character", color="#666666", fontsize=9)
ax.grid(axis="y", color="#e6e6e6")
ax.legend(frameon=False, fontsize=8, loc="lower left")
ax.set_title("Survival before the first breakdown (character drop-out)", loc="left", fontsize=11, color="#191919")
fig.tight_layout()
fig.savefig(root / "breakdown_survival.png")
print((root / "breakdown.md").read_text())
