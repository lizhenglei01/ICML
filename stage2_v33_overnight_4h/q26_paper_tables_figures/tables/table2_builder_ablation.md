### Builder ablations by source

| Split | Method | Executed | Valid | Pairs | Unique | Seconds | Recalcs |
|---|---|---|---|---|---|---|---|
| dev | M0 | 40 | 2/40 | 2 | 2 | 15.63 | 26.35 |
| dev | M1 | 40 | 4/40 | 4 | 4 | 17.16 | 27.50 |
| dev | M2+ | 40 | 40/40 | 40 | 11 | 26.53 | 45.00 |
| dev | M3 | 40 | 40/40 | 40 | 15 | 30.65 | 46.00 |
| GitHub | M0 | 20 | 4/20 | 4 | 4 | 21.46 | 26.60 |
| GitHub | M1 | 20 | 1/20 | 1 | 1 | 19.68 | 24.05 |
| GitHub | M2+ | 20 | 20/20 | 20 | 9 | 39.42 | 45.00 |
| GitHub | M3 | 20 | 15/20 | 15 | 6 | 96.41 | 35.05 |
| Enron | M0 | 20 | 0/20 | 0 | 0 | 26.61 | 25.80 |
| Enron | M1 | 20 | 0/20 | 0 | 0 | 23.97 | 23.55 |
| Enron | M2+ | 20 | 15/20 | 15 | 5 | 30.18 | 34.25 |
| Enron | M3 | 20 | 15/20 | 15 | 5 | 33.23 | 34.25 |
| Combined | M0 | 40 | 4/40 | 4 | 4 | 24.04 | 26.20 |
| Combined | M1 | 40 | 1/40 | 1 | 1 | 21.82 | 23.80 |
| Combined | M2+ | 40 | 35/40 | 35 | 14 | 34.80 | 39.62 |
| Combined | M3 | 40 | 30/40 | 30 | 11 | 64.82 | 34.65 |

Q10 covers 160 dev units. Pairs require all layout slots. Q10B validity also requires zero error. Time and recalculations are means per executed unit. Combined pools unseen units. B4_029 M3 timeouts: 5/5 at 300 s.
