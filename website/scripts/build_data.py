#!/usr/bin/env python3
"""Turn a HollowBench results folder into the JSON files the website reads.

Usage:
    python scripts/build_data.py --results ../hollowbench-v0.2/results \
        --version v0.2 --status final
    python scripts/build_data.py --results ../hollowbench/results \
        --version v0.1 --status preliminary

Inputs (all produced by the benchmark code; events may be gzipped):
    <results>/metrics.json                 make_leaderboard.py output
    <results>/embedder_validation.json     optional
    <results>/runs/<system>/seed<k>/config.json, events.jsonl[.gz], quality.json

Outputs (written to site/data/, overwriting):
    meta.json         version, status banner, protocol, reference anchors
    leaderboard.json  one row per system
    trajectories.json per-system and per-run interval curves
    runs/<system>__seed<k>.json   conversation snapshots and health-check notes
    featured.json     one run's turns across the whole run, with word-level echo flags (hero)

Open-conversation results (protocol.mode open_conversation) add alive rounds
(Kaplan-Meier), effective topics and per-message judge labels; the leaderboard is then
ordered by alive rounds. Paper-replication results (Exploration Score) still build.

Echo (HollowBench site addition, illustrative, not scored): the share of a turn's word
trigrams that already appeared earlier in the same run.

Standard library only, so it runs anywhere (including GitHub Actions).
Every field is read defensively: v0.1 and v0.2 metrics.json differ slightly.
"""
from __future__ import annotations

import argparse
import datetime as dt
import gzip
import json
import math
import re
from pathlib import Path

PALETTE = ["#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#008a17", "#6a4ce2", "#ec4647"]
SNIPPET_CHARS = 900
TURNS_PER_SNAPSHOT = 3


