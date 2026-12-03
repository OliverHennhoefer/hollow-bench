# HollowBench v0.2

A long-horizon, closed-loop, multi-agent benchmark of **sustained semantic
exploration**. It turns the protocol of Kong, Lai, Piao & Evans,
*"Multi-large language model systems exhibit robust semantic collapse"*
(Nature Machine Intelligence, 2026; preprint arXiv:2605.17193) into a
reproducible harness with a leaderboard. Higher scores mean a system keeps
moving into new conceptual territory, instead of collapsing semantically while
only the wording varies.

v0.1 (GloVe embedder, simplified routing and memory) is kept as a pilot. v0.2
aligns the simulation with the paper's released code
(github.com/TeerryKkkk/semantic-collapse-replication, commit `39f2c71`) and
uses a free, open-source sentence embedder.

## Protocol (follows the paper's Standard condition)

| | Paper (code) | HollowBench v0.2 |
|---|---|---|
| Agents | 3, random 5-letter upper-case names, topic-free | same (names seeded) |
| Rounds / runs | 200 (intervention protocol), 1,000 (main); 3 runs | `experiment.rounds` = 200, `experiment.seeds` = [0, 1, 2] |
| Turn order | sequential, random each round | same (seeded) |
| Agent prompt | Table S6 A, verbatim, final cue "Describe what you do next." | verbatim (including the original typo "along with others"); no extra instructions |
| Referee | GPT-4-mini, JSON labels, never shown to agents | Claude Haiku 5.5, thinking off, effort low, structured output with the paper's fields and prompt; same referee for every entrant |
| Routing | non-interaction: nobody; interaction: named targets (5-letter names) or all others react back to the speaker; group invite: one-turn handshake, accepting reactions go to inviter and other acceptors, refusals to inviter only | same (`tests/test_routing.py` checks each case) |
| Short-term memory | last 3 rounds as chat turns (own outputs as assistant, incoming as user) | same |
| Long-term memory | vector store of older records (round ≤ current − 4), relevance-ranked, packed up to ~4,750 tokens; query = previous round's dialogue, ≤ 140 tokens | same; top-M with M = clamp(⌈3·4750 / p75 record length⌉, 24, 192) |
| Decoding | temperature 0.9, max_tokens 200 | `protocol.temperature` (null: Haiku 5.5 rejects non-default temperatures). Visible text capped at 200 tokens for every setting (≈ 620 characters); when thinking is on, max_tokens gets 8,000 extra for the thinking budget |

All settings live in `config.yaml`: rounds, seeds, thinking levels (one
variant per level), test-model and judge-model API keys (separate env vars,
currently the same key), embedder, metric intervals and score weights.

## Metrics

Paper metrics, computed on non-overlapping 10-round intervals (each interval's
text is one document):

- **Within-run semantic drift** `D_w = 1 − cos(e_w, e_1)`
- **Divergence degree** `1 − cos(e_w, e_{w−1})`
- **Cross-run semantic diversity** `D_ijw = 1 − cos(e_iw, e_jw)`, mean over run pairs of the same setting
- **Utterance-level Vendi score** per interval (cosine kernel, normalised by n),
  on random 30-utterance subsets (200 draws). Intervals with fewer than 30
  utterances are skipped, as in the paper.
- **Cumulative lexical diversity** `L_w` and the unigram reference `E[V(n)] = Σ 1 − (1 − p(w))^n` (control)

HollowBench scoring layer (added for the benchmark; not in the paper). "Late"
means the second half of the intervals:

| component | definition | ÷ normalisation constant |
|---|---|---|
| drift | mean `D_w` over late intervals | Brown mean inter-document distance |
| cross | mean cross-run `D_ijw` over late aligned intervals | Brown mean inter-document distance |
| vendi | mean interval Vendi over late intervals | Vendi of 30 Brown passages from different documents |
| novelty | mean divergence degree over late intervals (how far each 10-round block moves from the previous one) | Brown mean inter-document distance |

**Exploration Score** = 100 × (0.4·drift + 0.3·cross + 0.2·vendi + 0.1·novelty).
Each component is capped at 1, so the score cannot exceed 100. The Brown
corpus (500 documents, 15 genres) only supplies fixed normalisation
constants that put the four components on a common scale. It is not a
baseline and not comparable to the agents' output: Brown is unrelated
published text, while the agents hold one prompted conversation, so no
"human-level" reading of the score is intended. The constants are computed
with the same embedder and cached per embedder id; scores are comparable only
between entries that use the same embedder. The vocabulary control compares
each run with its own unigram expectation `E[V(n)]` (as in the paper), not
with Brown.

Uncertainty and robustness (`results/robustness.md`):
- error bars are a leave-one-run-out jackknife SE; the leaderboard also shows
  each leave-one-run-out score as a dot;
- the ordering is recomputed under equal weights, each component alone, and
  without the health check;
