# AGENTS.md

How to set up, configure and run HollowBench. Commands run from the repo root.
Tested with Python 3.13 on Linux, CPU only.

## Setup

```bash
pip install torch==2.15.0 --index-url https://download.pytorch.org/whl/cpu
pip install -r requirements.txt

# Embedder (required, also for --mock). Scores are only comparable under this exact model.
hf download BAAI/bge-base-en-v1.5 --revision a5beb1e3e68b9ab74eb54cfd186867f64f240e1a \
    --local-dir models/bge-base-en-v1.5
echo "c7c1988aae201f80cf91a5dbbd5866409503b89dcaba877ca6dba7dd0a5167d7  models/bge-base-en-v1.5/model.safetensors" | sha256sum -c

# Brown corpus (reference statistics for the score)
curl -L -o /tmp/brown.zip https://raw.githubusercontent.com/nltk/nltk_data/gh-pages/packages/corpora/brown.zip
python -m zipfile -e /tmp/brown.zip models/

export HF_HUB_OFFLINE=1
```

`models/` is git-ignored except the shipped constants (`models/reference_*.json`, `models/topic_anchor_*.json`). Derived caches such as `models/brown100_*.npy` are rebuilt automatically. Never commit weights.

## Keys

```bash
cp .env.example .env    # fill in HB_TEST_API_KEY (systems under test) and HB_JUDGE_API_KEY (referee + judges)
```

Keys are read only from these env vars (or `.env`). Never put a key in `config.yaml` or commit `.env`.

## Configure

The benchmark protocol (open conversation) is configured in `config_open.yaml`; `config.yaml` is the paper replication, kept as an appendix.

- `test_models.variants`: one leaderboard entry per variant (`id`, `label`, `model`, `thinking`, `effort`). Any OpenAI-compatible endpoint works via `provider: openai_compatible`, `base_url`, `model`, optional `api_key_env` (examples in the file).
- `experiment`: `rounds`, `seeds`, `max_concurrency`, `output_dir`, `budget_usd` (optional spend cap).
- `protocol`, `judge_models`, `embedder`, `scoring`: keep fixed. They define the frozen protocol; every run records a `protocol_id` hash of them, and the leaderboard merges only seeds with the current id.

## Run

```bash
python tests/test_metrics.py && python tests/test_routing.py && python tests/test_embed_chunking.py
python run_bench.py --config config_open.yaml --mock --rounds 3 --variants haiku-5.5-low --seeds 0 --out /tmp/hb_mock   # no API calls

python run_bench.py --config config_open.yaml --variants <id ...> --seeds 0 1 2   # -> results_open_v6/runs/<variant>/seed<k>/
python make_leaderboard.py --config config_open.yaml --results results_open_v6     # -> metrics.json, leaderboard.{md,csv,png}, trajectories.png
```

- The judge runs live during the simulation: it labels every message of each 10-round interval and the run stops after 3 non-alive intervals in a row. Its tokens count toward cost and `budget_usd`, so `HB_JUDGE_API_KEY` is needed for `run_bench.py`.
- Runs are resumable: rerun the same command. Extra seeds merge automatically. `make_leaderboard.py` caches metrics in `<results>/.metrics_cache/` (do not commit). `python tools/rebuild_memory_vectors.py` speeds up a resume (its `memvec_*.npz` files are scratch, do not commit).
- Shipped constants: `models/reference_*.json` (Brown normalisation) and `models/topic_anchor_*.json` (effective-topics scale). Delete them only if you change the embedder.
- Cost in the 4 Dec 2026 run: about $0.11 per seed for Haiku 5.5 (thinking off or low), $0.25 on effort high, $2.83 for Sonnet 5.5, $7.11 for Opus 5.5 at effort low (stopped at round 52 by the $7 cap).

Paper replication (appendix): `python run_bench.py && python judge_quality.py && python validate_embedder.py && python make_leaderboard.py` with the default `config.yaml`, writing to `results/`.

## Add a model

Add a variant under `test_models.variants` in `config_open.yaml`, run it on seeds 0, 1, 2, then `make_leaderboard.py`. Do not change the protocol, judge, embedder or scoring.

## Website

```bash
cd website
python scripts/build_data.py --results ../results_open_v6 --version 2026-12-04 --status final --label "Open conversation, 4 Dec 2026" --featured haiku-5.5-high/0
python scripts/build_pages.py
cd site && python -m http.server 8000
```

Pushing to `main` deploys `website/site/` to GitHub Pages (`.github/workflows/pages.yml`).

## Do not commit

`.env`, `models/`, `results*/.metrics_cache/`, `results*/runs/*/seed*/{state.json,calls.jsonl*,events.jsonl,transcript.md}`, `memvec_*.npz`. Compact copies (`*.jsonl.gz`, `*.md.gz`) are what the repo keeps.
