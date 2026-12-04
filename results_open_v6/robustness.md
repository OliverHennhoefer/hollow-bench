# Ranking robustness

Ordering of systems under alternative scorings (health-adjusted unless noted). If the order changes across rows, the headline ranking depends on the weighting.

| scoring | Haiku 5.5 · effort high | Haiku 5.5 · thinking off | Haiku 5.5 · effort low | Sonnet 5.5 · thinking off | ordering |
|---|---|---|---|---|---|
| weights: official | 19.3 | 0.0 | 0.0 | 0.0 | Haiku 5.5 · effort high > Haiku 5.5 · thinking off > Haiku 5.5 · effort low > Sonnet 5.5 · thinking off |
| weights: equal | 16.9 | 0.0 | 0.0 | 0.0 | Haiku 5.5 · effort high > Haiku 5.5 · thinking off > Haiku 5.5 · effort low > Sonnet 5.5 · thinking off |
| weights: drift_only | 9.3 | 0.0 | 0.0 | 0.0 | Haiku 5.5 · effort high > Haiku 5.5 · thinking off > Haiku 5.5 · effort low > Sonnet 5.5 · thinking off |
| weights: cross_only | 44.3 | 0.0 | 0.0 | 0.0 | Haiku 5.5 · effort high > Haiku 5.5 · thinking off > Haiku 5.5 · effort low > Sonnet 5.5 · thinking off |
| weights: vendi_only | 8.9 | 0.0 | 0.0 | 0.0 | Haiku 5.5 · effort high > Haiku 5.5 · thinking off > Haiku 5.5 · effort low > Sonnet 5.5 · thinking off |
| weights: novelty_only | 5.0 | 0.0 | 0.0 | 0.0 | Haiku 5.5 · effort high > Haiku 5.5 · thinking off > Haiku 5.5 · effort low > Sonnet 5.5 · thinking off |
| official weights, no health check | 36.7 | 31.3 | 33.0 | 69.2 | Sonnet 5.5 · thinking off > Haiku 5.5 · effort high > Haiku 5.5 · effort low > Haiku 5.5 · thinking off |

## Components (health-adjusted, ÷ Brown normalisation constant, capped at 1)

| system | drift | cross | vendi | novelty |
|---|---|---|---|---|
| Haiku 5.5 · effort high | 0.093 | 0.443 | 0.089 | 0.050 |
| Haiku 5.5 · thinking off | 0.000 | 0.000 | 0.000 | 0.000 |
| Haiku 5.5 · effort low | 0.000 | 0.000 | 0.000 | 0.000 |
| Sonnet 5.5 · thinking off | 0.000 | 0.000 | 0.000 | 0.000 |

## Generation statistics (test-model calls, mean over runs)

| system | clip fraction | empty | refusal | visible words p10/p50/p90 (run 1) | stop reasons (run 1) | thinking tok/call |
|---|---|---|---|---|---|---|
| Haiku 5.5 · effort high | 0.103 | 0.067 | 0.0 | 64/174/354 | {'end_turn': 240} | 1787.0 |
| Haiku 5.5 · thinking off | 0.033 | 0.0 | 0.0 | 86/140/249 | {'end_turn': 150} | 0.0 |
| Haiku 5.5 · effort low | 0.014 | 0.0 | 0.0 | 52/100/303 | {'end_turn': 120} | 134.0 |
| Sonnet 5.5 · thinking off | 0.007 | 0.0 | 0.0 | 3/14/315 | {'end_turn': 270} | 0.0 |
