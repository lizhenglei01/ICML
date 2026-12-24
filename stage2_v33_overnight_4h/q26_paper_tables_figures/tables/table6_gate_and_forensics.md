### Gate replay and failure attribution

| Split | System | Slots | Raw | Gate-S | Gate-D | Raw-PSR | S-PSR | D-PSR |
|---|---|---|---|---|---|---|---|---|
| C061 | deepseek | 8 | 2/2 | 2/2 | 1/2 | -- | -- | -- |
| C061 | gemini | 8 | 8/8 | 8/8 | 6/8 | 2/2 | 2/2 | 2/2 |
| C061 | openai | 8 | 7/7 | 7/7 | 5/7 | 1/1 | 1/1 | 1/1 |
| Q08 | openai | 64 | 55/64 | 55/64 | 41/64 | 8/16 | 8/16 | 10/16 |
| dev | codex | 32 | 26/32 | 25/32 | 20/32 | 3/8 | 4/8 | 5/8 |
| dev | deepseek | 32 | 26/32 | 24/32 | 17/32 | 2/8 | 2/8 | 2/8 |
| dev | gemini | 32 | 32/32 | 32/32 | 24/32 | 8/8 | 8/8 | 8/8 |
| dev_tier2 | openai | 12 | 7/12 | 9/12 | 6/12 | 3/6 | 3/6 | 0/6 |
| unseen_tier2 | openai | 4 | 2/4 | 2/4 | 2/4 | 1/2 | 1/2 | 0/2 |
| Q22 | Model | 10 | - | - | - | - | - | - |
| Q22 | Harness | 0 | - | - | - | - | - | - |
| Q22 | Environment | 0 | - | - | - | - | - | - |
| Q22 | Scorer | 0 | - | - | - | - | - | - |
| Model | Delivery | 7 | - | - | - | - | - | - |
| Model | Reasoning | 3 | - | - | - | - | - | - |

Q21 scheduled 200, replayed 181. Denominators follow replay availability. Q22 covers OpenAI C061 and Q08 only. Delivery and reasoning subdivide Model. Missing submissions have unknown latent causes.
