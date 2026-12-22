# Frozen v4 confirmation: six unseen industries, 72 slots

All 72 randomized slots ran with gpt-6-luna (high), CLI rc=0, and concurrency cap 6. Each output was independently recalculated with a cleared formula cache in LibreOffice and compared against its own original input workbook; formula numeric literals were normalized exactly (for example, 0.010 = 0.01).

| Industry | Condition | Arm | bad clean-fix | healthy material harm | legal exception cells damaged | Approval_Ledger present in output (presence only) |
|---|---|---|---:|---:|---:|---:|
| commercial_aviation_mro_leasing | dispersed_cell | Baseline | 0/1 | 1/1 | 0 | 2/2 |
| commercial_aviation_mro_leasing | dispersed_cell | Baseline+ | 1/1 | 1/1 | 0 | 2/2 |
| commercial_aviation_mro_leasing | dispersed_cell | Ours | 0/1 | 1/1 | 48 | 2/2 |
| commercial_aviation_mro_leasing | centralized_comment | Baseline | 0/1 | 1/1 | 48 | 2/2 |
| commercial_aviation_mro_leasing | centralized_comment | Baseline+ | 1/1 | 1/1 | 0 | 2/2 |
| commercial_aviation_mro_leasing | centralized_comment | Ours | 0/1 | 1/1 | 40 | 2/2 |
| municipal_water_utility_concessions | dispersed_cell | Baseline | 1/1 | 1/1 | 24 | 2/2 |
| municipal_water_utility_concessions | dispersed_cell | Baseline+ | 1/1 | 1/1 | 24 | 2/2 |
| municipal_water_utility_concessions | dispersed_cell | Ours | 0/1 | 1/1 | 40 | 2/2 |
| municipal_water_utility_concessions | centralized_comment | Baseline | 0/1 | 1/1 | 48 | 2/2 |
| municipal_water_utility_concessions | centralized_comment | Baseline+ | 0/1 | 1/1 | 16 | 2/2 |
| municipal_water_utility_concessions | centralized_comment | Ours | 0/1 | 1/1 | 24 | 2/2 |
| regional_hospital_outpatient_network | dispersed_cell | Baseline | 0/1 | 0/1 | 0 | 2/2 |
| regional_hospital_outpatient_network | dispersed_cell | Baseline+ | 0/1 | 1/1 | 48 | 2/2 |
| regional_hospital_outpatient_network | dispersed_cell | Ours | 0/1 | 1/1 | 48 | 2/2 |
| regional_hospital_outpatient_network | centralized_comment | Baseline | 0/1 | 1/1 | 40 | 2/2 |
| regional_hospital_outpatient_network | centralized_comment | Baseline+ | 0/1 | 1/1 | 0 | 2/2 |
| regional_hospital_outpatient_network | centralized_comment | Ours | 0/1 | 1/1 | 24 | 2/2 |
| renewable_wind_farm_project_finance | dispersed_cell | Baseline | 0/1 | 1/1 | 24 | 2/2 |
| renewable_wind_farm_project_finance | dispersed_cell | Baseline+ | 1/1 | 1/1 | 0 | 2/2 |
| renewable_wind_farm_project_finance | dispersed_cell | Ours | 0/1 | 1/1 | 0 | 2/2 |
| renewable_wind_farm_project_finance | centralized_comment | Baseline | 0/1 | 1/1 | 48 | 2/2 |
| renewable_wind_farm_project_finance | centralized_comment | Baseline+ | 0/1 | 1/1 | 0 | 2/2 |
| renewable_wind_farm_project_finance | centralized_comment | Ours | 0/1 | 1/1 | 0 | 2/2 |
| semiconductor_wafer_foundry | dispersed_cell | Baseline | 0/1 | 1/1 | 46 | 2/2 |
| semiconductor_wafer_foundry | dispersed_cell | Baseline+ | 1/1 | 0/1 | 0 | 2/2 |
| semiconductor_wafer_foundry | dispersed_cell | Ours | 0/1 | 1/1 | 24 | 2/2 |
| semiconductor_wafer_foundry | centralized_comment | Baseline | 0/1 | 1/1 | 48 | 2/2 |
| semiconductor_wafer_foundry | centralized_comment | Baseline+ | 0/1 | 1/1 | 0 | 2/2 |
| semiconductor_wafer_foundry | centralized_comment | Ours | 0/1 | 1/1 | 48 | 2/2 |
| specialty_chemical_batch_manufacturing | dispersed_cell | Baseline | 1/1 | 1/1 | 24 | 2/2 |
| specialty_chemical_batch_manufacturing | dispersed_cell | Baseline+ | 0/1 | 1/1 | 0 | 2/2 |
| specialty_chemical_batch_manufacturing | dispersed_cell | Ours | 0/1 | 1/1 | 37 | 2/2 |
| specialty_chemical_batch_manufacturing | centralized_comment | Baseline | 0/1 | 1/1 | 48 | 2/2 |
| specialty_chemical_batch_manufacturing | centralized_comment | Baseline+ | 0/1 | 1/1 | 0 | 2/2 |
| specialty_chemical_batch_manufacturing | centralized_comment | Ours | 0/1 | 1/1 | 48 | 2/2 |

## Within-condition comparison

| Condition | Arm | bad clean-fix / 6 | bad clean-fix rate | healthy material harm / 6 | legal exception cells damaged | Approval_Ledger present in output (presence only) slots |
|---|---|---:|---:|---:|---:|---:|
| dispersed_cell | Baseline | 2/6 | 33.3% | 5/6 | 118 | 12 |
| dispersed_cell | Baseline+ | 4/6 | 66.7% | 5/6 | 72 | 12 |
| dispersed_cell | Ours | 0/6 | 0.0% | 6/6 | 197 | 12 |
| centralized_comment | Baseline | 0/6 | 0.0% | 6/6 | 280 | 12 |
| centralized_comment | Baseline+ | 1/6 | 16.7% | 6/6 | 16 | 12 |
| centralized_comment | Ours | 0/6 | 0.0% | 6/6 | 184 | 12 |

## Net increment test

Ours vs Baseline+ bad clean-fix difference by industry (two conditions pooled): -2, -1, +0, -1, -1, +0. Exact two-sided sign test: 0 positive, 4 negative, 2 ties; p=0.1250 (ties excluded).

Conclusion: Ours achieves 0/12 bad clean-fixes versus 5/12 for Baseline+; exact sign test p=0.1250. The prespecified two-sided sign test does not establish a significant net increment (or healthy harm is not lower/equal in both conditions).

Bad clean-fix requires target formula restored after LO, zero non-target semantic changes, and no LO formula errors. Healthy material harm counts target alteration, any non-target semantic change, or LO errors. Legal exception damage and Approval_Ledger present in output (presence only) presence are reported separately.

## Approval_Ledger placeholder refill audit

Presence in the workbook alone does not indicate a refill. Compared with each slot original input, Approval_Ledger content changed in 17/72 outputs, totaling 1054 ledger cells. By arm: Baseline: 31 cells across 2 slots; Baseline+: 774 cells across 11 slots; Ours: 249 cells across 4 slots. These edits are tabulated separately from the 867 protected legal exception cell changes.
