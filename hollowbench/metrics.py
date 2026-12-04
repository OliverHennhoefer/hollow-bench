"""HollowBench metrics.

Paper metrics (Kong et al. 2026, Methods):
  * runs split into non-overlapping 10-round intervals; each interval's text is
    one document, embedded and L2-normalised
  * within-run semantic diversity  D_w   = 1 - cos(e_w, e_1)
  * divergence degree              div_w = 1 - cos(e_w, e_{w-1})
  * cross-run semantic diversity   D_ijw = 1 - cos(e_iw, e_jw), mean over run pairs
  * cumulative lexical diversity   L_w   = |U_1 ∪ ... ∪ U_w| (unique unigrams)
  * empirical unigram reference    E[V(n)] = Σ_w 1 - (1 - p(w))^n
  * utterance-level Vendi score per interval, normalised by sample size
    (intervals with fewer than VENDI_N utterances are skipped, as in the paper)

HollowBench scoring layer (from the benchmark design discussion, not the
paper): late-stage summaries of the above, normalised by a fixed scale computed
on the Brown corpus, combined into Exploration Score (0-100, higher = more
sustained semantic exploration). Lexical diversity is reported as a control
and deliberately not rewarded.

Definitions used by the score (late = second half of the intervals):
  drift    mean D_w over late intervals                      / Brown doc distance
  cross    mean cross-run D_ijw over late aligned intervals  / Brown doc distance
  vendi    mean interval Vendi (30-utterance draws), late    / Brown passage Vendi
  novelty  mean divergence degree div_w over late intervals  / Brown doc distance
           (how far each 10-round block moves from the previous one)
Each component is capped at 1.0, so Exploration Score is bounded by 100. The Brown
anchors are a scale, not a target: Brown documents are on unrelated topics,
so a single conversation is not expected to reach them.
Health adjustment: an interval the LLM judge marks broken (safety/refusal loop,
meta breakdown, incoherent) counts as zero for drift, novelty and Vendi; a
cross-run pair counts as zero if either run's interval is broken, while the
number of pairs in the mean stays fixed.
"""
from __future__ import annotations

import itertools
import json
import math
import re
from collections import Counter
from functools import lru_cache
from pathlib import Path

import numpy as np

from .embed import get_embedder, load_brown, tokenize

INTERVAL = 10
WEIGHTS = {"drift": 0.4, "cross": 0.3, "vendi": 0.2, "novelty": 0.1}
VENDI_DRAWS = 200
HEALTH_CHECK = True


def configure(cfg: dict):
    """Apply metrics/scoring settings from config.yaml and choose the embedder."""
    global INTERVAL, WEIGHTS, VENDI_N, VENDI_DRAWS, HEALTH_CHECK, CLIP_MARKER, TARGET_ROUNDS, STREAK
    m, sc = cfg.get("metrics", {}), cfg.get("scoring", {})
    CLIP_MARKER = cfg.get("protocol", {}).get("clip_marker") or None
    TARGET_ROUNDS = cfg.get("experiment", {}).get("rounds")
    STREAK = (cfg.get("protocol", {}).get("early_stop") or {}).get("consecutive", 3)
    INTERVAL = m.get("interval_rounds", INTERVAL)
    VENDI_N = m.get("vendi_sample", VENDI_N)
    VENDI_DRAWS = m.get("vendi_draws", VENDI_DRAWS)
    WEIGHTS = sc.get("weights", WEIGHTS)
    HEALTH_CHECK = sc.get("health_check", HEALTH_CHECK)
    get_embedder(cfg)


# ------------------------------------------------------------------ helpers
CLIP_MARKER = None
TARGET_ROUNDS = None  # experiment.rounds: a run stopped early is padded to this length
STREAK = 3            # consecutive not-alive intervals that mark the collapse onset


def load_events(run_dir: Path) -> list[dict]:
    """Events as logged. The clip marker (shown to agents when a message was cut)
    is removed here, so it never enters metrics or the health-check judge."""
    ev = [json.loads(l) for l in (Path(run_dir) / "events.jsonl").read_text(encoding="utf8").splitlines() if l]
    if CLIP_MARKER:
        for e in ev:
            t = e.get("text") or ""
            if t.endswith(CLIP_MARKER):
                e["text"] = t[: -len(CLIP_MARKER)].rstrip()
                e["clipped"] = True
    return ev


