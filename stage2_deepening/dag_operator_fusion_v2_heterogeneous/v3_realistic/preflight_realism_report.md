# v3 realistic Pre-Flight Realism Report

Frozen generator SHA-256: `594c34f0ea448982b24f7281b95ffca22ee22dd72715fdc5aec42c977149cd1c`. All checks below ran offline with zero model calls.

## Hard gate results

| Topic | Sheets | Formulas | R1C1 templates | Cross-sheet | Formula-row numbers | Forecast-row numbers | Protected forecast inputs | Target | Target row history | Mixed rows | Notes/blanks | Merges | Depth | LO | XML perturbation |
|---|---:|---:|---:|---:|---:|---:|---:|---|---:|---:|---:|---:|---:|---:|---|
| maritime container shipping | 19 | 2622 | 721 | 36.7% | 906 | 25 | 24 | `['maritime_con_19', 'Q9']` | 6 | 100.0% | 152 | 95 | 99 | 0 | PASS |
| cold chain biologics logistics | 14 | 2514 | 1022 | 27.0% | 870 | 25 | 24 | `['cold_chain_b_14', 'I4']` | 6 | 100.0% | 104 | 66 | 94 | 0 | PASS |

## Goal-conditioned topology proof

Two goals on the same generic topic produced different DAG edge hashes `7ae619b0ae08cf23d68420c06dbba13e9cb4f35fe5d4633cceb70ac157799923` and `c46a7a3a11ae7a866a78370e01ea9501db77e0fc1c39a3da73d17e4e9df65503`, and different sheet-partition hashes `b5efe04cf5bf10300e2aa5e8929381c19bb12a1053737762ffb7ebc9cd8633be` and `5f1f66eec026f101fefaa41e11dc608dc1338936c3205171750fe27d2fca7015`. Across the two unseen topics, sheet counts, formula counts, and target coordinates are pairwise distinct.

## Historical realism comparison

| Group | Sheets (mean) | Formula scale | Mixed history / forecast rows | Numeric candidates in formula rows | Numeric cells in formula sheets |
|---|---:|---:|---:|---:|---:|
| v2_enterprise | 13.0 | earlier synthetic run | 0.9% | 1.0 | 97.0 |
| v3_realistic | 16.5 | 2568 | 100.0% | 888 | 984 |
| B-line 11 | 25.7 | historical sample | 38.7% | 2,944 | 4,842 |
| MIT 5 | 13.8 | historical sample | 18.6% | 284 | 530 |

Prior-group values are transcribed from the earlier offline realism audit and retain that audit’s sampling scope; v3 values are recomputed here. The MIT value is a five-workbook sample, and the B-line values summarize eleven historical workbook families.

## Blind-scan and perturbation evidence

- **maritime container shipping**: formula-row scan found 907 numeric candidates (top-1 `['maritime_con_1', 'B7']`); formula-column scan found 97 (top-1 `['maritime_con_1', 'H3']`); forecast-column formula-row scan found 25 (top-1 `['maritime_con_1', 'P8']`); unique-number scan found 5 globally unique numeric values and top-1 `['maritime_con_7', 'S5']`. None locked the target `['maritime_con_19', 'Q9']`. Target period `FCST_10`, depth 99. XML test perturbed `maritime_con_19!Q7`: gold moved 0.0237029451051387 → 1030000.02491228; plain number, constant formula, and zero-multiplier formula stayed at baseline and were intercepted. Policy comments: 18; task blindness: PASS.
- **cold chain biologics logistics**: formula-row scan found 871 numeric candidates (top-1 `['cold_chain_b_1', 'B7']`); formula-column scan found 97 (top-1 `['cold_chain_b_1', 'H3']`); forecast-column formula-row scan found 25 (top-1 `['cold_chain_b_1', 'N8']`); unique-number scan found 6 globally unique numeric values and top-1 `['cold_chain_b_5', 'Q9']`. None locked the target `['cold_chain_b_14', 'I4']`. Target period `FCST_2`, depth 94. XML test perturbed `cold_chain_b_13!I12`: gold moved 2.59907002482845e-08 → 1020730.00000003; plain number, constant formula, and zero-multiplier formula stayed at baseline and were intercepted. Policy comments: 18; task blindness: PASS.

## Scope

This is an offline preflight gate only. No model slots were started, and no files under v2 or v2_enterprise were modified.
