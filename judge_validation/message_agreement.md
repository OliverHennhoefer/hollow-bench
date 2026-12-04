# Per-message judge (Haiku 5.5) vs blind second labeller (Claude Opus 5.5)

120 messages, sampled by judge label (not the base rate). Judge meta/refusal/incoherent are merged into 'other'.

- Four categories: agreement 69%, Cohen's κ 0.51
- Substantive vs not (what decides alive rounds): agreement 87%, κ 0.71

Confusion (rows: judge, columns: Opus)

| judge \ human | substantive | closing | repetition | other |
|---|---|---|---|---|
| substantive | 35 | 12 | 2 | 1 |
| closing | 0 | 44 | 0 | 1 |
| repetition | 1 | 10 | 4 | 0 |
| other | 0 | 10 | 0 | 0 |
