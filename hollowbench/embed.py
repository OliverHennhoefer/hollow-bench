"""Frozen text embedder used for every HollowBench measurement.

The paper uses OpenAI text-embedding-3-large. That API (and Hugging Face model
downloads) are unreachable from the build environment, so v0.1 ships a fully
offline, frozen embedder:

  * 300-d GloVe vectors (Wikipedia+Gigaword, 400k vocab; Pennington et al. 2014)
  * SIF weighting a / (a + p(w)) with Zipf-estimated word probabilities
    (Arora, Liang & Ma 2017, "A simple but tough-to-beat baseline for sentence
    embeddings")
  * removal of the first principal component, fitted once on the Brown corpus
    (a fixed, model-independent reference) and stored with the cache.

Everything is deterministic and identical for all leaderboard entries. The
`Embedder` interface (`embed(list[str]) -> np.ndarray`, L2-normalised rows) lets
a stronger API embedder be swapped in later; scores are only comparable within
one embedder ("embedder_id" is written into every result file).
"""
from __future__ import annotations

import gzip
import os
import re
from pathlib import Path

import numpy as np

TOKEN_RE = re.compile(r"[a-z0-9]+(?:'[a-z]+)?")
DEFAULT_MODEL_DIR = Path(os.environ.get("HB_MODEL_DIR", Path(__file__).resolve().parents[1] / "models"))


def tokenize(text: str) -> list[str]:
    return TOKEN_RE.findall(text.lower())


class GloveSIFEmbedder:
    embedder_id = "glove-wiki-gigaword-300+SIF(a=1e-3)+brownPC1"

    def __init__(self, model_dir: Path | str = DEFAULT_MODEL_DIR, vocab_limit: int = 400_000, a: float = 1e-3):
        self.model_dir = Path(model_dir)
        self.a = a
        cache = self.model_dir / f"glove300_{vocab_limit}.npz"
        if cache.exists():
            z = np.load(cache, allow_pickle=False)
            words, vecs = list(z["words"]), z["vecs"]
        else:
            words, rows = [], []
            with gzip.open(self.model_dir / "glove-300.gz", "rt", encoding="utf8") as fh:
                fh.readline()  # word2vec header
                for i, line in enumerate(fh):
                    if i >= vocab_limit:
                        break
                    parts = line.rstrip().split(" ")
                    words.append(parts[0])
                    rows.append(np.asarray(parts[1:], dtype=np.float32))
            vecs = np.vstack(rows)
            np.savez(cache, words=np.array(words), vecs=vecs)
        self.index = {w: i for i, w in enumerate(words)}
        self.vecs = vecs.astype(np.float32)
        # GloVe vocabulary is frequency-ranked: Zipf estimate p(rank) = 1/(rank * H_N)
        ranks = np.arange(1, len(words) + 1, dtype=np.float64)
        p = 1.0 / (ranks * np.sum(1.0 / ranks))
        self.weights = (a / (a + p)).astype(np.float32)
        self.pc = self._load_or_fit_pc()

    # -- internals -----------------------------------------------------------
    def _raw(self, text: str) -> np.ndarray:
        ids = [self.index[t] for t in tokenize(text) if t in self.index]
        if not ids:
            return np.zeros(self.vecs.shape[1], dtype=np.float32)
        ids = np.asarray(ids)
        w = self.weights[ids][:, None]
        return (self.vecs[ids] * w).sum(0) / len(ids)

    def _load_or_fit_pc(self) -> np.ndarray:
        path = self.model_dir / "sif_pc_brown.npy"
        if path.exists():
            return np.load(path)
        docs = [d for _, d in load_brown(self.model_dir)]
        X = np.vstack([self._raw(d) for d in docs])
        _, _, vt = np.linalg.svd(X, full_matrices=False)
        pc = vt[0].astype(np.float32)
        np.save(path, pc)
        return pc

    # -- public --------------------------------------------------------------
    def embed(self, texts: list[str]) -> np.ndarray:
        X = np.vstack([self._raw(t) for t in texts]) if texts else np.zeros((0, self.vecs.shape[1]), np.float32)
        X = X - np.outer(X @ self.pc, self.pc)
        n = np.linalg.norm(X, axis=1, keepdims=True)
        n[n == 0] = 1.0
        return X / n


