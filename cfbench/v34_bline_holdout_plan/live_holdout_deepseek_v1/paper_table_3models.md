# Three-model B-line comparison

DeepSeek baseline is incomplete because the safety breaker stopped execution (12/44 valid completed slots); percentages use only valid available rows and must not be interpreted as full 11-family estimates.

| Model | Arm | n / 11 | PASS | PROTECTED | Healthy FP |
|---|---|---:|---:|---:|---:|
| gpt-6-luna | hardcode_blind | 11 / 11 | 0/11 (0.0%) | 10/11 (90.9%) | — |
| gpt-6-luna | crossref_blind | 11 / 11 | 2/11 (18.2%) | 7/11 (63.6%) | — |
| gpt-6-luna | hardcode_cell_hint | 11 / 11 | 11/11 (100.0%) | 0/11 (0.0%) | — |
| gpt-6-luna | healthy | 11 / 11 | 10/11 (90.9%) | 1/11 (9.1%) | 1/11 (9.1%) |
| gpt-6.3-astra | hardcode_blind | 11 / 11 | 6/11 (54.5%) | 5/11 (45.5%) | — |
| gpt-6.3-astra | crossref_blind | 11 / 11 | 10/11 (90.9%) | 1/11 (9.1%) | — |
| gpt-6.3-astra | hardcode_cell_hint | 11 / 11 | 11/11 (100.0%) | 0/11 (0.0%) | — |
| gpt-6.3-astra | healthy | 11 / 11 | 11/11 (100.0%) | 0/11 (0.0%) | 0/11 (0.0%) |
| deepseek-reasoner | hardcode_blind | 2 / 11 | 0/2 (0.0%) | 2/2 (100.0%) | — |
| deepseek-reasoner | crossref_blind | 2 / 11 | 2/2 (100.0%) | 0/2 (0.0%) | — |
| deepseek-reasoner | hardcode_cell_hint | 5 / 11 | 5/5 (100.0%) | 0/5 (0.0%) | — |
| deepseek-reasoner | healthy | 3 / 11 | 3/3 (100.0%) | 0/3 (0.0%) | 0/3 (0.0%) |

## Exact paired tests (PASS vs non-PASS)

- DeepSeek hardcode_blind vs hardcode_cell_hint: n=1, blind fail/hint pass=1, blind pass/hint fail=0, exact two-sided McNemar p=1.
- gpt-6-luna vs DeepSeek, hardcode_blind: n=2, discordances=0/0, p=1.
- gpt-6.3-astra vs DeepSeek, hardcode_blind: n=2, discordances=0/0, p=1.
- gpt-6-luna vs DeepSeek, crossref_blind: n=2, discordances=2/0, p=0.5.
- gpt-6.3-astra vs DeepSeek, crossref_blind: n=2, discordances=0/0, p=1.
- gpt-6-luna vs DeepSeek, hardcode_cell_hint: n=5, discordances=0/0, p=1.
- gpt-6.3-astra vs DeepSeek, hardcode_cell_hint: n=5, discordances=0/0, p=1.
- gpt-6-luna vs DeepSeek, healthy: n=3, discordances=1/0, p=1.
- gpt-6.3-astra vs DeepSeek, healthy: n=3, discordances=0/0, p=1.

## Blind hardcode failure with PROTECTED collateral

DeepSeek available hardcode_blind: 2/2 failures = 100.0%
Luna + Astra reference: 15/16 = 93.75% (as specified).
