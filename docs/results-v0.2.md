# Appendix: paper replication results (v0.2)

These results use the reference protocol (paper replication, `config.yaml`, see the
[methodology appendix](methodology.md#appendix-paper-replication)). They show what the
paper's setup measures and are kept for comparison with the paper. They are not
HollowBench scores; those are in [results.md](results.md).

## Reference run (3 Dec 2026)

Claude Haiku 5.5 at four thinking settings, 3 agents × 200 rounds × 3 seeds
each. 35,900 test-model calls, 0 API errors, $23.03 for the simulations
(test model and referee); plus one Sonnet 5.5 seed ($35.49, 3,122 calls, 0 errors)
plus about $1–2 for the judges.

![leaderboard](../results/leaderboard.png)

| # | Setting | Exploration Score ± SE | leave-one-run-out range | raw (no health check) | broken intervals | judge-flagged repetition | near-duplicate turns | thinking tokens / run | $ / run |
|---|---|---|---|---|---|---|---|---|---|
| 1 | Haiku 5.5 · effort high | 11.8 ± 5.3 | 8.3–17.0 | 32.5 | 17 % | 15 % | 2 % | 417k | 1.75 |
| 2 | Haiku 5.5 · thinking off | 5.9 ± 4.9 | 1.0–8.5 | 44.4 | 37 % | 77 % | 34 % | 0 | 1.70 |
| 3 | Haiku 5.5 · effort medium | 4.7 ± 4.7 | 0.0–7.1 | 48.8 | 42 % | 50 % | 18 % | 186k | 2.05 |
| 4 | Haiku 5.5 · effort low | 0.0 ± 0.0 | 0.0–0.0 | 49.0 | 90 % | 88 % | 31 % | 31k | 2.18 |
| – | Sonnet 5.5 · thinking off (n=1, not ranked) | 0.0 provisional (no cross-run term) | – | 32.3 provisional | 100 % | 100 % | 17 % | 0 | 35.49 |

Sonnet 5.5 (thinking off, Sonnet's `between_tools` mode) was run with the
remaining budget. Only one seed fit: a 200-round seed cost $35.49, mostly
input tokens at $2/MTok. With a single complete seed there is no cross-run
term and no error bar, so it is listed but not ranked. It gets a provisional
score from the same formula without the cross-run term (weights renormalised
over drift, Vendi and novelty): 0.0 with the health check, 32.3 without. More seeds can be
added later (`run_bench.py --variants sonnet-5.5-nothink --seeds 1 2`) and
merge automatically. Its run left the scene within the first 10 rounds and
stayed out for all 200 rounds ("I'm an AI, and so are XNHTQ and VTKGN" by
round 50; "I'm Claude, an AI, answering as myself" from about round 150).
The stronger model breaks the frame sooner, not later.

![trajectories](../results/trajectories.png)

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
| Sonnet 5.5 · thinking off (n=1) | 1/1 | 1 | 1 | 100 % | 0 |

![survival](../results/breakdown_survival.png)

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

- 3 seeds per Haiku setting, 1 for Sonnet 5.5 (unranked).
- 200 rounds, against 1,000 in the paper's main runs.
- One model family plays agent, referee and judge.
- The health check is an LLM judgment, and the ranking depends on it (see
  above).
- Effort `max` was left out for time and cost.