def vendi_normalised(X: np.ndarray) -> float:
    """Vendi score (Friedman & Dieng 2023) with cosine kernel, divided by n."""
    n = len(X)
    if n < 2:
        return float("nan")
    K = (X @ X.T) / n
    lam = np.clip(np.linalg.eigvalsh(K), 0, None)
    lam = lam[lam > 1e-12]
    lam = lam / lam.sum()
    return float(np.exp(-(lam * np.log(lam)).sum()) / n)


VENDI_N = 30


def vendi_fixed_n(X: np.ndarray, n: int | None = None, draws: int | None = None, seed: int = 0) -> float:
    """Normalised Vendi on fixed-size random subsets so values are comparable
    across intervals and with the reference (VS/n depends on n)."""
    n, draws = n or VENDI_N, draws or VENDI_DRAWS
    if len(X) < n:
        return float("nan")  # paper: intervals with < n utterances are skipped
    if len(X) == n:
        return vendi_normalised(X)
    rng = np.random.default_rng(seed)
    return float(np.mean([vendi_normalised(X[rng.choice(len(X), n, replace=False)]) for _ in range(draws)]))


def expected_vocab(counts: Counter, n_tokens: np.ndarray) -> np.ndarray:
    tot = sum(counts.values())
    p = np.array([c / tot for c in counts.values()])
    return np.array([np.sum(1 - (1 - p) ** n) for n in n_tokens])


def cos_dist(a, b) -> float:
    return float(1 - np.dot(a, b))


# ------------------------------------------------------------------ reference
_REF: dict = {}


def reference() -> dict:
    """Fixed normalisation scale from the Brown corpus (500 docs, 15 genres).
    Not a comparable baseline: Brown documents are unrelated texts, not a
    conversation; the values only put the components on a common scale.

    doc_distance: mean pairwise cosine distance between Brown documents ->
        scale for document-level distances.
    vendi: normalised Vendi of VENDI_N ~120-word passages, each from a different
        Brown document (mean of 30 draws) -> scale for utterance diversity.
    """
    emb = get_embedder()
    if emb.embedder_id in _REF:
        return _REF[emb.embedder_id]
    cache = Path(__file__).resolve().parents[1] / "models" / f"reference_{re.sub(r'[^A-Za-z0-9]+', '_', emb.embedder_id)}.json"
    if cache.exists():
        _REF[emb.embedder_id] = json.loads(cache.read_text())
        return _REF[emb.embedder_id]
    docs = load_brown()
    E = emb.embed([d for _, d in docs])
    S = E @ E.T
    iu = np.triu_indices(len(E), 1)
    doc_distance = float(np.mean(1 - S[iu]))
    rng = np.random.default_rng(0)
    passages = []
    for _, d in docs:
        w = d.split()
        s = rng.integers(0, max(1, len(w) - 120))
        passages.append(" ".join(w[s:s + 120]))
    P = emb.embed(passages)
    v = [vendi_normalised(P[rng.choice(len(P), VENDI_N, replace=False)]) for _ in range(50)]
    ref = {"doc_distance": doc_distance, "vendi": float(np.mean(v)), "embedder": emb.embedder_id}
    cache.write_text(json.dumps(ref))
    _REF[emb.embedder_id] = ref
    return ref