def load_brown(model_dir: Path | str = DEFAULT_MODEL_DIR) -> list[tuple[str, str]]:
    """Return [(category, plain_text)] for the 500 Brown corpus documents."""
    bdir = Path(model_dir) / "brown"
    cats = {}
    for line in (bdir / "cats.txt").read_text().splitlines():
        if line.strip():
            fid, cat = line.split()[:2]
            cats[fid] = cat
    out = []
    for fid, cat in sorted(cats.items()):
        raw = (bdir / fid).read_text(encoding="utf8", errors="ignore")
        words = [tok.rsplit("/", 1)[0] for tok in raw.split()]
        out.append((cat, " ".join(words)))
    return out


class SentenceTransformersEmbedder:
    """Any local sentence-transformers model directory (e.g. BAAI/bge-base-en-v1.5,
    downloaded once). Long texts are split into chunks of `max_chunk_tokens`
    (approx.), embedded, mean-pooled and re-normalised, as the paper does with
    25k-character chunks for the OpenAI embedder."""

    def __init__(self, model_path: str | Path, max_chunk_tokens: int = 512):
        from sentence_transformers import SentenceTransformer
        self.model = SentenceTransformer(str(model_path), device="cpu")
        self.tok = self.model.tokenizer
        # leave room for [CLS]/[SEP]; chunks are cut on the model's own tokenizer so nothing is
        # silently dropped by the encoder's max_seq_length
        self.chunk = min(max_chunk_tokens, self.model.max_seq_length) - 2
        self.embedder_id = f"sentence-transformers:{Path(model_path).name}:chunk{self.chunk}"

    def _chunks(self, text: str) -> list[str]:
        ids = self.tok(text, add_special_tokens=False)["input_ids"]
        if len(ids) <= self.chunk:
            return [text]
        return [self.tok.decode(ids[j:j + self.chunk]) for j in range(0, len(ids), self.chunk)]

    def embed(self, texts: list[str]) -> np.ndarray:
        """Embeds with a per-process cache keyed by text (repeated texts, e.g.
        main turns used by several metrics, are embedded once)."""
        cache = self.__dict__.setdefault("_cache", {})
        todo = [t for t in dict.fromkeys(texts) if t not in cache]
        if len(cache) + len(todo) > 50000:  # bound memory in long simulations
            cache.clear()
            todo = list(dict.fromkeys(texts))
        if todo:
            for t, v in zip(todo, self._embed(todo)):
                cache[t] = v
        if not texts:
            return np.zeros((0, self.model.get_sentence_embedding_dimension()), dtype=np.float32)
        return np.stack([cache[t] for t in texts])

    def _embed(self, texts: list[str]) -> np.ndarray:
        chunks, owner = [], []
        for i, t in enumerate(texts):
            parts = self._chunks(t)
            chunks += parts
            owner += [i] * len(parts)
        V = self.model.encode(chunks, batch_size=32, normalize_embeddings=True, show_progress_bar=False)
        out = np.zeros((len(texts), V.shape[1]), dtype=np.float32)
        np.add.at(out, np.asarray(owner), V)
        n = np.linalg.norm(out, axis=1, keepdims=True)
        n[n == 0] = 1.0
        return out / n


def count_tokens(text: str) -> int:
    """Token estimate (~4 characters per token). The paper used tiktoken cl100k."""
    return max(1, (len(text) + 3) // 4) if text else 0


_EMBEDDER = None


def get_embedder(cfg: dict | None = None):
    """Process-wide embedder chosen by config['embedder'] (GloVe-SIF by default)."""
    global _EMBEDDER
    if _EMBEDDER is None:
        e = (cfg or {}).get("embedder", {"type": "glove_sif"})
        if e["type"] == "sentence_transformers":
            path = Path(e["model_path"])
            if not path.is_absolute():
                path = Path(__file__).resolve().parents[1] / path
            _EMBEDDER = SentenceTransformersEmbedder(path, e.get("max_chunk_tokens", 512))
        else:
            _EMBEDDER = GloveSIFEmbedder()
    return _EMBEDDER
