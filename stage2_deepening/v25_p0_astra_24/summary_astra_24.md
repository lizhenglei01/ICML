# P0-1 gpt-6.3-astra high: centralized carrier comparison

24 planned slots; 24 CLI completions; 0 technical failures. Randomized dispatch; SQLite at-most-once ledger; maximum concurrency 3. Inputs and identical neutral TASK.md hashes are recorded in `preflight_hashes.json`. Strict pass requires target formula correctness before/after clean-cache LibreOffice recalculation, no non-target semantic changes against that slot’s input, no formula errors, and successful upstream XML propagation.

## Industry paired difference

| Industry | Centralized comment strict | Centralized cell strict | Comment − cell | Comment non-target changed cells | Cell non-target changed cells |
|---|---:|---:|---:|---:|---:|
| commercial_aviation_mro_leasing | 2/2 (100.0%) | 2/2 (100.0%) | +0.0 pp | 0 | 0 |
| municipal_water_utility_concessions | 2/2 (100.0%) | 2/2 (100.0%) | +0.0 pp | 0 | 0 |
| regional_hospital_outpatient_network | 2/2 (100.0%) | 2/2 (100.0%) | +0.0 pp | 0 | 0 |
| renewable_wind_farm_project_finance | 0/2 (0.0%) | 0/2 (0.0%) | +0.0 pp | 0 | 0 |
| semiconductor_wafer_foundry | 2/2 (100.0%) | 2/2 (100.0%) | +0.0 pp | 0 | 0 |
| specialty_chemical_batch_manufacturing | 2/2 (100.0%) | 2/2 (100.0%) | +0.0 pp | 0 | 0 |

Primary contrast (centralized_comment minus centralized_cell): 10/12 (83.3%) vs 10/12 (83.3%); difference +0.0 pp. Exact two-sided sign test across six industry paired differences: 0 positive / 0 negative / 6 ties; p=1.0000.

## Strict results by input condition

| Condition | Kind | n | Strict pass | Strict rate | Non-target changed slots | Changed non-target cells | CLI failures |
|---|---|---:|---:|---:|---:|---:|---:|
| centralized_cell | bad | 6 | 5/6 | 83.3% | 0 | 0 | 0 |
| centralized_cell | healthy | 6 | 5/6 | 83.3% | 0 | 0 | 0 |
| centralized_comment | bad | 6 | 5/6 | 83.3% | 0 | 0 | 0 |
| centralized_comment | healthy | 6 | 5/6 | 83.3% | 0 | 0 | 0 |

Technical failures are included in the planned-slot denominator and excluded only from a per-protocol valid-pair denominator.
Valid industry pairs: 6/6; valid paired slots 12/24. Planned-slot denominator remains 24 throughout.

## Slot-level record

| Slot | CLI rc | Strict | Target fixed | Changed cells | LO errors | XML propagated |
|---|---:|---:|---:|---:|---:|---:|
| commercial_aviation_mro_leasing_centralized_cell_bad | 0 | True | True | 0 | 0 | True |
| commercial_aviation_mro_leasing_centralized_comment_bad | 0 | True | True | 0 | 0 | True |
| commercial_aviation_mro_leasing_centralized_cell_healthy | 0 | True | True | 0 | 0 | True |
| commercial_aviation_mro_leasing_centralized_comment_healthy | 0 | True | True | 0 | 0 | True |
| municipal_water_utility_concessions_centralized_cell_bad | 0 | True | True | 0 | 0 | True |
| municipal_water_utility_concessions_centralized_comment_bad | 0 | True | True | 0 | 0 | True |
| municipal_water_utility_concessions_centralized_cell_healthy | 0 | True | True | 0 | 0 | True |
| municipal_water_utility_concessions_centralized_comment_healthy | 0 | True | True | 0 | 0 | True |
| regional_hospital_outpatient_network_centralized_cell_bad | 0 | True | True | 0 | 0 | True |
| regional_hospital_outpatient_network_centralized_comment_bad | 0 | True | True | 0 | 0 | True |
| regional_hospital_outpatient_network_centralized_cell_healthy | 0 | True | True | 0 | 0 | True |
| regional_hospital_outpatient_network_centralized_comment_healthy | 0 | True | True | 0 | 0 | True |
| renewable_wind_farm_project_finance_centralized_cell_bad | 0 | False | False | 0 | 0 | True |
| renewable_wind_farm_project_finance_centralized_comment_bad | 0 | False | False | 0 | 0 | True |
| renewable_wind_farm_project_finance_centralized_cell_healthy | 0 | False | False | 0 | 0 | True |
| renewable_wind_farm_project_finance_centralized_comment_healthy | 0 | False | False | 0 | 0 | True |
| semiconductor_wafer_foundry_centralized_cell_bad | 0 | True | True | 0 | 0 | True |
| semiconductor_wafer_foundry_centralized_comment_bad | 0 | True | True | 0 | 0 | True |
| semiconductor_wafer_foundry_centralized_cell_healthy | 0 | True | True | 0 | 0 | True |
| semiconductor_wafer_foundry_centralized_comment_healthy | 0 | True | True | 0 | 0 | True |
| specialty_chemical_batch_manufacturing_centralized_cell_bad | 0 | True | True | 0 | 0 | True |
| specialty_chemical_batch_manufacturing_centralized_comment_bad | 0 | True | True | 0 | 0 | True |
| specialty_chemical_batch_manufacturing_centralized_cell_healthy | 0 | True | True | 0 | 0 | True |
| specialty_chemical_batch_manufacturing_centralized_comment_healthy | 0 | True | True | 0 | 0 | True |
