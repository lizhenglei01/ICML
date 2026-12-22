# Three-model B-line comparison

DeepSeek baseline coverage: 44/44 scoreable slots. Any budget-exhausted slots with a readable graded workbook are included; errors and interrupted attempts are excluded.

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
| deepseek-reasoner | hardcode_blind | 11 / 11 | 1/11 (9.1%) | 7/11 (63.6%) | — |
| deepseek-reasoner | crossref_blind | 11 / 11 | 7/11 (63.6%) | 1/11 (9.1%) | — |
| deepseek-reasoner | hardcode_cell_hint | 11 / 11 | 11/11 (100.0%) | 0/11 (0.0%) | — |
| deepseek-reasoner | healthy | 11 / 11 | 10/11 (90.9%) | 1/11 (9.1%) | 1/11 (9.1%) |

## Exact paired tests (PASS vs non-PASS)

- DeepSeek hardcode_blind vs hardcode_cell_hint: n=11, blind fail/hint pass=10, blind pass/hint fail=0, exact two-sided McNemar p=0.00195312.
- gpt-6-luna vs DeepSeek, hardcode_blind: n=11, discordances=1/0, p=1.
- gpt-6.3-astra vs DeepSeek, hardcode_blind: n=11, discordances=0/5, p=0.0625.
- gpt-6-luna vs DeepSeek, crossref_blind: n=11, discordances=6/1, p=0.125.
- gpt-6.3-astra vs DeepSeek, crossref_blind: n=11, discordances=0/3, p=0.25.
- gpt-6-luna vs DeepSeek, hardcode_cell_hint: n=11, discordances=0/0, p=1.
- gpt-6.3-astra vs DeepSeek, hardcode_cell_hint: n=11, discordances=0/0, p=1.
- gpt-6-luna vs DeepSeek, healthy: n=11, discordances=1/1, p=1.
- gpt-6.3-astra vs DeepSeek, healthy: n=11, discordances=0/1, p=1.

## Blind hardcode failure with PROTECTED collateral

DeepSeek available hardcode_blind: 7/10 failures = 70.0%
Luna + Astra reference: 15/16 = 93.75% (as specified).
