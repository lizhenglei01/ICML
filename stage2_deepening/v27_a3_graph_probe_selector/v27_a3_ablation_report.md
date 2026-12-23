# A3 graph probe selector ablation

LibreOffice: LibreOffice 7.3.7.2 30(Build:2); candidates: 10; budgets: k=2,3.

Detection means at least one recalculated target differs from the true income minus cost. Random arm averages five fixed seeds.

| Candidate | k | Fixed | Random (5 seeds) | A3 |
|---|---:|---:|---:|---:|
| correct | 2 | 0 | 0.00 | 0 |
| correct | 3 | 0 | 0.00 | 0 |
| equivalent | 2 | 0 | 0.00 | 0 |
| equivalent | 3 | 0 | 0.00 | 0 |
| hardcoded | 2 | 1 | 1.00 | 1 |
| hardcoded | 3 | 1 | 1.00 | 1 |
| local_cost_hardcode | 2 | 0 | 1.00 | 1 |
| local_cost_hardcode | 3 | 0 | 1.00 | 1 |
| local_income_hardcode | 2 | 1 | 1.00 | 1 |
| local_income_hardcode | 3 | 1 | 1.00 | 1 |
| empty_reference | 2 | 1 | 1.00 | 1 |
| empty_reference | 3 | 1 | 1.00 | 1 |
| upper_170 | 2 | 0 | 0.40 | 1 |
| upper_170 | 3 | 1 | 0.60 | 1 |
| upper_220 | 2 | 0 | 0.00 | 1 |
| upper_220 | 3 | 0 | 0.00 | 1 |
| lower_150 | 2 | 0 | 0.60 | 1 |
| lower_150 | 3 | 0 | 0.60 | 1 |
| wrong_branch | 2 | 0 | 0.20 | 1 |
| wrong_branch | 3 | 0 | 0.60 | 1 |
