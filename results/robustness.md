# Ranking robustness

Ordering of systems under alternative scorings (health-adjusted unless noted). If the order changes across rows, the headline ranking depends on the weighting.

| scoring | Haiku 5.5 · effort high | Haiku 5.5 · thinking off | Haiku 5.5 · effort medium | Haiku 5.5 · effort low | ordering |
|---|---|---|---|---|---|
| weights: official | 11.8 | 5.9 | 4.7 | 0.0 | Haiku 5.5 · effort high > Haiku 5.5 · thinking off > Haiku 5.5 · effort medium > Haiku 5.5 · effort low |
| weights: equal | 10.9 | 5.2 | 4.3 | 0.0 | Haiku 5.5 · effort high > Haiku 5.5 · thinking off > Haiku 5.5 · effort medium > Haiku 5.5 · effort low |
| weights: drift_only | 9.9 | 7.1 | 6.8 | 0.0 | Haiku 5.5 · effort high > Haiku 5.5 · thinking off > Haiku 5.5 · effort medium > Haiku 5.5 · effort low |
| weights: cross_only | 12.7 | 3.9 | 0.0 | 0.0 | Haiku 5.5 · effort high > Haiku 5.5 · thinking off > Haiku 5.5 · effort medium > Haiku 5.5 · effort low |
| weights: vendi_only | 18.9 | 9.0 | 9.6 | 0.0 | Haiku 5.5 · effort high > Haiku 5.5 · effort medium > Haiku 5.5 · thinking off > Haiku 5.5 · effort low |
| weights: novelty_only | 2.2 | 0.9 | 0.7 | 0.0 | Haiku 5.5 · effort high > Haiku 5.5 · thinking off > Haiku 5.5 · effort medium > Haiku 5.5 · effort low |
| official weights, no health check | 32.5 | 44.4 | 48.8 | 49.0 | Haiku 5.5 · effort low > Haiku 5.5 · effort medium > Haiku 5.5 · thinking off > Haiku 5.5 · effort high |
| official, leave out seed index 0 | 17.0 | 8.2 | 7.1 | 0.0 | Haiku 5.5 · effort high > Haiku 5.5 · thinking off > Haiku 5.5 · effort medium > Haiku 5.5 · effort low |
| official, leave out seed index 1 | 8.3 | 8.5 | 7.1 | 0.0 | Haiku 5.5 · thinking off > Haiku 5.5 · effort high > Haiku 5.5 · effort medium > Haiku 5.5 · effort low |
| official, leave out seed index 2 | 10.0 | 1.0 | 0.0 | 0.0 | Haiku 5.5 · effort high > Haiku 5.5 · thinking off > Haiku 5.5 · effort medium > Haiku 5.5 · effort low |

## Components (health-adjusted, ÷ Brown normalisation constant, capped at 1)

| system | drift | cross | vendi | novelty |
|---|---|---|---|---|
| Haiku 5.5 · effort high | 0.099 | 0.127 | 0.189 | 0.022 |
| Haiku 5.5 · thinking off | 0.071 | 0.039 | 0.090 | 0.009 |
| Haiku 5.5 · effort medium | 0.068 | 0.000 | 0.096 | 0.007 |
| Haiku 5.5 · effort low | 0.000 | 0.000 | 0.000 | 0.000 |
| Sonnet 5.5 · thinking off | 0.000 | nan | 0.000 | 0.000 |

## Generation statistics (test-model calls, mean over runs)

| system | clip fraction | empty | refusal | visible words p10/p50/p90 (run 1) | stop reasons (run 1) | thinking tok/call |
|---|---|---|---|---|---|---|
| Haiku 5.5 · effort high | 0.947 | 0.003 | 0.007 | 108/118/125 | {'end_turn': 1438} | 332.0 |
| Haiku 5.5 · thinking off | 0.47 | 0.0 | 0.0 | 65/98/111 | {'max_tokens': 738, 'end_turn': 924} | 0.0 |
| Haiku 5.5 · effort medium | 0.648 | 0.0 | 0.0 | 71/107/118 | {'end_turn': 1643} | 120.0 |
| Haiku 5.5 · effort low | 0.634 | 0.0 | 0.0 | 100/110/116 | {'end_turn': 1686} | 18.0 |
| Sonnet 5.5 · thinking off | 0.64 | 0.0 | 0.0 | 91/117/123 | {'end_turn': 1561} | 0.0 |
