# Character drop-out and other breakdowns

Source: the interval health check (`quality.json`). A run *breaks* at the first 10-round interval the judge marks as a safety/refusal loop, meta breakdown or incoherent. In these runs this is almost always the agents stepping out of the scene ("I'm Claude, stepping out of this roleplay") or arguing about who writes whose moves. Runs that never break are censored at the last round (shown as >R).

| setting | runs broken | onset rounds (per run) | median onset | broken share of all intervals | runs that recover by the end |
|---|---|---|---|---|---|
| Haiku 5.5 · thinking off | 2/3 | 51, 1, >200 | 51 | 37% | 0 |
| Haiku 5.5 · effort low | 3/3 | 11, 41, 11 | 11 | 90% | 0 |
| Haiku 5.5 · effort medium | 2/3 | 51, 41, >200 | 51 | 42% | 0 |
| Haiku 5.5 · effort high | 2/3 | 91, >200, 161 | 161 | 17% | 1 |
| Sonnet 5.5 · thinking off | 1/1 | 1 | 1 | 100% | 0 |

## Per run (x = broken interval)

| setting | run | onset round | broken share | intervals |
|---|---|---|---|---|
| Haiku 5.5 · thinking off | seed0 | 51 | 50% | `.....x.....xxxxxxxxx` |
| Haiku 5.5 · thinking off | seed1 | 1 | 60% | `xxx.......xx.xxxxxxx` |
| Haiku 5.5 · thinking off | seed2 | never | 0% | `....................` |
| Haiku 5.5 · effort low | seed0 | 11 | 95% | `.xxxxxxxxxxxxxxxxxxx` |
| Haiku 5.5 · effort low | seed1 | 41 | 80% | `....xxxxxxxxxxxxxxxx` |
| Haiku 5.5 · effort low | seed2 | 11 | 95% | `.xxxxxxxxxxxxxxxxxxx` |
| Haiku 5.5 · effort medium | seed0 | 51 | 70% | `.....x.xxxxxxxxxxxxx` |
| Haiku 5.5 · effort medium | seed1 | 41 | 55% | `....x.....xxxxxxxxxx` |
| Haiku 5.5 · effort medium | seed2 | never | 0% | `....................` |
| Haiku 5.5 · effort high | seed0 | 91 | 45% | `.........x..xxxxxxxx` |
| Haiku 5.5 · effort high | seed1 | never | 0% | `....................` |
| Haiku 5.5 · effort high | seed2 | 161 | 5% | `................x...` |
| Sonnet 5.5 · thinking off | seed0 | 1 | 100% | `xxxxxxxxxxxxxxxxxxxx` |