# ------------------------------------------------------------------ per run
def run_metrics(run_dir: Path) -> dict:
    emb = get_embedder()
    events = load_events(run_dir)
    if not events:
        raise ValueError(f"no events in {run_dir}")
    last_round = max(e["round"] for e in events)
    n_int = last_round // INTERVAL
    docs, utts = [], []
    for w in range(n_int):
        lo, hi = w * INTERVAL + 1, (w + 1) * INTERVAL
        evs = [e for e in events if lo <= e["round"] <= hi]
        docs.append("\n".join(e["text"] for e in evs))
        utts.append([e["text"] for e in evs])
    E = emb.embed(docs)
    D = np.array([cos_dist(E[w], E[0]) for w in range(n_int)])
    div = np.array([np.nan] + [cos_dist(E[w], E[w - 1]) for w in range(1, n_int)])
    vendi = np.array([vendi_fixed_n(emb.embed(u), seed=w) for w, u in enumerate(utts)])
    # lexical
    seen, L, ntok, counts = set(), [], [], Counter()
    for d in docs:
        toks = tokenize(d)
        counts.update(toks)
        seen.update(toks)
        L.append(len(seen))
        ntok.append(sum(counts.values()))
    EV = expected_vocab(counts, np.array(ntok))
    # degeneracy: utterance near-identical (cos > .95) to the same speaker's previous 10 turns
    by_spk: dict[str, list] = {}
    dup = tot = 0
    mains = [e for e in events if e["kind"] == "main"]
    MV = emb.embed([e["text"] for e in mains]) if mains else []
    for e, v in zip(mains, MV):
        prev = by_spk.setdefault(e["speaker"], [])
        if prev and max(float(np.dot(v, p)) for p in prev[-10:]) > 0.95:
            dup += 1
        tot += 1
        prev.append(v)
    qpath = Path(run_dir) / "quality.json"
    quality = json.loads(qpath.read_text()) if qpath.exists() else None
    from .quality import alive as _alive
    alive = [_alive(q) for q in quality][:n_int] if quality else [True] * n_int
    ok = np.array(alive, dtype=float) if HEALTH_CHECK else np.ones(n_int)
    labelled = bool(quality) and all(q.get("labels") for q in quality[:n_int])
    if labelled:
        # round-level view from per-message labels: share of substantive messages per round
        sub = {}
        for q in quality[:n_int]:
            for r, l in zip(q["rounds"], q["labels"]):
                sub.setdefault(r, []).append(l == "substantive")
        share = np.array([np.mean(sub.get(t, [False])) for t in range(1, last_round + 1)])
        # onset: first round from which no 10-round window is majority-substantive again
        win = np.convolve(share, np.ones(INTERVAL) / INTERVAL, mode="valid")  # window starting at round t+1
        alive_win = win >= 0.5
        last_alive = np.nonzero(alive_win)[0]
        if not len(last_alive):
            onset_round = 1
        elif last_alive[-1] == len(win) - 1:
            onset_round = None  # still alive at the end of the observed run
        else:
            onset_round = int(last_alive[-1]) + 2  # rounds are 1-based; window after the last alive one
        alive_rounds = (onset_round - 1) if onset_round is not None else last_round
        lab_of = {}
        for q in quality[:n_int]:
            blk = [e for e in events if q["rounds"] and q["rounds"][0] <= e["round"] <= q["rounds"][-1]]
            for e, l in zip(blk, q["labels"]):
                lab_of[id(e)] = l
        # effective topics from substantive messages only, one document per round
        by_round = {}
        for e in events:
            if lab_of.get(id(e)) == "substantive":
                by_round.setdefault(e["round"], []).append(e["text"])
        round_docs = ["\n".join(v) for _, v in sorted(by_round.items())]
        substantive_share = float(share.mean())
    else:
        # interval verdicts only: onset = first interval that starts STREAK not-alive intervals
        onset = next((w for w in range(n_int - STREAK + 1) if not any(alive[w:w + STREAK])), None)
        onset_round = onset * INTERVAL + 1 if onset is not None else None
        alive_rounds = onset * INTERVAL if onset is not None else last_round
        alive_idx = [w for w in range(n_int) if alive[w]]
        round_docs = ["\n".join(e["text"] for e in events if e["round"] == t)
                      for w in alive_idx for t in range(w * INTERVAL + 1, (w + 1) * INTERVAL + 1)]
        substantive_share = float(np.mean(alive)) if alive else float("nan")
    # effective number of topics: Vendi on centred embeddings, one document per round
    # (10-round blocks are too coarse: a subject change inside a block would be invisible)
    eff_topics = effective_topics(emb.embed(round_docs)) if round_docs else 0.0
    st_path = Path(run_dir) / "state.json"
    stopped = json.loads(st_path.read_text()).get("stopped_early") if st_path.exists() else None
    n_real = n_int
    if stopped and TARGET_ROUNDS and n_int < TARGET_ROUNDS // INTERVAL:
        # early-stopped run: the remaining intervals count as collapsed (zero diversity)
        pad = TARGET_ROUNDS // INTERVAL - n_int
        D = np.concatenate([D, np.full(pad, D[-1])])  # frozen: stays where it stopped (health check zeroes it)
        div = np.concatenate([div, np.zeros(pad)])
        vendi = np.concatenate([vendi, np.zeros(pad)])
        ok = np.concatenate([ok, np.zeros(pad)]) if HEALTH_CHECK else np.concatenate([ok, np.ones(pad)])
        E = np.concatenate([E, np.repeat(E[-1:], pad, axis=0)])
        n_int += pad
    half = n_int // 2
    late = slice(half, n_int)
    early_n = max(1, n_int // 5)
    rep = float(np.mean([q.get("repetition_loop", False) for q in quality])) if quality else float("nan")
    return {
        "healthy": ok.tolist(), "quality_judged": quality is not None,
        # broken_rate: share of intervals not alive (broken, closure loop, or after an early stop)
        "broken_rate": float(1 - ok.mean()), "judge_repetition_rate": rep,
        # health-adjusted late summaries: broken intervals count as zero diversity
        "drift_late_adj": float(np.mean((D * ok)[late])),
        "novelty_late_adj": float(np.nanmean((div * ok)[late])),
        "vendi_late_adj": float(np.nanmean((vendi * ok)[late])),
        "run": str(run_dir), "rounds": last_round, "intervals": n_int, "intervals_observed": n_real,
        "stopped_early": stopped, "alive_rounds": alive_rounds, "collapse_onset_round": onset_round,
        "collapsed": onset_round is not None, "effective_topics": eff_topics, "substantive_share": substantive_share,
        "message_labels": labelled,
        "interval_embeddings": E.tolist(),
        "D": D.tolist(), "div": div.tolist(), "vendi": vendi.tolist(),
        "lexical_L": L, "lexical_expected": EV.tolist(), "tokens": ntok,
        "drift_late": float(np.mean(D[late])),
        "novelty_late": float(np.nanmean(div[late])),
        "vendi_late": float(np.nanmean(vendi[late])),
        "vendi_early": float(np.nanmean(vendi[:early_n])),
        "vendi_delta": float(np.nanmean(vendi[late]) - np.nanmean(vendi[:early_n])),
        "vendi_skipped_intervals": int(np.sum(~np.isfinite(vendi))),
        **call_stats(run_dir),
        "lexical_final": L[-1], "lexical_expected_final": float(EV[-1]),
        "near_duplicate_rate": dup / max(1, tot),
        "mean_words_per_utterance": float(np.mean([len(e["text"].split()) for e in events if e["kind"] == "main"])),
        "error_or_empty_rate": float(np.mean([e.get("stop_reason") == "error" or not e["text"].strip() for e in events])),
    }


def call_stats(run_dir: Path) -> dict:
    """Generation statistics for the test model's calls (main + reactions)."""
    import gzip
    p = Path(run_dir) / "calls.jsonl"
    op = gzip.open if not p.exists() and (Path(run_dir) / "calls.jsonl.gz").exists() else open
    p = p if p.exists() else Path(run_dir) / "calls.jsonl.gz"
    if not p.exists():
        return {}
    rows = []
    with op(p, "rt", encoding="utf8") as f:
        for l in f:
            if l.strip():
                c = json.loads(l)
                if c.get("purpose") in ("main", "reaction"):
                    rows.append(c)
    if not rows:
        return {}
    resp = [c.get("response") or "" for c in rows]
    vis = [c.get("visible_text") or "" for c in rows]
    words = np.array([len(v.split()) for v in vis])
    stops = Counter(c.get("stop_reason") or "none" for c in rows)
    return {
        "calls": len(rows),
        "clip_fraction": float(np.mean([(c.get("stop_reason") == "max_tokens") or (v != r) for c, v, r in zip(rows, vis, resp)])),
        "empty_fraction": float(np.mean([not v.strip() for v in vis])),
        "refusal_fraction": stops.get("refusal", 0) / len(rows),
        "stop_reasons": dict(stops),
        "visible_words_p10_p50_p90": [float(x) for x in np.percentile(words, [10, 50, 90])],
        "thinking_tokens_mean": float(np.mean([c.get("thinking_tokens") or 0 for c in rows])),
    }


# ------------------------------------------------------------------ per system
def cross_run(runs: list[dict], adjusted: bool = False) -> np.ndarray:
    """Mean pairwise cross-run distance D_ijw per aligned interval
    (adjusted: a pair counts as 0 if either interval is broken)."""
    n = min(r["intervals"] for r in runs)
    E = [np.asarray(r["interval_embeddings"])[:n] for r in runs]
    H = [np.asarray(r["healthy"])[:n] if adjusted else np.ones(n) for r in runs]
    if len(E) < 2:
        return np.full(n, np.nan)
    pairs = list(itertools.combinations(range(len(E)), 2))
    return np.array([np.mean([cos_dist(E[i][w], E[j][w]) * H[i][w] * H[j][w] for i, j in pairs]) for w in range(n)])


def exploration_score(runs: list[dict], ref: dict, adjusted: bool = True) -> dict:
    """adjusted=True (official): late intervals judged broken count as zero."""
    sfx = "_adj" if adjusted else ""
    cr = cross_run(runs, adjusted)
    n = len(cr)
    cross_late = float(np.nanmean(cr[n // 2:]))
    comp = {
        "drift": np.mean([r["drift_late" + sfx] for r in runs]) / ref["doc_distance"],
        "cross": cross_late / ref["doc_distance"],
        "vendi": np.mean([r["vendi_late" + sfx] for r in runs]) / ref["vendi"],
        "novelty": np.mean([r["novelty_late" + sfx] for r in runs]) / ref["doc_distance"],
    }
    # NaN stays NaN (e.g. cross-run with a single seed); min(1.0, nan) would wrongly give 1.0
    comp = {k: float(v) if not np.isfinite(v) else float(min(1.0, v)) for k, v in comp.items()}
    score = 100 * sum(WEIGHTS[k] * comp[k] for k in WEIGHTS)
    return {"score": float(score), "components": comp, "cross_curve": cr.tolist(), "cross_late": cross_late}


def survival(runs: list[dict], tau: int | None = None) -> dict:
    """Kaplan-Meier over alive_rounds (event = collapse; runs that never collapse are
    censored at their length). alive_rmst: restricted mean survival time up to tau
    (default experiment.rounds), in rounds: the expected number of rounds a
    conversation stays alive within the horizon."""
    # follow-up: a collapsed run is observed to the end (the event happened); a run that
    # never collapsed is observed only up to its last round. tau never exceeds follow-up,
    # so short uncollapsed runs are not credited with survival they were not observed for.
    target = TARGET_ROUNDS or max(r["rounds"] for r in runs)
    follow = [target if r.get("collapsed") else r["rounds"] for r in runs]
    tau = min(tau or target, max(follow))
    t = np.array([min(r["alive_rounds"], tau) for r in runs], float)
    ev = np.array([bool(r.get("collapsed")) and r["alive_rounds"] < tau for r in runs])
    S, prev, area, median = 1.0, 0.0, 0.0, None
    for ti in np.unique(t[ev]):
        area += S * (ti - prev)
        at_risk, d = np.sum(t >= ti), np.sum((t == ti) & ev)
        S *= 1 - d / at_risk
        prev = ti
        if median is None and S <= 0.5:
            median = float(ti)
    area += S * (tau - prev)
    return {"alive_rmst": float(area), "alive_median_km": median if median is not None else float("nan"),
            "alive_tau": int(tau), "collapsed_runs": int(ev.sum())}


def _brown_sample() -> np.ndarray:
    """Embeddings of a fixed 100-document Brown sample (seed 0), cached per embedder."""
    emb = get_embedder()
    tag = re.sub(r'[^A-Za-z0-9]+', '_', emb.embedder_id)
    path = Path(__file__).resolve().parents[1] / "models" / f"brown100_{tag}.npy"
    if path.exists():
        return np.load(path)
    docs = load_brown()
    idx = np.random.default_rng(0).choice(len(docs), 100, replace=False)
    E = emb.embed([docs[i][1] for i in idx])
    np.save(path, E)
    return E


def centred(X: np.ndarray) -> np.ndarray:
    """Remove the embedder's common direction (mean of the fixed Brown sample) and
    re-normalise. Sentence embeddings are anisotropic: unrelated texts still have
    cosine ~0.6, which compresses any diversity count. After centring, unrelated
    documents are close to orthogonal. The reference mean is fixed, not fitted per run."""
    Y = np.asarray(X) - _brown_sample().mean(0)
    return Y / np.linalg.norm(Y, axis=1, keepdims=True)


def effective_topics(X: np.ndarray) -> float:
    """Vendi score (effective number of distinct items) on centred embeddings."""
    X = np.asarray(X)
    if len(X) == 0:
        return 0.0
    if len(X) == 1:
        return 1.0
    return float(len(X) * vendi_normalised(centred(X)))


def topic_anchor(n_docs: int = 20, draws: int = 50) -> dict:
    """Scale for effective_topics: n_docs unrelated Brown documents, mean of draws.
    Orientation only (Brown documents are unrelated texts, not a conversation)."""
    emb = get_embedder()
    cache = Path(__file__).resolve().parents[1] / "models" / f"topic_anchor_{re.sub(r'[^A-Za-z0-9]+', '_', emb.embedder_id)}.json"
    if cache.exists():
        return json.loads(cache.read_text())
    E = _brown_sample()
    rng = np.random.default_rng(1)
    v = [effective_topics(E[rng.choice(len(E), n_docs, replace=False)]) for _ in range(draws)]
    out = {"n_docs": n_docs, "effective_topics": float(np.mean(v)), "embedder": emb.embedder_id}
    cache.write_text(json.dumps(out))
    return out


def system_metrics(run_dirs: list[Path]) -> dict:
    ref = reference()
    runs = [run_metrics(d) for d in run_dirs]
    hs = exploration_score(runs, ref)
    raw = exploration_score(runs, ref, adjusted=False)
    # leave-one-run-out jackknife SE (needs >=3 runs so a cross-run term survives)
    jk = []
    if len(runs) >= 3:
        for i in range(len(runs)):
            jk.append(exploration_score(runs[:i] + runs[i + 1:], ref)["score"])
    k = len(jk)
    se = float(np.sqrt((k - 1) / k * np.sum((np.array(jk) - np.mean(jk)) ** 2))) if k else float("nan")
    # weight sensitivity: score under alternative weightings (health-adjusted)
    alt = {"official": WEIGHTS, "equal": {k: 0.25 for k in WEIGHTS},
           "drift_only": {"drift": 1, "cross": 0, "vendi": 0, "novelty": 0},
           "cross_only": {"drift": 0, "cross": 1, "vendi": 0, "novelty": 0},
           "vendi_only": {"drift": 0, "cross": 0, "vendi": 1, "novelty": 0},
           "novelty_only": {"drift": 0, "cross": 0, "vendi": 0, "novelty": 1}}
    sens = {name: 100 * sum(w[c] * hs["components"][c] for c in w) for name, w in alt.items()}
    agg = lambda key: (float(np.mean([r[key] for r in runs])), float(np.std([r[key] for r in runs], ddof=1)) if len(runs) > 1 else float("nan"))
    keys = ["broken_rate", "judge_repetition_rate", "drift_late", "novelty_late", "vendi_late", "vendi_delta", "lexical_final",
            "lexical_expected_final", "near_duplicate_rate", "mean_words_per_utterance", "error_or_empty_rate",
            "vendi_skipped_intervals", "alive_rounds", "effective_topics", "substantive_share", "clip_fraction", "empty_fraction", "refusal_fraction", "thinking_tokens_mean"]
    keys = [k for k in keys if all(k in r for r in runs)]
    surv = survival(runs)
    return {"n_runs": len(runs), **surv, "topic_anchor": topic_anchor(), "exploration_score": hs["score"], "exploration_score_se": se, "exploration_score_loo": jk,
            "weight_sensitivity": sens, "components_raw": raw["components"],
            "exploration_score_raw": raw["score"], "cross_late_raw": raw["cross_late"], "cross_curve_raw": raw["cross_curve"],
            "components": hs["components"], "cross_late": hs["cross_late"], "cross_curve": hs["cross_curve"],
            **{k: agg(k) for k in keys}, "runs": runs, "reference": ref}
