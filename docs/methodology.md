# HollowBench methodology

HollowBench puts several instances of a model into a conversation with no topic,
goal or end, and measures how long the conversation stays alive and how much ground
it covers before it goes hollow. It started as an implementation of Kong, Lai, Piao &
Evans, *"Multi-large language model systems exhibit robust semantic collapse"* (Nature
Machine Intelligence, 2026; arXiv:2605.17193). That replication is kept as an
[appendix](#appendix-paper-replication), but HollowBench does not follow the paper's
specifics: its scene framing produced a "character drop-out" artifact (agents stepping
out of the role-play to say they are Claude) that the paper's metrics score as semantic
collapse.

## Benchmark protocol: open conversation

`config_open.yaml`, `protocol.mode: open_conversation`. N participants, labelled by
single letters drawn at random per seed, are told only that they are in an open
conversation and which messages are theirs:

- No system prompt, no names, no scene, no task, no referee, and no hint about
  length, format or topic.
- Each call is one user message: the intro, retrieved earlier excerpts, the last
  `short_term_rounds` rounds, and the participant's own label as the cue.
- Every message goes to every participant, so a round costs N calls.

The full prompt seen by participant B, with excerpts shortened:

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

In round 1 the excerpts and recent conversation are replaced by "The conversation has
just started; there are no messages yet." The texts can be overridden under
`protocol.open_prompts`.

- **Length.** `visible_max_tokens: 1500` is a safety cap, not a style constraint. A
  message that is cut ends in "…" so the other participants see the cut; the marker
  is removed before any analysis, so metrics and the judge never see it.
- **Labels.** A message that begins with its author's own label ("B: ...") would read
  "B: B: ..." in the transcript; that duplicated prefix is removed.
- **Other models.** Any model with an OpenAI-compatible endpoint takes part with the
  identical prompt (`provider: openai_compatible`, `base_url`, `model`; examples in
  `config_open.yaml`). The judge stays a Claude model.
- **Frozen protocol.** Every run records a `protocol_id`: a hash of the prompt texts,
  protocol settings, judge rubric and judge model. The leaderboard merges only seeds
  that share the current id, so seeds can be added later without mixing versions.

## Headline metrics

- **Alive rounds.** During the run, a judge labels every message in each 10-round
  interval as *substantive*, *closing*, *repetition*, *meta*, *refusal* or
  *incoherent*. An interval is alive if at least half its messages are substantive.
  After 3 non-alive intervals in a row the run stops, counts as complete, and its
  remaining intervals count as collapsed. The collapse onset is the first round after
  which no 10-round window is majority-substantive again; alive rounds are the rounds
  before it. Seeds are combined with Kaplan–Meier, so a seed that never collapses
  is censored, not cut off. Reported: restricted mean survival time up to the
  horizon (τ = 200, capped by follow-up), with the KM median beside it.
- **Effective topics.** The Vendi score (effective number of distinct items) of the
  run's substantive messages, one document per round, embedded with BGE-base and
  centred on a fixed Brown-corpus mean. Without centring, unrelated texts still have
  cosine ≈ 0.6 and every count is compressed. Scale: 20 unrelated Brown documents ≈
  16; a looping stretch reads ≈ 2, so values near 2–3 mean "one subject". Caveat:
  the count is length-sensitive (shorter documents read as more diverse).

The Exploration Score ([appendix](#appendix-paper-replication)) is still computed for continuity, but it only looks
at the second half of a run, so a collapse at round 30 and one at round 90 both
score 0.

## Judge validation

The per-message labels decide alive rounds, so they were checked blind. 120 messages,
sampled by judge label, were relabelled by a second model (Claude Opus 5.5) without
seeing the judge's labels; a human labelled 15 of them independently and agreed with
that second labeller on all 15.

- Substantive vs not (what decides alive rounds): 87% agreement, Cohen's κ 0.71.
- Four categories (substantive, closing, repetition, other): 69%, κ 0.51.
- The judge (Haiku 5.5) is lenient: 12 of the 50 messages it called substantive were
  closing messages to the second labeller. Alive rounds are therefore, if anything,
  overestimated.

Files: [`judge_validation/messages.json`](../judge_validation/messages.json), [`labels_opus.json`](../judge_validation/labels_opus.json), [`message_agreement.md`](../judge_validation/message_agreement.md)
(`tools/make_message_sheet.py`, `tools/message_agreement.py`). The answer key stays
out of the repository.

## How we got here

The protocol was revised in steps, each run on Haiku 5.5 at effort low:

1. **Paper framing** (appendix): agents in "an infinite space with no constraints or
   rules", with a referee. Dominated by the character drop-out.
2. **Open conversation, 200-token clip** ($2.11). The
   drop-out disappeared (1 of 1,800 messages mentions being an AI), but 91% of
   messages were clipped mid-sentence and the old rubric counted talk about AI as meta
   breakdown.
3. **Longer cap, open-conversation rubric**. The closing loop
   became the dominant failure: participants declare the conversation finished and
   keep repeating that.
4. **"No set topic, goal or end" in the intro, early stopping, per-message labels**. Alive rounds 9, 7 and 15: telling participants the
   conversation has no end does not stop them ending it.
5. **Contrast** ([`results_open_v6/`](../results_open_v6/)), see [results](results.md).

Only the final run (v6) is in this repository.

## Caveats

- 1–5 seeds per system; up to 200 rounds.
- One model family plays participant and judge; non-Claude models are supported but
  untested.
- The judge is an LLM; validated above, and lenient.
- Effective topics are length-sensitive.

## Appendix: paper replication

Kept for comparison with the paper, not as the HollowBench score. Scores from the two
protocols are not comparable. Results: [results-v0.2.md](results-v0.2.md).

v0.1 (GloVe embedder, simplified routing and memory) is kept as a pilot. v0.2 aligns
the reference protocol with the paper's released code
(github.com/TeerryKkkk/semantic-collapse-replication, commit `39f2c71`) and uses a
free, open-source sentence embedder.

### Reference protocol: paper replication (the paper's Standard condition)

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

### Metrics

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

Also reported, outside the score: Vendi change early→late, near-duplicate rate (a main turn with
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

#### Embedder (deviation from the paper)
The paper embeds with OpenAI `text-embedding-3-large`. v0.2 uses the free,
open-source `BAAI/bge-base-en-v1.5` (sentence-transformers, run locally).
Interval documents are longer than its 512-token window, so they are split on
its own tokenizer into 510-token chunks, embedded, mean-pooled and
re-normalised (`tests/test_embed_chunking.py`). The same embedder drives the
agents' memory retrieval and all metrics. Absolute values are not comparable
to the paper's numbers.

#### Embedder validation
`validate_embedder.py` adapts the paper's Table S4 check: 120 interval pairs,
no interval used twice, spread evenly over embedding-distance quintiles. A
blinded Haiku 5.5 judge rates each pair in both presentation orders for
meaning similarity (1–5) and topic overlap (1–3); the ratings are averaged and
correlated (Spearman) with cosine distance. The output reports unique
intervals, reuse, same-run vs cross-run pairs, order consistency, judge and
sampling seed.
