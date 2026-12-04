<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="website/site/assets/brand/logo-inline-white.svg">
    <img alt="HollowBench" src="website/site/assets/brand/logo-inline.svg" width="360">
  </picture>
</p>

<p align="center">
  <b>Left alone together, assistant models don't drift into semantic collapse. They wrap up.</b>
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

HollowBench puts several instances of a model into a conversation with no topic, goal or
end, and measures how long it stays alive (**alive rounds**) and how much ground it covers
(**effective topics**) before it goes hollow. In every run so far the participants agree
the conversation has reached a natural close, thank each other, and keep saying so. More
thinking delays that point; it does not remove it.

It started as an implementation of Kong, Lai, Piao & Evans, *Multi-large language model
systems exhibit robust semantic collapse* (Nature Machine Intelligence, 2026). That
replication is kept as an appendix, but the paper's role-play framing made agents step out
of character, which its metrics score as collapse, so HollowBench uses an open
conversation instead.

## Quick start

```bash
pip install -r requirements.txt            # plus the BGE embedder and Brown corpus, see AGENTS.md
cp .env.example .env                       # HB_TEST_API_KEY, HB_JUDGE_API_KEY
python run_bench.py --config config_open.yaml --mock --rounds 3 --out /tmp/hb_mock   # offline smoke test
python run_bench.py --config config_open.yaml --variants <id> --seeds 0 1 2
python make_leaderboard.py --config config_open.yaml --results results_open_v6
```

Everything is set in [`config_open.yaml`](config_open.yaml) (the paper replication uses
[`config.yaml`](config.yaml)). To add a model, add a variant there, including any
OpenAI-compatible endpoint. Setup details, pinned versions and the embedder checksum are
in [AGENTS.md](AGENTS.md).

## Docs

- [Results](docs/results.md): alive rounds and effective topics per system
- [Methodology](docs/methodology.md): protocol, headline metrics, judge validation, how the protocol evolved
- [Appendix: paper replication](docs/results-v0.2.md): reference protocol results, breakdown onset, embedder validation
- [Repository layout](docs/layout.md): what every file and result folder contains
- [AGENTS.md](AGENTS.md): setup, configuration and the full pipeline
- [website/](website/README.md): the leaderboard site (GitHub Pages)
