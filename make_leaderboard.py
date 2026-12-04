#!/usr/bin/env python3
"""Compute HollowBench metrics for every system under results/runs and write
the leaderboard (PNG figures, Markdown + CSV table, full JSON)."""
import argparse
import csv
import hashlib
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

from hollowbench import metrics
from hollowbench.config import load_config, variants
from hollowbench.llm import cost_usd
from hollowbench.metrics import system_metrics

# ordinal blue ramp (dataviz reference palette, steps 250..650), in config variant order
ORDER: list[str] = []
LABELS: dict[str, str] = {}
RAMP = ["#84b9f3", "#519ced", "#257de0", "#1b64be", "#0f4a96", "#0e3d7e"]
TEXT, TEXT2, GRID = "#191919", "#666666", "#e6e6e6"


def color_for(key):
    if key not in ORDER:
        return "#9c9c9c"
    i = ORDER.index(key)
    return RAMP[round(i * (len(RAMP) - 1) / max(1, len(ORDER) - 1))] if len(ORDER) <= len(RAMP) else RAMP[min(i, len(RAMP) - 1)]


def label_for(key, runs_dir):
    if key in LABELS:
        return LABELS[key]
    cfg = next((runs_dir / key).glob("seed*/config.json"), None)
    return json.loads(cfg.read_text())["system"]["label"] if cfg else key


def style(ax):
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    for s in ("left", "bottom"):
        ax.spines[s].set_color("#bbbbbb")
    ax.tick_params(colors=TEXT2, labelsize=9)
    ax.grid(axis="y", color=GRID, linewidth=0.8)
    ax.set_axisbelow(True)


