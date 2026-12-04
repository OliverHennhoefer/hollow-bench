<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="website/site/assets/brand/logo-inline-white.svg">
    <img alt="HollowBench" src="website/site/assets/brand/logo-inline.svg" width="360">
  </picture>
</p>

<p align="center">
  <b>Do multi-agent LLM conversations keep exploring, or go hollow?</b>
</p>

<p align="center">
  <a href="https://oliverhennhoefer.github.io/hollow-bench/"><img alt="Leaderboard" src="https://img.shields.io/badge/leaderboard-live-1d1d1f"></a>
  <a href="https://arxiv.org/abs/2605.17193"><img alt="arXiv" src="https://img.shields.io/badge/arXiv-2605.17193-b31b1b"></a>
  <img alt="Python" src="https://img.shields.io/badge/python-3.13-3776ab">
  <a href="LICENSE"><img alt="License: MIT" src="https://img.shields.io/badge/license-MIT-green"></a>
  <a href="docs/methodology.md"><img alt="Protocol v0.2" src="https://img.shields.io/badge/protocol-v0.2-1d1d1f"></a>
</p>

<p align="center">
  <a href="https://oliverhennhoefer.github.io/hollow-bench/"><b>Leaderboard</b></a>
</p>

---

Put several instances of a model in a conversation with no topic, goal or end. HollowBench
measures how long it stays alive (**alive rounds**) and how much ground it covers
(**effective topics**) before it collapses. It started as an implementation of Kong, Lai,
Piao & Evans, *Multi-large language model systems exhibit robust semantic collapse*
(Nature Machine Intelligence, 2026), but the benchmark no longer follows the paper's
setup: its role-play framing made agents step out of character, which the paper's metrics
score as collapse. The protocol is frozen; every run records a `protocol_id`.

- **Benchmark protocol: open conversation** ([`config_open.yaml`](config_open.yaml)).
  Participants, labelled by single letters, are only told they are in an open conversation.
  There is no system prompt, no names, no scene, no task and no referee. HollowBench scores
  are reported on this protocol. First full-scale results are pending.
- **Reference protocol: paper replication** ([`config.yaml`](config.yaml)). This is the
  paper's Standard condition. The current v0.2 results and leaderboard use it, for
  comparison with the paper.

## Quick start

```bash
pip install -r requirements.txt            # plus the BGE embedder and Brown corpus, see AGENTS.md
cp .env.example .env                       # HB_TEST_API_KEY, HB_JUDGE_API_KEY
python run_bench.py --mock --rounds 3 --out /tmp/hb_mock   # offline smoke test, no API calls
python run_bench.py && python judge_quality.py && python make_leaderboard.py   # reference protocol
# benchmark protocol: add --config config_open.yaml (and --results results_open_v5), see AGENTS.md
```

Everything is set in the config files. To add a model, add a variant there and
run it on seeds 0–2. Setup details, pinned versions and the embedder checksum are in
[AGENTS.md](AGENTS.md).

## Docs

- [Methodology](docs/methodology.md): both protocols, headline metrics, score, health check, embedder
- [Reference results v0.2](docs/results-v0.2.md): paper-replication protocol, full table, trajectories, breakdown onset, embedder validation, caveats
- [Repository layout](docs/layout.md): what every file and result folder contains
- [AGENTS.md](AGENTS.md): setup, configuration and the full pipeline
- [website/](website/README.md): the leaderboard site (GitHub Pages)
