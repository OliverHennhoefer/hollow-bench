# Repository layout

```
config_open.yaml     benchmark protocol (open conversation): every setting, keys by env var name
config.yaml          paper replication (appendix)
hollowbench/         config.py llm.py prompts.py embed.py sim.py metrics.py quality.py
run_bench.py         run simulations (resumable; --mock for offline tests)
judge_quality.py     LLM interval health check -> quality.json per run
validate_embedder.py LLM-judge validation of the embedder -> results/embedder_validation.json
make_leaderboard.py  leaderboard.{png,md,csv}, robustness.md, trajectories.png, metrics.json
tests/               routing, embedder chunking, metric fixtures (Vendi bounds, drift vs movement, cross-run, unigram reference)
tools/               rebuild_memory_vectors.py (resume helper), breakdown_report.py (drop-out onset and survival),
                     make_message_sheet.py + message_agreement.py (blind check of the per-message judge)
models/              reference_*.json (Brown normalisation), topic_anchor_*.json (effective-topics scale); weights are not committed
judge_validation/    messages.json (blind sample), labels_opus.json (second labeller), message_agreement.md
website/             the leaderboard site (static, deployed to GitHub Pages), see website/README.md
results_open_v6/     benchmark results (4 Dec 2026)
    metrics.json  leaderboard.{md,csv,png}  trajectories.png
    runs/<variant>/seed<k>/
        config.json          exact variant, seed, protocol and protocol_id
        events.jsonl.gz      the conversation
        transcript.md.gz     human-readable conversation
        quality.json         judge labels per message and per 10-round interval
results/             paper replication results (appendix, v0.2)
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
