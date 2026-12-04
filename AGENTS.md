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

Everything is in `config.yaml`:

- `test_models.variants`: one leaderboard entry per variant (`id`, `label`, `model`, `thinking`, `effort`).
- `experiment`: `rounds`, `seeds`, `max_concurrency`, `output_dir`, `budget_usd` (optional spend cap; cut-off seeds are skipped when scoring).
- `judge_models`, `embedder`, `protocol`, `scoring`: keep fixed so results stay comparable with the published leaderboard.

## Run

```bash
python tests/test_metrics.py && python tests/test_routing.py && python tests/test_embed_chunking.py
python run_bench.py --mock --rounds 3 --variants haiku-5.5-low --seeds 0 --out /tmp/hb_mock   # no API calls

python run_bench.py                      # all variants x seeds -> results/runs/<variant>/seed<k>/
python judge_quality.py                  # health check -> quality.json per run
python validate_embedder.py              # -> results/embedder_validation.json
python make_leaderboard.py               # -> results/metrics.json, leaderboard.{md,csv,png}, robustness.md, trajectories.png
```

- Subsets: `run_bench.py --variants <id ...> --seeds <k ...> --rounds N`.
- Runs are resumable: rerun the same command. Extra seeds merge into the leaderboard automatically; a system with one complete seed is listed unranked. `make_leaderboard.py` caches metrics in `results/.metrics_cache/` (do not commit). `python tools/rebuild_memory_vectors.py` speeds up a resume (its `memvec_*.npz` files are scratch, do not commit).
- Brown reference constants ship in `models/reference_*.json`; delete that file only if you change the embedder (recomputing takes about 1 h on 4 CPUs).
- One 200-round run (one variant, one seed) cost about $2 with Claude Haiku 5.5 in v0.2.

## Add a model

Add a variant under `test_models.variants` (Anthropic, or any OpenAI-compatible endpoint via `provider: openai_compatible`, `base_url`, `model`, optional `api_key_env`; examples in `config_open.yaml`), run it on seeds 0, 1, 2 at 200 rounds, then `judge_quality.py` and `make_leaderboard.py`. Do not change judges, embedder, protocol or weights.

## Benchmark protocol: open conversation

HollowBench scores are reported on this protocol; `config.yaml` is the reference protocol (paper replication). `config_open.yaml` switches to `protocol.mode: open_conversation` (no system prompt, names, scene or referee; random single-letter labels) and writes to `results_open_v5/`. Pass it to every step, e.g. `python run_bench.py --config config_open.yaml`, then `judge_quality.py` and `make_leaderboard.py` with `--config config_open.yaml --results results_open_v5`. With `protocol.early_stop` the judge also runs live during the simulation (its tokens count toward cost and `budget_usd`), so `HB_JUDGE_API_KEY` is needed for `run_bench.py` too. See `docs/methodology.md`.

## Website

```bash
cd website
python scripts/build_data.py --results ../results --version v0.2 --status final --featured haiku-5.5-high/1
python scripts/build_pages.py
cd site && python -m http.server 8000
```

Pushing to `main` deploys `website/site/` to GitHub Pages (`.github/workflows/pages.yml`).

## Do not commit

`.env`, `models/`, `results*/.metrics_cache/`, `results*/runs/*/seed*/{state.json,calls.jsonl*,events.jsonl,transcript.md}`, `memvec_*.npz`. Compact copies (`*.jsonl.gz`, `*.md.gz`) are what the repo keeps.
