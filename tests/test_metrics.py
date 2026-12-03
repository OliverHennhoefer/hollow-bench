"""Acceptance checks for the metric code (review item: metric fixtures)."""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from hollowbench import metrics  # noqa: E402
from hollowbench.metrics import cross_run, expected_vocab, vendi_fixed_n, vendi_normalised  # noqa: E402


def unit(v):
    v = np.asarray(v, float)
    return v / np.linalg.norm(v)


def test_vendi_bounds():
    same = np.tile(unit(np.ones(64)), (30, 1))
    assert abs(vendi_normalised(same) - 1 / 30) < 1e-6          # identical -> 1/n
    orth = np.eye(64)[:30]
    assert abs(vendi_normalised(orth) - 1.0) < 1e-6              # orthogonal -> 1
    assert np.isnan(vendi_fixed_n(orth[:29], n=30, draws=5))     # < 30 utterances -> skipped
    assert abs(vendi_fixed_n(np.eye(64)[:40], n=30, draws=5) - 1.0) < 1e-6


def drift_and_div(E):
    D = [1 - E[w] @ E[0] for w in range(len(E))]
    div = [1 - E[w] @ E[w - 1] for w in range(1, len(E))]
    return np.array(D), np.array(div)


def test_one_time_topic_change():
    # topic A for 5 intervals, then topic B for the rest: high drift, zero movement afterwards
    a, b = unit([1, 0, 0]), unit([0, 1, 0])
    E = np.array([a] * 5 + [b] * 15)
    D, div = drift_and_div(E)
    late = slice(10, 20)
    assert np.allclose(D[late], 1.0)          # far from the start
    assert np.allclose(div[9:], 0.0)          # but no further movement (novelty 0)


def test_cross_run_same_setting():
    a, b = unit([1, 0, 0]), unit([0, 1, 0])
    runs = [{"intervals": 2, "interval_embeddings": [a, a], "healthy": [1, 1]},
            {"intervals": 2, "interval_embeddings": [a, b], "healthy": [1, 0]}]
    assert np.allclose(cross_run(runs), [0.0, 1.0])
    assert np.allclose(cross_run(runs, adjusted=True), [0.0, 0.0])   # broken interval zeroes its pairs


def test_unigram_reference():
    from collections import Counter
    c = Counter({"a": 50, "b": 50})
    ev = expected_vocab(c, np.array([1, 2, 1000]))
    assert abs(ev[0] - 1.0) < 1e-9 and abs(ev[1] - 1.5) < 1e-9 and abs(ev[2] - 2.0) < 1e-9


def test_disjoint_pairs():
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from validate_embedder import disjoint_stratified_pairs
    rng = np.random.default_rng(1)
    E = rng.normal(size=(240, 16)) + np.repeat(rng.normal(size=(12, 16)) * 2, 20, 0)
    E /= np.linalg.norm(E, axis=1, keepdims=True)
    keys = list(range(240))
    pairs, _ = disjoint_stratified_pairs(keys, E, 120)
    used = [p[0] for p in pairs] + [p[1] for p in pairs]
    assert len(used) == len(set(used))
    assert len(pairs) >= 100


if __name__ == "__main__":
    for name, f in list(globals().items()):
        if name.startswith("test_"):
            f(); print("ok", name)