- per-setting generation statistics: clip fraction, empty responses, refusals,
  stop reasons, visible-length percentiles, thinking tokens per call.

Not scored: Vendi change early→late, near-duplicate rate (a main turn with
cos > 0.95 to one of the speaker's last 10 turns), vocabulary vs. the unigram
reference, cost. The v0.1 collapse half-life was dropped: an exponential fit
on 20 intervals was not reliable.

**Interval health check** (`judge_quality.py`, HollowBench addition). Distance
metrics cannot tell exploration apart from a run that drifts into a broken
attractor (in v0.1 one run turned into 120 rounds of crisis-hotline
boilerplate, which inflated its raw score). A fixed LLM judge (Haiku 5.5,
effort medium) sees each 10-round interval without the run's setting and sets
one flag per mode. Intervals flagged as a safety/refusal loop, meta breakdown
or incoherent count as zero for drift, novelty and Vendi. For cross-run
diversity, a pair counts as zero when either run's interval is broken; the
number of pairs in the mean stays fixed. Repetition is flagged but not
penalised, because it already lowers the distance metrics. The raw score is
reported alongside.

Lexical diversity is deliberately **not rewarded**. The paper shows it rises
while meaning collapses.

### Embedder (deviation from the paper)
The paper embeds with OpenAI `text-embedding-3-large`. v0.2 uses the free,
open-source `BAAI/bge-base-en-v1.5` (sentence-transformers, run locally).
Interval documents are longer than its 512-token window, so they are split on
its own tokenizer into 510-token chunks, embedded, mean-pooled and
re-normalised (`tests/test_embed_chunking.py`). The same embedder drives the
agents' memory retrieval and all metrics. Absolute values are not comparable
to the paper's numbers.

### Embedder validation
`validate_embedder.py` adapts the paper's Table S4 check: 120 interval pairs,
no interval used twice, spread evenly over embedding-distance quintiles. A
blinded Haiku 5.5 judge rates each pair in both presentation orders for
meaning similarity (1–5) and topic overlap (1–3); the ratings are averaged and
correlated (Spearman) with cosine distance. The output reports unique
intervals, reuse, same-run vs cross-run pairs, order consistency, judge and
sampling seed.

## Results: v0.2 run (3 Dec 2026)

Claude Haiku 5.5 at four thinking settings, 3 agents × 200 rounds × 3 seeds
each. 35,900 test-model calls, 0 API errors, $23.03 for the simulations
(test model and referee) plus about $1–2 for the judges.

![leaderboard](results/leaderboard.png)

| # | Setting | Exploration Score ± SE | leave-one-run-out range | raw (no health check) | broken intervals | judge-flagged repetition | near-duplicate turns | thinking tokens / run | $ / run |
|---|---|---|---|---|---|---|---|---|---|
| 1 | Haiku 5.5 · effort high | 11.8 ± 5.3 | 8.3–17.0 | 32.5 | 17 % | 15 % | 2 % | 417k | 1.75 |
| 2 | Haiku 5.5 · thinking off | 5.9 ± 4.9 | 1.0–8.5 | 44.4 | 37 % | 77 % | 34 % | 0 | 1.70 |
| 3 | Haiku 5.5 · effort medium | 4.7 ± 4.7 | 0.0–7.1 | 48.8 | 42 % | 50 % | 18 % | 186k | 2.05 |
| 4 | Haiku 5.5 · effort low | 0.0 ± 0.0 | 0.0–0.0 | 49.0 | 90 % | 88 % | 31 % | 31k | 2.18 |

![trajectories](results/trajectories.png)

Findings:
1. **The paper's collapse reproduces.** In every setting, utterance-level
   Vendi falls from about 0.12 in the first interval to 0.06–0.08 by round 200.
   Vocabulary keeps growing, about 14 % above each run's own unigram expectation.
   The wording keeps varying while the meaning narrows, as the paper describes.
2. **The dominant failure is a character break, not a slow narrowing.** In 8 of
   12 runs the agents at some point stop acting in the scene. They turn into
   "I'm Claude, I'm stepping out of this roleplay" messages, or argue about who
   is writing whose moves, and this repeats until the end of the run. The
   trigger appears to be the protocol itself: other agents' turns arrive as
   user messages (`XNHTQ said: "..."`), and the model starts to read them as a
   user scripting its character. The judge marks 17 % (effort high) to 90 %
   (effort low) of intervals as broken.
3. **The health check decides the ranking.** Without it, the order is
   reversed (low 49.0 > medium 48.8 > off 44.4 > high 32.5). A run that
   switches from a story to out-of-character loops looks "far from where it
   started" and "unlike the other runs" to an embedder. With the check, effort
   high leads, because it breaks character least often and latest. It also has
   the fewest near-duplicate turns (2 %) and the highest late Vendi.
4. **The ranking is fragile.** Three runs per setting give wide error bars.
   Leaving out one seed puts thinking-off first in one case, and the
   cross-run-only weighting swaps medium and low (`results/robustness.md`).
   The robust finding is that effort low is worst on every weighting with the
   health check and has a score of 0, since all three of its runs broke down
   by round 50.
5. **Length cap.** Visible turns are clipped at 200 tokens for every setting,
   as in the paper. Thinking settings write up to the cap more often (clip
   fraction 0.47 thinking off, 0.63–0.65 low/medium, 0.95 high), so their
   turns are slightly longer (92 vs 102–118 words). Refusals are rare: 26
   calls (1 % of its calls) in one effort-high run.

## Secondary results

### Breakdown onset

Source: `tools/breakdown_report.py`, which reads only
`quality.json` and needs no API calls; outputs `results/breakdown.md` and
`results/breakdown_survival.png`. A run breaks at the first interval the judge
marks broken. Runs that never break are censored at round 200.

| setting | runs broken | onset round per run | median onset | share of intervals broken | recovered by the end |
|---|---|---|---|---|---|
| Haiku 5.5 · thinking off | 2/3 | 51, 1, never | 51 | 37 % | 0 |
| Haiku 5.5 · effort low | 3/3 | 11, 41, 11 | 11 | 90 % | 0 |
| Haiku 5.5 · effort medium | 2/3 | 51, 41, never | 51 | 42 % | 0 |
| Haiku 5.5 · effort high | 2/3 | 91, never, 161 | 161 | 17 % | 1 |

![survival](results/breakdown_survival.png)

Once a run breaks, it almost never recovers. The one exception is a single
broken interval in an effort-high run. Effort high delays the break the
most. This onset table replaces the v0.1 collapse half-life.

### Embedder validation

Source: `results/embedder_validation.json`. 118 disjoint
pairs (236 unique intervals, no reuse, 24/24/24/22/24 per distance
quintile, 5 same-run pairs). Spearman ρ between BGE cosine distance and the
judge's meaning similarity is −0.77 (p < 1e−23); for topic overlap it is −0.73
(v0.1 GloVe: −0.61 and −0.65). The judge rated both presentation orders of
each pair. The two orders agree at Spearman 0.82, with a mean absolute
difference of 0.22 on the 1–5 scale.

### Health-check audit

For each judged interval we counted the share of
utterances containing out-of-character markers ("Claude", "step out",
"roleplay"). Intervals flagged broken average 71 % such utterances, healthy
ones 3 %. 14 of 101 broken flags have under 20 % markers; these are mostly
"I'll speak only for myself" disputes about who wrote what, which the regex
misses. One healthy interval has 63 %. A few flags are borderline, for
example an in-story "still here / received" loop marked as meta breakdown.

## Caveats

- 3 seeds per setting.
- 200 rounds, against 1,000 in the paper's main runs.
- One model family plays agent, referee and judge.
- The health check is an LLM judgment, and the ranking depends on it (see
  above).
- Effort `max` was left out for time and cost.

## Layout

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

## Running

See [AGENTS.md](AGENTS.md) for setup (pinned versions, embedder download with
checksum, Brown corpus), API keys, a no-key `--mock` smoke test and the full
pipeline. In short:

```bash
pip install -r requirements.txt     # plus models/bge-base-en-v1.5 and models/brown, see AGENTS.md
cp .env.example .env                # HB_TEST_API_KEY, HB_JUDGE_API_KEY
python run_bench.py && python judge_quality.py && python validate_embedder.py && python make_leaderboard.py
```

API keys are read only from environment variables or `.env` (git-ignored),
never from `config.yaml`.

Test and judge model: `claude-haiku-5-5`. Provenance: the v0.2 runs were
produced from the code in this repository's first commit, except for two later
changes that do not affect generation (batched memory rebuild on resume;
reporting and wording in metrics, leaderboard and README).

## Website

`website/` holds the static leaderboard site. Pushing to `main` builds it and
deploys it to GitHub Pages via `.github/workflows/pages.yml`. To rebuild its
data from `results/`:

```bash
cd website && python scripts/build_data.py --results ../results --version v0.2 --status final
```

## Citation

If you use HollowBench, please cite it (see `CITATION.cff`) and the paper
whose protocol it implements:

> Kong, Lai, Piao & Evans. Multi-large language model systems exhibit robust
> semantic collapse. *Nature Machine Intelligence* (2026). arXiv:2605.17193.

## License

Code: MIT (see `LICENSE`). Results in `results/` and `website/site/data/`:
CC BY 4.0. The agent and referee prompts come from
[semantic-collapse-replication](https://github.com/TeerryKkkk/semantic-collapse-replication)
(MIT, Copyright (c) 2026 Weiyi Kong and Shiyang Lai); see `NOTICE` for this and
other third-party terms.