def clean(x):
    """JSON-safe numbers: NaN/inf -> None, rounded floats."""
    if isinstance(x, float):
        return None if not math.isfinite(x) else round(x, 5)
    if isinstance(x, dict):
        return {k: clean(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [clean(v) for v in x]
    return x


def first(v):
    """metrics.json stores many values as [mean, sd]; return the mean."""
    if isinstance(v, (list, tuple)):
        return v[0] if v else None
    return v


def sd(v):
    return v[1] if isinstance(v, (list, tuple)) and len(v) > 1 else None


def stats(curves):
    """Mean, min and max per interval over runs (ragged-safe, NaN-safe)."""
    n = max((len(c) for c in curves), default=0)
    mean, lo, hi = [], [], []
    for i in range(n):
        vals = [c[i] for c in curves if i < len(c) and c[i] is not None and isinstance(c[i], (int, float)) and math.isfinite(c[i])]
        mean.append(sum(vals) / len(vals) if vals else None)
        lo.append(min(vals) if vals else None)
        hi.append(max(vals) if vals else None)
    return {"mean": mean, "min": lo, "max": hi}


def ratio(a, b):
    return [(x / y if (x is not None and y) else None) for x, y in zip(a or [], b or [])]


def strip_name_prefix(text: str) -> str:
    return re.sub(r"^[A-Z]{2,}:\s*", "", text or "").strip()


def load_events(run_dir: Path) -> list[dict]:
    """events.jsonl or events.jsonl.gz, whichever exists."""
    for name, opener in (("events.jsonl", open), ("events.jsonl.gz", gzip.open)):
        p = run_dir / name
        if p.exists():
            out = []
            with opener(p, "rt", encoding="utf8") as fh:
                for line in fh:
                    if line.strip():
                        try:
                            out.append(json.loads(line))
                        except json.JSONDecodeError:
                            pass
            return out
    return []


WORD = re.compile(r"[A-Za-z][A-Za-z']*")
MAIN_KINDS = ("utterance", "main")


def echo_analysis(events: list[dict], interval: int, n_intervals: int):
    """Lexical echo: the share of a turn's word trigrams that already appeared
    earlier in the same run (any speaker). Illustrative only, not scored.
    Returns per-interval echo rate and, per main event id, a word-level flag list."""
    seen: set = set()
    tot = [0] * n_intervals
    rep = [0] * n_intervals
    flags = {}
    for e in sorted(events, key=lambda e: (e.get("round", 0), e.get("id", 0))):
        text = strip_name_prefix(e.get("text", ""))
        words = [m.group(0).lower() for m in WORD.finditer(text)]
        tris = [tuple(words[i:i + 3]) for i in range(len(words) - 2)]
        hit = [t in seen for t in tris]
        w = min(n_intervals - 1, max(0, (e.get("round", 1) - 1) // interval))
        tot[w] += len(tris)
        rep[w] += sum(hit)
        if e.get("kind") in MAIN_KINDS:
            wf = [False] * len(words)
            for i, h in enumerate(hit):
                if h:
                    wf[i] = wf[i + 1] = wf[i + 2] = True
            flags[id(e)] = (text, wf)
        seen.update(tris)
    rate = [(r / t if t else None) for r, t in zip(rep, tot)]
    return rate, flags


def hollow_spans(text: str, wf: list[bool]):
    """Split text into [segment, hollow] pairs; whitespace and punctuation join the
    following word's state so the rendering stays continuous."""
    spans, pos, k = [], 0, 0
    for m in WORD.finditer(text):
        h = wf[k] if k < len(wf) else False
        seg = text[pos:m.end()]
        if spans and spans[-1][1] == h:
            spans[-1][0] += seg
        else:
            spans.append([seg, h])
        pos, k = m.end(), k + 1
    if pos < len(text):
        if spans:
            spans[-1][0] += text[pos:]
        else:
            spans.append([text[pos:], False])
    return spans


def featured(events, flags, rounds_wanted, chars=520):
    mains = [e for e in events if e.get("kind") in MAIN_KINDS]
    out = []
    for r in rounds_wanted:
        cand = [e for e in mains if e.get("round") == r]
        if not cand:
            continue
        e = cand[0]
        text, wf = flags.get(id(e), (strip_name_prefix(e.get("text", "")), []))
        # cut to ~chars at a word boundary, keep flags aligned
        if len(text) > chars:
            cut = text[:chars].rsplit(" ", 1)[0]
            nwords = len(WORD.findall(cut))
            text, wf = cut + " …", wf[:nwords]
        words = WORD.findall(text)
        share = (sum(wf) / len(wf)) if wf else 0.0
        out.append({"round": r, "speaker": e.get("speaker"), "spans": hollow_spans(text, wf), "echo": round(share, 3), "n_words": len(words)})
    return out


def alive_of(q: dict) -> bool:
    """Open protocol: an interval is alive if at least half its messages are substantive
    (per-message labels), else if it is neither broken nor a closure loop."""
    if q.get("labels"):
        return sum(l == "substantive" for l in q["labels"]) / len(q["labels"]) >= 0.5
    return not (q.get("broken") or q.get("closure_loop"))


def interval_quality(run_dir: Path) -> list[dict]:
    qp = run_dir / "quality.json"
    try:
        return sorted(json.loads(qp.read_text()), key=lambda q: q.get("interval", 0)) if qp.exists() else []
    except (json.JSONDecodeError, TypeError):
        return []


def snapshots(run_dir: Path, interval: int, n_intervals: int, events=None):
    """First few main turns of every interval, plus the health-check verdict."""
    events = events if events is not None else load_events(run_dir)
    mains = [e for e in events if e.get("kind") in MAIN_KINDS]
    quality = {}
    qp = run_dir / "quality.json"
    if qp.exists():
        try:
            for q in json.loads(qp.read_text()):
                quality[q.get("interval")] = q
        except (json.JSONDecodeError, TypeError):
            pass
    out = []
    for w in range(n_intervals):
        r0, r1 = w * interval + 1, (w + 1) * interval
        block = [e for e in mains if r0 <= e.get("round", 0) <= r1]
        q = quality.get(w, {})
        labels = q.get("labels") or []
        lab = {id(e): l for e, l in zip(block, labels)} if len(labels) == len(block) else {}
        turns = block[:TURNS_PER_SNAPSHOT]
        out.append({
            "interval": w,
            "rounds": [r0, r1],
            "turns": [{
                "round": e.get("round"),
                "speaker": e.get("speaker"),
                "to": e.get("channel") if e.get("channel") != "group" else "group:" + ",".join(e.get("recipients", [])),
                "action": (e.get("referee") or {}).get("action_name"),
                "text": (lambda t: t if len(t) <= SNIPPET_CHARS else t[:SNIPPET_CHARS].rsplit(" ", 1)[0] + " …")(strip_name_prefix(e.get("text", ""))),
                "label": lab.get(id(e)),
            } for e in turns],
            "health": ({k: q.get(k) for k in ("broken", "repetition_loop", "safety_or_refusal_loop", "meta_breakdown", "incoherent", "closure_loop", "note", "topic", "substantive_share")}
                       | ({"alive": alive_of(q)} if "labels" in q or "closure_loop" in q else {})) if q else None,
        })
    return out


def main(a):
    res = Path(a.results)
    site_data = Path(a.out)
    (site_data / "runs").mkdir(parents=True, exist_ok=True)
    metrics = json.loads((res / "metrics.json").read_text())

    # stable colour per system in the order systems appear in metrics.json (= config order)
    systems = list(metrics.keys())
    colour = {k: PALETTE[i % len(PALETTE)] for i, k in enumerate(systems)}

    ref, interval, rounds, n_agents, run_cfg = {}, 10, None, None, None
    featured_pick = None
    board, traj = [], {"interval_rounds": None, "systems": {}}
    target_int = 20  # updated below once the horizon is known
    for k in systems:
        m = metrics[k]
        ref = m.get("reference", ref) or ref
        runs = m.get("runs", [])
        if runs and "alive_rounds" not in runs[0]:
            rounds = runs[0].get("rounds", rounds)
            n_int = runs[0].get("intervals") or len(runs[0].get("D", []))
            interval = (rounds // n_int) if rounds and n_int else interval
        elif runs:  # open protocol: runs stop early; the horizon is the configured length
            rounds = max([rounds or 0] + [r.get("intervals", 0) * interval for r in runs]) or rounds
        # pad collapsed runs with zeros up to the longest observed run, not the full horizon
        target_int = max((r.get("intervals_observed") or 0) for mm in metrics.values() for r in mm.get("runs", [])) or target_int
        comps = m.get("components", {})
        board.append({
            "id": k,
            "label": m.get("label", k),
            "color": colour[k],
            "score": m.get("exploration_score"),
            "se": m.get("exploration_score_se"),
            "ci": m.get("exploration_score_ci"),
            "loo": m.get("exploration_score_loo"),
            "raw": m.get("exploration_score_raw"),
            # single-seed systems: same formula without the cross-run term; shown, never ranked
            "prov": m.get("exploration_score_provisional"),
            "prov_raw": m.get("exploration_score_provisional_raw"),
            "components": comps,
            "n_runs": m.get("n_runs", len(runs)),
            "drift_late": first(m.get("drift_late")),
            "cross_late": m.get("cross_late_raw", m.get("cross_late")),
            "vendi_late": first(m.get("vendi_late")),
            "novelty_late": first(m.get("novelty_late")),
            "vendi_change": first(m.get("vendi_delta")),
            "broken_rate": first(m.get("broken_rate")),
            "repetition_rate": first(m.get("judge_repetition_rate")),
            "near_dup_rate": first(m.get("near_duplicate_rate")),
            "words_per_turn": first(m.get("mean_words_per_utterance")),
            "vocab_final": first(m.get("lexical_final")),
            "vocab_expected": first(m.get("lexical_expected_final")),
            "thinking_tokens_per_run": m.get("thinking_tokens_per_run"),
            "cost_usd_per_run": m.get("cost_usd_per_run"),
            "clip_rate": first(m.get("clip_rate")),
            "refusal_rate": first(m.get("refusal_rate")),
            # open-conversation protocol (headline metrics)
            "alive_rmst": m.get("alive_rmst"),
            "alive_median_km": m.get("alive_median_km"),
            "alive_tau": m.get("alive_tau"),
            "collapsed_runs": m.get("collapsed_runs"),
            "effective_topics": first(m.get("effective_topics")),
            "effective_topics_sd": sd(m.get("effective_topics")),
            "substantive_share": first(m.get("substantive_share")),
            "seeds": [],
        })
        per_run = []
        for r in runs:
            path = r.get("run", "")
            seed = (re.search(r"seed(\d+)", path) or [None, "?"])[1]
            n_obs = r.get("intervals_observed") or len(r.get("D") or [])
            cut = (lambda v: v[:n_obs] if isinstance(v, list) else v)
            open_run = "alive_rounds" in r
            if open_run:
                board[-1]["seeds"].append({"seed": seed, "alive_rounds": r.get("alive_rounds"), "collapsed": r.get("collapsed"),
                                           "rounds": r.get("rounds"), "stopped_early": bool(r.get("stopped_early")),
                                           "effective_topics": r.get("effective_topics"), "substantive_share": r.get("substantive_share")})
            per_run.append({
                "seed": seed,
                "D": cut(r.get("D")), "div": cut(r.get("div")), "vendi": cut(r.get("vendi")),
                "lex": cut(r.get("lexical_L")), "lex_expected": cut(r.get("lexical_expected")),
                "lex_ratio": cut(ratio(r.get("lexical_L"), r.get("lexical_expected"))),
                "healthy": cut(r.get("healthy")),
                "rounds": r.get("rounds"), "alive_rounds": r.get("alive_rounds"), "collapsed": r.get("collapsed"),
                "collapse_onset_round": r.get("collapse_onset_round"),
                "broken_rate": r.get("broken_rate"),
                "near_dup_rate": r.get("near_duplicate_rate"),
            })
            # conversation snapshots
            rdir = res / "runs" / k / f"seed{seed}"
            if not rdir.exists() and path:
                rdir = res.parent / path if (res.parent / path).exists() else rdir
            if rdir.exists():
                if run_cfg is None and (rdir / "config.json").exists():
                    run_cfg = json.loads((rdir / "config.json").read_text())
                n_int = n_obs or 20
                events = load_events(rdir)
                quality = interval_quality(rdir)
                if open_run and quality:
                    # substantive share per interval (judge labels); alive flag; topic note
                    per_run[-1]["sub"] = [((sum(l == "substantive" for l in q["labels"]) / len(q["labels"])) if q.get("labels") else None) for q in quality][:n_int]
                    per_run[-1]["healthy"] = [1 if alive_of(q) else 0 for q in quality][:n_int]
                    per_run[-1]["topics"] = [q.get("topic") for q in quality][:n_int]
                echo, flags = echo_analysis(events, interval, n_int)
                per_run[-1]["echo"] = echo
                if f"{k}/{seed}" == a.featured or (not a.featured and featured_pick is None):
                    last = max((e.get("round", 0) for e in events), default=200)
                    wanted = [1, 2, 10, 25, 50, 75, 100, 125, 150, 175, 200] if last >= 150 else \
                        sorted({1, 2} | {max(1, round(last * f)) for f in (0.15, 0.3, 0.45, 0.6, 0.75, 0.9, 1.0)})
                    lab_by_round = {}
                    for q in quality if open_run else []:
                        for rr, l in zip(q.get("rounds") or [], q.get("labels") or []):
                            lab_by_round.setdefault(rr, l)  # first speaker of the round = the turn shown
                    turns = featured(events, flags, wanted)
                    for t in turns:
                        t["label"] = lab_by_round.get(t["round"])
                    featured_pick = {"system": k, "label": m.get("label", k), "seed": seed, "echo": echo, "rounds": last,
                                     "sub": per_run[-1].get("sub"),
                                     "alive_rounds": r.get("alive_rounds"), "turns": turns}
                snap = {"system": k, "label": m.get("label", k), "seed": seed, "snapshots": snapshots(rdir, interval, n_int, events)}
                (site_data / "runs" / f"{k}__seed{seed}.json").write_text(json.dumps(clean(snap), ensure_ascii=False))
        traj["systems"][k] = {
            "label": m.get("label", k), "color": colour[k],
            "drift": stats([r["D"] or [] for r in per_run]),
            "novelty": stats([r["div"] or [] for r in per_run]),
            "vendi": stats([r["vendi"] or [] for r in per_run]),
            "lex_ratio": stats([r["lex_ratio"] or [] for r in per_run]),
            "echo": stats([r.get("echo") or [] for r in per_run]),
            # after a collapse the run stops; its remaining intervals count as 0 substantive
            "sub": stats([(r.get("sub") or []) + ([0.0] * (target_int - len(r.get("sub") or [])) if r.get("collapsed") else [])
                          for r in per_run]),
            "cross": {"mean": m.get("cross_curve_raw", m.get("cross_curve")), "min": None, "max": None},
            "runs": per_run,
        }
    traj["interval_rounds"] = interval
    def scored(r):
        v = r["score"]
        return isinstance(v, (int, float)) and math.isfinite(v)

    open_mode = any(isinstance(b.get("alive_rmst"), (int, float)) for b in board)
    if open_mode:  # headline: alive rounds (KM restricted mean), every system with >= 1 seed is shown
        board.sort(key=lambda r: -(r["alive_rmst"] if isinstance(r["alive_rmst"], (int, float)) else -1))
        for i, r in enumerate(board, 1):
            r["rank"] = i
    else:
        board.sort(key=lambda r: -(r["score"] if scored(r) else -1e9))
    rank = 0
    for r in board if not open_mode else []:  # unscored systems (e.g. a single seed, NaN score) stay unranked
        rank += scored(r)
        r["rank"] = rank if scored(r) else None

    validation = None
    vp = res / "embedder_validation.json"
    if vp.exists():
        v = json.loads(vp.read_text())
        validation = {k: v.get(k) for k in ("n_pairs", "spearman_distance_vs_meaning_similarity", "p_meaning",
                                             "spearman_distance_vs_topic_overlap", "p_topic")}
        validation["by_pair_type"] = v.get("by_pair_type")

    sim = (run_cfg or {}).get("sim_config", {})
    meta = {
        "version": a.version,
        "status": a.status,
        "status_note": a.note,
        "generated_at": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
        "source": str(a.label or res),
        "rounds": rounds or sim.get("rounds"),
        "n_agents": sim.get("n_agents", 3),
        "interval_rounds": interval,
        "n_systems": len(systems),
        "n_runs": sum(b["n_runs"] or 0 for b in board),
        "embedder": (ref or {}).get("embedder") or (run_cfg or {}).get("embedder"),
        "reference": ref,
        "weights": a.weights,
        "agent_prompt": (run_cfg or {}).get("agent_system_prompt_template"),
        "protocol": "open_conversation" if open_mode else "paper",
        "protocol_id": (run_cfg or {}).get("protocol_id"),
        "topic_anchor": next((metrics[k].get("topic_anchor") for k in systems if metrics[k].get("topic_anchor")), None),
        "validation": validation,
        "total_cost_usd": sum((b["cost_usd_per_run"] or 0) * (b["n_runs"] or 0) for b in board),
    }
    (site_data / "meta.json").write_text(json.dumps(clean(meta), indent=1, ensure_ascii=False))
    (site_data / "leaderboard.json").write_text(json.dumps(clean(board), indent=1, ensure_ascii=False))
    if featured_pick:
        (site_data / "featured.json").write_text(json.dumps(clean(featured_pick), ensure_ascii=False))
    (site_data / "trajectories.json").write_text(json.dumps(clean(traj), ensure_ascii=False))
    print(f"wrote {site_data}: {len(board)} systems, {meta['n_runs']} runs, status={a.status}")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--results", required=True, help="benchmark results folder (contains metrics.json and runs/)")
    p.add_argument("--out", default=str(Path(__file__).resolve().parent.parent / "site" / "data"))
    p.add_argument("--version", default="v0.2")
    p.add_argument("--status", choices=["final", "preliminary", "placeholder"], default="final")
    p.add_argument("--note", default="", help="text for the status banner")
    p.add_argument("--label", default="", help="source label shown on the site (defaults to the results path)")
    p.add_argument("--featured", default="", help="run shown in the hero, as <system>/<seed> (default: first run)")
    p.add_argument("--weights", type=json.loads, default={"drift": 0.4, "cross": 0.3, "vendi": 0.2, "novelty": 0.1})
    main(p.parse_args())
