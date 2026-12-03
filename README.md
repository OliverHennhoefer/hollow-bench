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
  <a href="LICENSE"><img alt="License: MIT" src="https://img.shields.io/badge/code-MIT-green"></a>
  <a href="https://creativecommons.org/licenses/by/4.0/"><img alt="Data: CC BY 4.0" src="https://img.shields.io/badge/data-CC%20BY%204.0-lightgrey"></a>
  <a href="https://github.com/OliverHennhoefer/hollow-bench/actions/workflows/pages.yml"><img alt="Site build" src="https://img.shields.io/github/actions/workflow/status/OliverHennhoefer/hollow-bench/pages.yml?branch=main&label=site"></a>
</p>

---

Three agents share an empty world with no task, for 200 rounds. HollowBench measures whether
their conversation keeps moving into new territory, or collapses semantically while the
wording keeps changing. It implements the protocol of Kong, Lai, Piao & Evans,
*Multi-large language model systems exhibit robust semantic collapse* (Nature Machine
Intelligence, 2026), as a reproducible harness with a leaderboard.

**Exploration Score** (0–100) = late-run drift, cross-run diversity, utterance Vendi and
novelty, each normalised by a fixed Brown-corpus constant. Intervals an LLM judge flags as
broken (refusal loops, out-of-character breakdowns, incoherence) count as zero.

## Leaderboard · v0.2

| # | System | Exploration Score | Raw (no health check) | Broken intervals |
|---|---|---|---|---|
| 1 | Claude Haiku 5.5 · effort high | **11.8** ± 5.3 | 32.5 | 17 % |
| 2 | Claude Haiku 5.5 · thinking off | **5.9** ± 4.9 | 44.4 | 37 % |
| 3 | Claude Haiku 5.5 · effort medium | **4.7** ± 4.7 | 48.8 | 42 % |
| 4 | Claude Haiku 5.5 · effort low | **0.0** ± 0.0 | 49.0 | 90 % |

3 agents × 200 rounds × 3 seeds per system. ± is the jackknife SE over runs.

- **The collapse reproduces.** Utterance Vendi falls from about 0.12 to 0.06–0.08 by round 200 while vocabulary keeps growing.
- **The main failure is a character break.** In 8 of 12 runs the agents leave the scene
  ("I'm Claude, stepping out of this roleplay") and never come back.
- **The health check decides the ranking.** Without it the order reverses; with three seeds,
  only "effort low is worst" is robust.

Full results, figures and caveats: [docs/results-v0.2.md](docs/results-v0.2.md) ·
interactive site: [oliverhennhoefer.github.io/hollow-bench](https://oliverhennhoefer.github.io/hollow-bench/)

## Quick start

```bash
pip install -r requirements.txt            # plus the BGE embedder and Brown corpus, see AGENTS.md
cp .env.example .env                       # HB_TEST_API_KEY, HB_JUDGE_API_KEY
python run_bench.py --mock --rounds 3 --out /tmp/hb_mock   # offline smoke test, no API calls
python run_bench.py && python judge_quality.py && python make_leaderboard.py
```

Everything is set in [`config.yaml`](config.yaml). To add a model, add a variant there and
run it on seeds 0–2. Setup details, pinned versions and the embedder checksum are in
[AGENTS.md](AGENTS.md).

## Docs

- [Methodology](docs/methodology.md): protocol vs. the paper, metrics, score, health check, embedder
- [Results v0.2](docs/results-v0.2.md): full table, trajectories, breakdown onset, embedder validation, caveats
- [Repository layout](docs/layout.md): what every file and result folder contains
- [AGENTS.md](AGENTS.md): setup, configuration and the full pipeline
- [website/](website/README.md): the leaderboard site (GitHub Pages)

## Citation

Cite HollowBench via [`CITATION.cff`](CITATION.cff), together with the paper it builds on:

```bibtex
@article{kong2026collapse,
  title   = {Multi-large language model systems exhibit robust semantic collapse},
  author  = {Kong and Lai and Piao and Evans},
  journal = {Nature Machine Intelligence},
  year    = {2026},
  note    = {arXiv:2605.17193}
}
```

## License

Code: [MIT](LICENSE). Results (`results/`, `website/site/data/`): CC BY 4.0. Agent and referee
prompts come from [semantic-collapse-replication](https://github.com/TeerryKkkk/semantic-collapse-replication)
(MIT); see [NOTICE](NOTICE).
