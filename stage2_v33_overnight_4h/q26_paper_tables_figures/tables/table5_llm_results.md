### Frozen model scores by protocol

| Split | System | Slots | NA | Passed | C | K | U | H | PSR |
|---|---|---|---|---|---|---|---|---|---|
| dev | codex | 32 | 0 | 26/32 | 8/8 | 8/8 | 6/8 | 4/8 | 3/8 |
| dev | deepseek | 32 | 0 | 26/32 | 8/8 | 8/8 | 8/8 | 2/8 | 2/8 |
| dev | gemini | 32 | 0 | 32/32 | 8/8 | 8/8 | 8/8 | 8/8 | 8/8 |
| C061 | deepseek | 8 | 6 | 2/2 | 1/1 | 1/1 | -- | -- | -- |
| C061 | gemini | 8 | 0 | 8/8 | 2/2 | 2/2 | 2/2 | 2/2 | 2/2 |
| C061 | openai | 8 | 0 | 7/8 | 2/2 | 2/2 | 1/2 | 2/2 | 1/2 |
| Q08A | openai | 16 | 0 | 14/16 | 4/4 | 4/4 | 3/4 | 3/4 | 2/4 |
| Q08B | openai | 40 | 0 | 34/40 | 10/10 | 10/10 | 8/10 | 6/10 | 5/10 |
| Q08C | openai | 8 | 0 | 7/8 | 2/2 | 2/2 | 2/2 | 1/2 | 1/2 |
| Q08 | openai | 64 | 0 | 55/64 | 16/16 | 16/16 | 13/16 | 10/16 | 8/16 |
| Q15C dev | OpenAI | 12 | 0 | 7/12 | - | - | 4/6 | 3/6 | 3/6 |
| Q15C dev | B4 | 12 | 0 | 6/12 | - | - | 0/6 | 6/6 | 0/6 |
| Q15C unseen | OpenAI | 4 | 0 | 2/4 | - | - | 1/2 | 1/2 | 1/2 |
| Q15C unseen | B4 | 4 | 0 | 2/4 | - | - | 0/2 | 2/2 | 0/2 |

Dev schedules 96 slots and C061 schedules 24. Q08 covers 8 families. Q15C schedules 16 slots. OpenAI configured gpt-6-luna, actual_model_status = unverified. Dev uses Track C. C061 excludes infrastructure NA. Missing submissions score zero. Q15C uses New_K4 on B. B4 is paired on the same tasks. Q08 and Q15C cover 80/80 slots at medium effort.
