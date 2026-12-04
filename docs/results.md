# HollowBench results (4 Dec 2026)

**Left alone together, assistant models don't drift into semantic collapse. They wrap up.**
In every run so far the participants agree that the conversation has reached a natural
close, thank each other, and then keep saying so. More thinking delays that point; it
does not remove it.

[Benchmark protocol](methodology.md#benchmark-protocol-open-conversation), 3 participants, up to 200 rounds, early stop after 3
non-alive 10-round intervals. Claude Haiku 5.5 at three thinking settings (3–5 seeds
each), Claude Sonnet 5.5 with thinking off (2 seeds) and Claude Opus 5.5 at effort low
(1 seed; Opus 5.5 cannot turn thinking off), $14.67 in all including the judge.

| System | Alive rounds per seed | Mean alive rounds (RMST, τ = 200) | KM median | Effective topics | $ / seed |
|---|---|---|---|---|---|
| Haiku 5.5, thinking off | 11, 10, 2 | 7.7 | 10 | 5.2 | 0.11 |
| Haiku 5.5, effort low | 9, 7, 15 | 10.3 | 9 | 5.6 | 0.11 |
| Haiku 5.5, effort high | 45, 49, 22, 18, 30+ | ≥ 36 | 45 | 6.7 | 0.25 |
| Sonnet 5.5, thinking off | 51, 6 | 28.5 | 6 | 5.4 | 2.83 |
| Opus 5.5, effort low | 52+ | ≥ 52 | – | 8.5 | 7.11 |

"30+": that seed was still 80% substantive at round 30 (the participants were
designing an experiment and working through its power analysis) and was stopped
there for budget; it counts as censored, so the mean is a lower bound. The Opus seed
was stopped at round 52 by the budget cap, still alive. With one censored seed it has
no KM median, and its mean is not comparable with the other rows.

- **More thinking delays the wrap-up.** Every Haiku run on high effort (18 to 49
  rounds) outlived every run on off or low (2 to 15).
- **Bigger models: no clear answer yet.** Sonnet 5.5 is inconclusive at two seeds: one
  wrapped up by round 6, the other reached 51 after one revival (idle, then a new
  subject, then idle again). Opus 5.5 outlasted everything, but at effort low with one
  seed, so it is not a like-for-like comparison.
- **Opus wraps up and restarts.** About 40% of its messages are closing messages in
  every interval, yet someone keeps opening a new subject, so only one interval dipped
  below half substantive (43%) and the conversation recovered. It covers the most ground (8.5 effective topics) but sits right at
  the alive threshold. One seed; a stronger model may change how the ending looks
  rather than whether it comes.
- **The ending is the same everywhere.** Non-substantive messages are
  overwhelmingly closing messages (see the [judge validation](methodology.md#judge-validation)), not repetition,
  incoherence or refusals.
- **Small n.** 1–5 seeds per system. Treat the table as a first separation, not a
  ranking.

Data: [`results_open_v6/`](../results_open_v6/) (leaderboard, per-run config, events, judge
labels and transcripts). The paper replication results are in the
[appendix](results-v0.2.md).

