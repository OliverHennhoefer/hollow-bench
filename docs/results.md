# HollowBench results (4 Dec 2026)

**Left alone together, assistant models don't drift into semantic collapse. They wrap up.**
In every run so far the participants agree that the conversation has reached a natural
close, thank each other, and then keep saying so. More thinking delays that point; it
does not remove it.

[Benchmark protocol](methodology.md#benchmark-protocol-open-conversation), 3 participants, up to 200 rounds, early stop after 3
non-alive 10-round intervals. Claude Haiku 5.5 at three thinking settings (3 seeds
each) and Claude Sonnet 5.5 with thinking off (2 seeds), $7.19 in all including the judge (the effort-low seeds are reused from the previous run).

| System | Alive rounds per seed | Mean alive rounds (RMST, τ = 200) | KM median | Effective topics | $ / seed |
|---|---|---|---|---|---|
| Haiku 5.5, thinking off | 11, 10, 2 | 7.7 | 10 | 5.2 | 0.11 |
| Haiku 5.5, effort low | 9, 7, 15 | 10.3 | 9 | 5.6 | 0.11 |
| Haiku 5.5, effort high | 45, 49, 30+ | ≥ 47 | 45 | 6.2 | 0.29 |
| Sonnet 5.5, thinking off | 51, 6 | 28.5 | 6 | 5.4 | 2.83 |

"30+": that seed was still 80% substantive at round 30 (the participants were
designing an experiment and working through its power analysis) and was stopped
there for budget; it counts as censored, so the mean is a lower bound.

- **Effort separates; size, so far, doesn't clearly.** Every Haiku run on high
  effort outlived every run on off or low. Sonnet is inconclusive at two seeds: one
  wrapped up by round 6, the other reached 51 after one revival (idle, then a new
  subject, then idle again).
- **The ending is the same everywhere.** Non-substantive messages are
  overwhelmingly closing messages (see the [judge validation](methodology.md#judge-validation)), not repetition,
  incoherence or refusals.
- **Small n.** 2–3 seeds per system. Treat the table as a first separation, not a
  ranking.

Data: [`results_open_v6/`](../results_open_v6/) (leaderboard, per-run config, events, judge
labels and transcripts). The paper replication results are in the
[appendix](results-v0.2.md).