def main(a):
    cfg = load_config(a.config)
    metrics.configure(cfg)
    for v in variants(cfg):
        ORDER.append(v["id"])
        LABELS[v["id"]] = v["label"]
    INTERVAL, WEIGHTS = metrics.INTERVAL, metrics.WEIGHTS
    root = Path(a.results or cfg["experiment"]["output_dir"])
    runs_dir = root / "runs"
    keys = sorted([d.name for d in runs_dir.iterdir() if d.is_dir()],
                  key=lambda k: ORDER.index(k) if k in ORDER else 99)
    results = {}
    for k in keys:
        dirs = sorted(d for d in (runs_dir / k).glob("seed*") if (d / "events.jsonl").exists())
        # only complete seeds count (default: the configured number of rounds); partial seeds,
        # e.g. cut off by budget_usd, are skipped and listed
        need = a.min_rounds or cfg["experiment"]["rounds"]
        def done(d):  # complete = all rounds, or stopped early after a confirmed collapse
            st = json.loads((d / "state.json").read_text())
            return st["round"] >= need or bool(st.get("stopped_early"))
        partial = [d.name for d in dirs if not done(d)]
        # seeds merge only if they ran the same frozen protocol (prompts, settings, judge rubric)
        from hollowbench.sim import protocol_id
        pid = protocol_id(cfg)
        def run_pid(d):
            return json.loads((d / "config.json").read_text()).get("protocol_id")
        other = [d.name for d in dirs if run_pid(d) not in (None, pid)]
        if other:
            print(f"{k}: skipping seeds from a different protocol version than {pid}: {', '.join(other)}")
        if any(run_pid(d) is None for d in dirs):
            print(f"{k}: note: some seeds predate protocol ids; they are merged as if they used {pid}")
        partial += other
        if partial:
            print(f"{k}: skipping incomplete seeds (< {need} rounds): {', '.join(partial)}")
        dirs = [d for d in dirs if d.name not in partial]
        if not dirs:
            continue
        # cache per system, keyed by the exact seed set and file mtimes (embedding is slow on CPU)
        sig = [[str(d), (d / "events.jsonl").stat().st_mtime, (d / "quality.json").stat().st_mtime if (d / "quality.json").exists() else 0]
               for d in dirs] + [metrics.WEIGHTS, metrics.INTERVAL, metrics.HEALTH_CHECK, pid,
                                 # code version: any change to the scoring code invalidates the cache
                                 hashlib.sha256(Path(metrics.__file__).read_bytes()).hexdigest()[:12]]
        cdir = root / ".metrics_cache"
        cdir.mkdir(exist_ok=True)
        cf = cdir / f"{k}.json"
        cached = json.loads(cf.read_text()) if cf.exists() else None
        if cached and cached.get("sig") == json.loads(json.dumps(sig)):
            m = cached["m"]
        else:
            m = system_metrics(dirs)
            cf.write_text(json.dumps({"sig": sig, "m": m}, default=float))
        st = [json.loads((d / "state.json").read_text())["usage"] for d in dirs]
        sysm = json.loads((dirs[0] / "config.json").read_text())
        P = cfg.get("prices", {})
        m["cost_usd_per_run"] = float(np.mean([cost_usd(P, sysm["system"]["model"], u["input_tokens"], u["output_tokens"]) +
                                               cost_usd(P, sysm["referee"]["model"], u["referee_input_tokens"], u["referee_output_tokens"]) for u in st]))
        m["thinking_tokens_per_run"] = float(np.mean([u["thinking_tokens"] for u in st]))
        m["label"] = label_for(k, runs_dir)
        results[k] = m
        print(f"{k}: score {m['exploration_score']:.2f} ± {m['exploration_score_se']:.2f} ({m['n_runs']} runs)")
    ref = next(iter(results.values()))["reference"]
    # a system needs >= 2 complete seeds for the cross-run term and an error bar; others are shown unranked
    ranked = sorted([k for k in results if np.isfinite(results[k]["exploration_score"])], key=lambda k: -results[k]["exploration_score"])
    unranked = [k for k in results if k not in ranked]
    # provisional score for single-seed systems: same formula without the cross-run term
    # (weights renormalised over drift, Vendi and novelty); shown, but not ranked
    for k in unranked:
        m = results[k]
        w = {c: WEIGHTS[c] for c in WEIGHTS if c != "cross"}
        prov = lambda comp: 100 * sum(w[c] * comp[c] for c in w) / sum(w.values())
        m["exploration_score_provisional"] = float(prov(m["components"]))
        m["exploration_score_provisional_raw"] = float(prov(m["components_raw"]))
    allsys = ranked + unranked

    # ---------------- tables
    cols = ["rank", "system", "Exploration Score", "SE", "leave_one_run_out_min", "leave_one_run_out_max", "raw_score_no_health_check",
            "broken_interval_rate", "judge_repetition_rate", "runs", "alive_rounds_rmst", "alive_rounds_median_km",
            "collapsed_runs", "effective_topics", "effective_topics_sd", "within_drift_late", "cross_run_late", "vendi_late",
            "novelty_late", "vendi_change", "vocab_final", "vocab_expected",
            "near_dup_rate", "words_per_turn", "clip_fraction", "empty_fraction", "refusal_fraction",
            "thinking_tok_per_run", "cost_usd_per_run"]
    rows = []
    g = lambda m, key, nd=3: round(m[key][0], nd) if key in m else ""
    loo = lambda m, f: round(f(m["exploration_score_loo"]), 2) if m["exploration_score_loo"] else ""
    for i, k in enumerate(allsys, 1):
        m = results[k]
        rows.append([i if k in ranked else f"unranked ({m['n_runs']} seed)", m["label"],
                     round(m["exploration_score"], 2) if k in ranked else f"{m['exploration_score_provisional']:.2f} (provisional, no cross-run term)", round(m["exploration_score_se"], 2), loo(m, min), loo(m, max), round(m["exploration_score_raw"], 2) if k in ranked else f"{m['exploration_score_provisional_raw']:.2f} (provisional)",
                     round(m["broken_rate"][0], 3), round(m["judge_repetition_rate"][0], 3), m["n_runs"],
                     round(m["alive_rmst"], 1) if "alive_rmst" in m else "", m.get("alive_median_km", ""), m.get("collapsed_runs", ""),
                     g(m, "effective_topics", 2), round(m["effective_topics"][1], 2) if "effective_topics" in m else "",
                     round(m["drift_late"][0], 4), round(m["cross_late_raw"], 4), round(m["vendi_late"][0], 4),
                     round(m["novelty_late"][0], 4), round(m["vendi_delta"][0], 4),
                     int(m["lexical_final"][0]), int(m["lexical_expected_final"][0]), round(m["near_duplicate_rate"][0], 3),
                     round(m["mean_words_per_utterance"][0], 1), g(m, "clip_fraction"), g(m, "empty_fraction"), g(m, "refusal_fraction"),
                     int(m["thinking_tokens_per_run"]), round(m["cost_usd_per_run"], 3)])
    with open(root / "leaderboard.csv", "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(cols)
        w.writerows(rows)
    md = ["| " + " | ".join(cols) + " |", "|" + "---|" * len(cols)] + ["| " + " | ".join(map(str, r)) + " |" for r in rows]
    (root / "leaderboard.md").write_text("\n".join(md) + "\n")
    slim = {k: {kk: vv for kk, vv in v.items() if kk != "runs"} | {"runs": [{kk: vv for kk, vv in r.items() if kk != "interval_embeddings"} for r in v["runs"]]}
            for k, v in results.items()}
    (root / "metrics.json").write_text(json.dumps(slim, indent=1))

    # ---------------- robustness: does the ordering survive other weights / no health check / dropping a run?
    def order(score_of):
        return " > ".join(results[k]["label"] for k in sorted(ranked, key=lambda k: -score_of(k)))
    rob = ["# Ranking robustness", "",
           "Ordering of systems under alternative scorings (health-adjusted unless noted). "
           "If the order changes across rows, the headline ranking depends on the weighting.", "",
           "| scoring | " + " | ".join(results[k]["label"] for k in ranked) + " | ordering |",
           "|---|" + "---|" * len(ranked) + "---|"]
    for name in next(iter(results.values()))["weight_sensitivity"]:
        sc = lambda k: results[k]["weight_sensitivity"][name]
        rob.append(f"| weights: {name} | " + " | ".join(f"{sc(k):.1f}" for k in ranked) + f" | {order(sc)} |")
    sc = lambda k: results[k]["exploration_score_raw"]
    rob.append("| official weights, no health check | " + " | ".join(f"{sc(k):.1f}" for k in ranked) + f" | {order(sc)} |")
    nr = min(len(results[k]["exploration_score_loo"]) for k in ranked)
    for i in range(nr):
        sc = lambda k: results[k]["exploration_score_loo"][i]
        rob.append(f"| official, leave out seed index {i} | " + " | ".join(f"{sc(k):.1f}" for k in ranked) + f" | {order(sc)} |")
    rob += ["", "## Components (health-adjusted, ÷ Brown normalisation constant, capped at 1)", "",
            "| system | drift | cross | vendi | novelty |", "|---|---|---|---|---|"]
    for k in allsys:
        c = results[k]["components"]
        rob.append(f"| {results[k]['label']} | " + " | ".join(f"{c[x]:.3f}" for x in ("drift", "cross", "vendi", "novelty")) + " |")
    rob += ["", "## Generation statistics (test-model calls, mean over runs)", "",
            "| system | clip fraction | empty | refusal | visible words p10/p50/p90 (run 1) | stop reasons (run 1) | thinking tok/call |",
            "|---|---|---|---|---|---|---|"]
    for k in allsys:
        m, r0 = results[k], results[k]["runs"][0]
        rob.append(f"| {m['label']} | {g(m, 'clip_fraction')} | {g(m, 'empty_fraction')} | {g(m, 'refusal_fraction')} | "
                   f"{'/'.join(str(int(x)) for x in r0.get('visible_words_p10_p50_p90', []))} | {r0.get('stop_reasons', '')} | "
                   f"{g(m, 'thinking_tokens_mean', 0)} |")
    (root / "robustness.md").write_text("\n".join(rob) + "\n")

    # ---------------- figure 1: leaderboard
    fig, ax = plt.subplots(figsize=(8.5, 0.62 * len(allsys) + 1.9), dpi=180)
    y = np.arange(len(allsys))[::-1]
    for yi, k in zip(y[len(ranked):], unranked):
        m = results[k]
        v, vr = m["exploration_score_provisional"], m["exploration_score_provisional_raw"]
        ax.barh(yi, v, height=0.55, color="white", edgecolor=color_for(k), hatch="///", linewidth=1.2)
        ax.text(v + 0.4, yi + 0.12, f"{v:.1f}  provisional (n={m['n_runs']}): no cross-run term, no error bar; not ranked",
                va="center", color=TEXT2, fontsize=8)
        if vr - v > 0.05:
            ax.plot([vr], [yi], marker="|", ms=16, mew=2, color="#ec4647")
            ax.text(vr + 0.4, yi, f"raw {vr:.1f}", va="center", color=TEXT2, fontsize=8)
    for yi, k in zip(y, ranked):
        m = results[k]
        ax.barh(yi, m["exploration_score"], height=0.55, color=color_for(k), edgecolor="white", linewidth=2)
        if np.isfinite(m["exploration_score_se"]):
            ax.errorbar(m["exploration_score"], yi, xerr=m["exploration_score_se"], color=TEXT, capsize=3, lw=1)
        ax.text(m["exploration_score"] + (m["exploration_score_se"] if np.isfinite(m["exploration_score_se"]) else 0) + 0.4, yi,
                f"{m['exploration_score']:.1f}", va="center", color=TEXT, fontsize=9)
        for v in m["exploration_score_loo"]:
            ax.plot([v], [yi + 0.36], marker="o", ms=3, color=TEXT2, alpha=0.8)
        if m["exploration_score_raw"] - m["exploration_score"] > 0.05:
            ax.plot([m["exploration_score_raw"]], [yi], marker="|", ms=16, mew=2, color="#ec4647")
            ax.text(m["exploration_score_raw"] + 0.4, yi, f"raw {m['exploration_score_raw']:.1f}", va="center", color=TEXT2, fontsize=8)
    ax.set_ylim(-0.6, len(allsys) - 0.4)
    ax.set_yticks(y, [f"{i}. {results[k]['label']}  (n={results[k]['n_runs']})" for i, k in enumerate(ranked, 1)] +
                  [f"–  {results[k]['label']}  (n={results[k]['n_runs']})" for k in unranked], color=TEXT, fontsize=10)
    ax.set_xlabel("Exploration Score (0–100, higher = more sustained semantic exploration)", color=TEXT2, fontsize=9)
    ax.grid(axis="x", color=GRID)
    ax.set_axisbelow(True)
    for s in ("top", "right", "left"):
        ax.spines[s].set_visible(False)
    ax.tick_params(axis="x", colors=TEXT2)
    ax.tick_params(axis="y", length=0)
    rounds = results[ranked[0]]["runs"][0]["rounds"]
    ax.set_title(f"{cfg['experiment'].get('name', 'HollowBench')} leaderboard", loc="left", color=TEXT, fontsize=13, fontweight="bold")
    fig.text(0.01, 0.01, f"3 agents · {rounds} rounds · n = complete seeds per system · error bars: jackknife SE over runs; grey dots: score with one run left out\n"
             f"Score = 100 × ({WEIGHTS['drift']}·drift + {WEIGHTS['cross']}·cross-run + {WEIGHTS['vendi']}·Vendi + {WEIGHTS['novelty']}·novelty), "
             "each late-half value ÷ a fixed Brown-corpus normalisation constant;\nintervals an LLM judge flags as broken (safety/refusal loop, meta breakdown, incoherent) count as 0. "
             "Red tick = raw score without that health check.", color=TEXT2, fontsize=7)
    fig.tight_layout(rect=(0, 0.11, 1, 1))
    fig.savefig(root / "leaderboard.png")
    plt.close(fig)

    # ---------------- figure 2: trajectories (small multiples, one y-axis each)
    fig, axes = plt.subplots(2, 3, figsize=(15, 7.5), dpi=160)
    panels = [("D", "Within-run drift  1 − cos(e_w, e_1)"), ("cross", "Cross-run diversity  1 − cos(e_iw, e_jw)"),
              ("div", "Novelty: divergence  1 − cos(e_w, e_w−1)"),
              ("vendi", "Utterance Vendi score (÷ n)"), ("lex", "Cumulative vocabulary (lexical control)"),
              ("broken", "Share of runs judged broken per interval")]
    for ax, (key, title) in zip(axes.flat, panels):
        style(ax)
        for k in keys:
            if k not in results:
                continue
            m = results[k]
            if key == "cross":
                yv = np.array(m["cross_curve"])
                lo = hi = None
            else:
                arr = {"D": "D", "vendi": "vendi", "lex": "lexical_L", "div": "div", "broken": "healthy"}[key]
                n = min(len(r[arr]) for r in m["runs"])
                A = np.array([r[arr][:n] for r in m["runs"]], dtype=float)
                if key == "broken":
                    A = 1 - A
                yv = np.nanmean(A, 0)
                lo, hi = (None, None) if key == "broken" else (np.nanmin(A, 0), np.nanmax(A, 0))
            x = (np.arange(len(yv)) + 1) * INTERVAL
            ax.plot(x, yv, color=color_for(k), lw=2, label=m["label"])
            if lo is not None and len(m["runs"]) > 1:
                ax.fill_between(x, lo, hi, color=color_for(k), alpha=0.12, lw=0)
        if key == "lex":
            for k in keys:
                if k in results:
                    m = results[k]
                    n = min(len(r["lexical_expected"]) for r in m["runs"])
                    ev = np.mean([r["lexical_expected"][:n] for r in m["runs"]], 0)
                    ax.plot((np.arange(n) + 1) * INTERVAL, ev, color=color_for(k), lw=1, ls=":")
        ax.set_title(title, loc="left", fontsize=10, color=TEXT)
        ax.set_xlabel("round", fontsize=8, color=TEXT2)
    axes[0, 0].legend(frameon=False, fontsize=8, loc="best")
    fig.suptitle("HollowBench trajectories (mean over runs; band = min–max; dotted = unigram-reference vocabulary)",
                 x=0.01, ha="left", fontsize=11, color=TEXT)
    fig.text(0.01, 0.005, f"Embedder: {ref['embedder']}.  Normalisation constants (Brown corpus): doc distance {ref['doc_distance']:.3f}, "
             f"Vendi {ref['vendi']:.3f}.", fontsize=7, color=TEXT2)
    fig.tight_layout(rect=(0, 0.02, 1, 0.96))
    fig.savefig(root / "trajectories.png")
    plt.close(fig)
    print("wrote", root / "leaderboard.png", root / "trajectories.png", root / "leaderboard.md")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--config", default="config.yaml")
    p.add_argument("--results")
    p.add_argument("--min-rounds", type=int, default=None, help="default: experiment.rounds (only complete seeds count)")
    main(p.parse_args())
