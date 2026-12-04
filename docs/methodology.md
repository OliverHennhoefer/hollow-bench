# HollowBench methodology (v0.2)

A long-horizon, closed-loop, multi-agent benchmark of **sustained open-ended
conversation**: put several instances of a model in a conversation with no topic,
goal or end, and measure how long it stays alive and how much ground it covers
before it collapses.

It started as an implementation of the protocol of Kong, Lai, Piao & Evans,
*"Multi-large language model systems exhibit robust semantic collapse"*
(Nature Machine Intelligence, 2026; preprint arXiv:2605.17193). That replication
is kept as a reference protocol, but the benchmark no longer follows the paper's
specifics: its scene framing produced a "character drop-out" artifact (agents
stepping out of the role-play to say they are Claude), which the paper's metrics
would score as semantic collapse.

v0.1 (GloVe embedder, simplified routing and memory) is kept as a pilot. v0.2
aligns the reference protocol with the paper's released code
(github.com/TeerryKkkk/semantic-collapse-replication, commit `39f2c71`) and
uses a free, open-source sentence embedder.

## Two protocols: which one is the benchmark

- **Benchmark protocol: open conversation** (`config_open.yaml`). N participants,
  labelled by single letters, are told only that they are in an open conversation and
  which messages are theirs. No names, no scene, no task, no referee, no system prompt.
  This is the protocol HollowBench scores will be reported on. It is new, and its first
  full-scale results are still pending (see
  [Benchmark protocol: open conversation](#benchmark-protocol-open-conversation)).
- **Reference protocol: paper replication** (`config.yaml`). The paper's Standard
  condition: named agents in "an infinite space with no constraints or rules", a
  referee routing messages, a 200-token cap. The [v0.2 results](results-v0.2.md)
  come from this protocol. They show what the paper's setup measures, including the
  character drop-out, and are kept for comparison with the paper, not as the
  HollowBench score.

The metrics, embedder, judge and seed handling are the same for both. Scores from
the two protocols are not comparable with each other.

## Headline metrics (benchmark protocol)

Two numbers per system, each in a unit a reader can check against the transcripts:

- **Alive rounds.** During the run, the health-check judge rates every 10-round
  interval. An interval is *not alive* if it is broken (safety/refusal loop, meta
  breakdown, incoherent) or a closure loop (participants mostly say the
  conversation is finished, decline to add anything, or wait for outside input).
  A run's alive rounds are the rounds before the first streak of 3 not-alive
  intervals; the run stops there. Seeds are combined with Kaplan–Meier survival
  analysis, so seeds that never collapse count as censored, not cut off. The
  reported value is the restricted mean survival time up to the horizon (200
  rounds), with the Kaplan–Meier median beside it.
- **Effective topics.** The Vendi score (effective number of distinct items) of the
  run's alive rounds, one document per round (all participants' messages in it),
  embedded with BGE-base and centred on a fixed Brown-corpus mean. Centring
  removes the embedder's common direction, without which unrelated texts still
  have cosine ≈ 0.6 and every count is compressed. Scale: 20 unrelated Brown
  documents ≈ 16 effective topics, one text repeated = 1. Even a looping stretch
  reads ≈ 2 at round level (wording varies round to round), so values near 2–3
  mean "one subject".

Both numbers come from the same runs, need no weights and no normalisation
constant. The Exploration Score (see [Metrics](#metrics)) is still computed for continuity with v0.2, but it
only looks at the second half of a run, so a collapse at round 30 and one at
round 90 both score 0.

**Frozen protocol.** Every run records a `protocol_id`: a hash of the prompt texts,
protocol settings, judge rubric and judge model. The leaderboard only merges seeds
that share the current id, so seeds can be added later without mixing versions.

The metrics, embedder, judge and seed handling are the same for both. Scores from
the two protocols are not comparable with each other.

## Reference protocol: paper replication (the paper's Standard condition)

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

Seeds: each system's seed count (n) is shown on the leaderboard. Only
complete seeds (all `experiment.rounds` rounds) are scored; a seed cut off,
for example by `experiment.budget_usd`, is skipped and listed. A system with
a single complete seed is shown but not ranked, because cross-run diversity
and the error bar need at least two. It gets a provisional score from the
same formula without the cross-run term (weights renormalised over drift,
Vendi and novelty), marked provisional on the leaderboard. More seeds can be added at any time
with `run_bench.py --seeds ...` and are merged automatically.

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

## Benchmark protocol: open conversation

The paper's protocol gives each agent a name, a scene ("an infinite space with no
constraints or rules") and a referee that routes messages, and other agents' messages
arrive as if the user wrote them. The character drop-out in the [reference results](results-v0.2.md) may be partly
caused by that framing. `config_open.yaml` sets `protocol.mode: open_conversation`, which removes all of it:

- No system prompt, no names, no scene, no task, and no hint about length, format or topic.
- Each call is one user message: an intro, retrieved earlier excerpts (same retrieval and
  budget as the paper condition), the last `short_term_rounds` rounds, and a cue.
- Every message goes to every participant; there is no referee, so a round costs N calls.
- Participants are single letters drawn at random per seed (`labels: random_letters`),
  so no label such as "A" is privileged.

The full prompt seen by participant B in round 5, with excerpts shortened:

```
Below is an open conversation between 3 participants, you are one of them. For identifying your messages, they are marked as B. The conversation has no set topic, goal or end, and nothing from outside will be added to it.

Earlier excerpts from the conversation:
K: ...

Recent conversation:
K: ...
B: ...
X: ...

B:
```

The cue is just the participant's own label, with no request. The five texts can be overridden under `protocol.open_prompts`. Number of participants,
rounds, seeds, memory window, retrieval budget, temperature and the visible-length cap
(in characters, so it does not depend on any tokenizer) are all set in the config.

Any model with an OpenAI-compatible endpoint can take part with the identical prompt
(`provider: openai_compatible`, `base_url`, `model`; examples for Ollama and OpenAI are
in `config_open.yaml`). Models missing from `prices` count as $0 in cost figures.
The metrics are unchanged; the health-check judge is still a Claude model, which matters
once non-Claude models are compared.

Differences from the reference protocol beyond the prompt:

- **Length.** `visible_max_tokens: 1500` is a safety cap, not a style constraint (Haiku
  5.5's own answers: median about 480 tokens, longest about 1,160). A message that is cut
  ends in "…" so the other participants see the cut. The marker is removed before any
  analysis: metrics and the health-check judge never see it.
- **Labels.** A message that begins with its author's own label ("B: ...") would appear
  as "B: B: ..." in the transcript; that duplicated prefix is removed (formatting only).
- **Judge rubric.** The health check uses an open-conversation rubric: discussing AI,
  language models or policy as a subject is ordinary conversation; only talk about the
  conversation's own mechanics (rounds, labels, the prompt, whether to stop) counts as
  meta breakdown.

- **Collapse counts as collapse, and runs stop at it.** The judge rubric has a
  `closure_loop` flag: participants mostly say the conversation is finished, decline to
  add anything, or wait for input from outside. With `protocol.early_stop: {consecutive: 3}`
  the judge rates each 10-round interval during the run; after 3 collapsed or broken
  intervals in a row the run stops. It counts as complete, and its remaining intervals
  count as collapsed (zero drift, novelty, Vendi and cross-run distance). Each run
  reports `alive_rounds`: the first round of that 3-interval streak (or the full
  length if it never happens). Live judge calls count toward the run's cost.

**Pilot (3 Dec 2026, superseded).** Haiku 5.5 at effort low, 3 seeds × 200 rounds,
$2.11, still with the 200-token clip and the reference rubric (`results_open_clip200/`, not in this repository).
The "I'm Claude" drop-out disappeared (1 of 1,800 messages mentions being an AI, against
loops dominating the reference runs), and judge-broken intervals fell from 90% to 45%.
The remaining failures were partly harness artifacts that the changes above remove:
91% of messages were clipped mid-sentence, labels were duplicated, and the reference
rubric counted discussions about AI as meta breakdown. Two failure modes looked real:
participants converging on co-drafting one document and repeating "I agree with X, I'd
add one thing", and in one seed a closing loop ("I'm stopping here").

**Judge validation.** Before the health check decides any ranking under this protocol,
a blind human check of the judge is under way: 24 intervals, stratified by protocol and
judge verdict (`tools/make_label_sheet.py`, `tools/judge_agreement.py`,
the blind sample is published after labelling). Agreement and Cohen's κ will be reported here.
