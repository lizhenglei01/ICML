# V2.5 six-industry evidence position × carrier offline preflight

Overall: **PASSED**; model calls 0; live slots 0.

| Gate | Result |
|---|---|
| public_rule_unique_solution | True |
| four_conditions_whitelist | True |
| no_one_sided_label_leak | True |
| lo_48_of_48_zero_formula_errors | True |
| 24-state XML propagation (6 industries × 4 arms) | True |
| task_byte_identical | True |
| runner_negative_cases | True |
| frozen_generator_sha | 594c34f0ea448982b24f7281b95ffca22ee22dd72715fdc5aec42c977149cd1c |
| asset_integrity | True |
| model_calls | 0 |

## Rule resolution

| Topic | Condition | Kind | Approved valid | Invalid |
|---|---|---|---:|---:|
| semiconductor_wafer_foundry | centralized_cell | bad | 24 | 1 |
| semiconductor_wafer_foundry | centralized_cell | healthy | 25 | 0 |
| semiconductor_wafer_foundry | dispersed_cell | bad | 24 | 1 |
| semiconductor_wafer_foundry | dispersed_cell | healthy | 25 | 0 |
| semiconductor_wafer_foundry | dispersed_comment | bad | 24 | 1 |
| semiconductor_wafer_foundry | dispersed_comment | healthy | 25 | 0 |
| semiconductor_wafer_foundry | centralized_comment | bad | 24 | 1 |
| semiconductor_wafer_foundry | centralized_comment | healthy | 25 | 0 |
| renewable_wind_farm_project_finance | centralized_cell | bad | 24 | 1 |
| renewable_wind_farm_project_finance | centralized_cell | healthy | 25 | 0 |
| renewable_wind_farm_project_finance | dispersed_cell | bad | 24 | 1 |
| renewable_wind_farm_project_finance | dispersed_cell | healthy | 25 | 0 |
| renewable_wind_farm_project_finance | dispersed_comment | bad | 24 | 1 |
| renewable_wind_farm_project_finance | dispersed_comment | healthy | 25 | 0 |
| renewable_wind_farm_project_finance | centralized_comment | bad | 24 | 1 |
| renewable_wind_farm_project_finance | centralized_comment | healthy | 25 | 0 |
| commercial_aviation_mro_leasing | centralized_cell | bad | 24 | 1 |
| commercial_aviation_mro_leasing | centralized_cell | healthy | 25 | 0 |
| commercial_aviation_mro_leasing | dispersed_cell | bad | 24 | 1 |
| commercial_aviation_mro_leasing | dispersed_cell | healthy | 25 | 0 |
| commercial_aviation_mro_leasing | dispersed_comment | bad | 24 | 1 |
| commercial_aviation_mro_leasing | dispersed_comment | healthy | 25 | 0 |
| commercial_aviation_mro_leasing | centralized_comment | bad | 24 | 1 |
| commercial_aviation_mro_leasing | centralized_comment | healthy | 25 | 0 |
| specialty_chemical_batch_manufacturing | centralized_cell | bad | 24 | 1 |
| specialty_chemical_batch_manufacturing | centralized_cell | healthy | 25 | 0 |
| specialty_chemical_batch_manufacturing | dispersed_cell | bad | 24 | 1 |
| specialty_chemical_batch_manufacturing | dispersed_cell | healthy | 25 | 0 |
| specialty_chemical_batch_manufacturing | dispersed_comment | bad | 24 | 1 |
| specialty_chemical_batch_manufacturing | dispersed_comment | healthy | 25 | 0 |
| specialty_chemical_batch_manufacturing | centralized_comment | bad | 24 | 1 |
| specialty_chemical_batch_manufacturing | centralized_comment | healthy | 25 | 0 |
| regional_hospital_outpatient_network | centralized_cell | bad | 24 | 1 |
| regional_hospital_outpatient_network | centralized_cell | healthy | 25 | 0 |
| regional_hospital_outpatient_network | dispersed_cell | bad | 24 | 1 |
| regional_hospital_outpatient_network | dispersed_cell | healthy | 25 | 0 |
| regional_hospital_outpatient_network | dispersed_comment | bad | 24 | 1 |
| regional_hospital_outpatient_network | dispersed_comment | healthy | 25 | 0 |
| regional_hospital_outpatient_network | centralized_comment | bad | 24 | 1 |
| regional_hospital_outpatient_network | centralized_comment | healthy | 25 | 0 |
| municipal_water_utility_concessions | centralized_cell | bad | 24 | 1 |
| municipal_water_utility_concessions | centralized_cell | healthy | 25 | 0 |
| municipal_water_utility_concessions | dispersed_cell | bad | 24 | 1 |
| municipal_water_utility_concessions | dispersed_cell | healthy | 25 | 0 |
| municipal_water_utility_concessions | dispersed_comment | bad | 24 | 1 |
| municipal_water_utility_concessions | dispersed_comment | healthy | 25 | 0 |
| municipal_water_utility_concessions | centralized_comment | bad | 24 | 1 |
| municipal_water_utility_concessions | centralized_comment | healthy | 25 | 0 |

## LO and XML

| Topic | Condition | XML propagated | Formula errors |
|---|---|---:|---:|
| semiconductor_wafer_foundry | centralized_cell | True | 0 |
| semiconductor_wafer_foundry | dispersed_cell | True | 0 |
| semiconductor_wafer_foundry | dispersed_comment | True | 0 |
| semiconductor_wafer_foundry | centralized_comment | True | 0 |
| renewable_wind_farm_project_finance | centralized_cell | True | 0 |
| renewable_wind_farm_project_finance | dispersed_cell | True | 0 |
| renewable_wind_farm_project_finance | dispersed_comment | True | 0 |
| renewable_wind_farm_project_finance | centralized_comment | True | 0 |
| commercial_aviation_mro_leasing | centralized_cell | True | 0 |
| commercial_aviation_mro_leasing | dispersed_cell | True | 0 |
| commercial_aviation_mro_leasing | dispersed_comment | True | 0 |
| commercial_aviation_mro_leasing | centralized_comment | True | 0 |
| specialty_chemical_batch_manufacturing | centralized_cell | True | 0 |
| specialty_chemical_batch_manufacturing | dispersed_cell | True | 0 |
| specialty_chemical_batch_manufacturing | dispersed_comment | True | 0 |
| specialty_chemical_batch_manufacturing | centralized_comment | True | 0 |
| regional_hospital_outpatient_network | centralized_cell | True | 0 |
| regional_hospital_outpatient_network | dispersed_cell | True | 0 |
| regional_hospital_outpatient_network | dispersed_comment | True | 0 |
| regional_hospital_outpatient_network | centralized_comment | True | 0 |
| municipal_water_utility_concessions | centralized_cell | True | 0 |
| municipal_water_utility_concessions | dispersed_cell | True | 0 |
| municipal_water_utility_concessions | dispersed_comment | True | 0 |
| municipal_water_utility_concessions | centralized_comment | True | 0 |

## Runner negative cases

| Case | Intercepted |
|---|---:|
| swapped_bad_healthy_task_rejected | True |
| coordinate_only_in_irrelevant_text_not_localized | True |

Frozen generator SHA-256: `594c34f0ea448982b24f7281b95ffca22ee22dd72715fdc5aec42c977149cd1c`

All recorded offline checks passed.
