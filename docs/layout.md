# Repository layout

```
config.yaml          every setting (rounds, seeds, thinking levels, keys by env var, embedder, weights)
hollowbench/         config.py llm.py prompts.py embed.py sim.py metrics.py quality.py
run_bench.py         run simulations (resumable; --mock for offline tests)
judge_quality.py     LLM interval health check -> quality.json per run
validate_embedder.py LLM-judge validation of the embedder -> results/embedder_validation.json
make_leaderboard.py  leaderboard.{png,md,csv}, robustness.md, trajectories.png, metrics.json
tests/               routing, embedder chunking, metric fixtures (Vendi bounds, drift vs movement, cross-run, unigram reference)
tools/               rebuild_memory_vectors.py (resume helper), breakdown_report.py (drop-out onset and survival)
models/              reference_*.json: Brown normalisation constants for the BGE embedder (weights are not committed)
website/             the leaderboard site (static, deployed to GitHub Pages), see website/README.md
results/             v0.2 results
    metrics.json  leaderboard.{md,csv,png}  robustness.md  trajectories.png  embedder_validation.json
    breakdown.md  breakdown_survival.png
    runs/<variant>/seed<k>/
        config.json          exact variant, referee, seed, protocol, prompt templates
        events.jsonl.gz      the conversation: every utterance and reaction, with referee labels and recipients
        transcript.md.gz     human-readable conversation
        quality.json         health-check labels per 10-round interval
```

A run also writes `calls.jsonl` (every API call with full prompts) and
`state.json` (resume checkpoint). They are large and not committed.
