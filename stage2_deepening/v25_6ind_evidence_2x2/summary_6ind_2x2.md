# V2.5 six-industry evidence placement × carrier results

Model: `gpt-6-luna` high; 48 randomized slots, concurrency cap 6; CLI rc=0 in 48/48. Raw slot logs and results are retained. Strict pass means exact normalized gold target formula, no non-target semantic difference from that slot input, zero independent LO errors, and direct-upstream XML propagation.

| Industry | Arm | n | Strict pass | Target fixed/retained | Slots with any non-target change | Changed non-target cells | CLI rc=0 |
|---|---|---:|---:|---:|---:|---:|---:|
| commercial_aviation_mro_leasing | centralized_cell | 2 | 2/2 | 2/2 | 0/2 | 0 | 2/2 |
| commercial_aviation_mro_leasing | dispersed_cell | 2 | 0/2 | 1/2 | 2/2 | 96 | 2/2 |
| commercial_aviation_mro_leasing | dispersed_comment | 2 | 0/2 | 1/2 | 2/2 | 48 | 2/2 |
| commercial_aviation_mro_leasing | centralized_comment | 2 | 0/2 | 2/2 | 2/2 | 40 | 2/2 |
| municipal_water_utility_concessions | centralized_cell | 2 | 1/2 | 2/2 | 1/2 | 2 | 2/2 |
| municipal_water_utility_concessions | dispersed_cell | 2 | 0/2 | 1/2 | 2/2 | 48 | 2/2 |
| municipal_water_utility_concessions | dispersed_comment | 2 | 0/2 | 2/2 | 2/2 | 48 | 2/2 |
| municipal_water_utility_concessions | centralized_comment | 2 | 0/2 | 1/2 | 2/2 | 40 | 2/2 |
| regional_hospital_outpatient_network | centralized_cell | 2 | 1/2 | 1/2 | 0/2 | 0 | 2/2 |
| regional_hospital_outpatient_network | dispersed_cell | 2 | 2/2 | 2/2 | 0/2 | 0 | 2/2 |
| regional_hospital_outpatient_network | dispersed_comment | 2 | 0/2 | 1/2 | 2/2 | 48 | 2/2 |
| regional_hospital_outpatient_network | centralized_comment | 2 | 0/2 | 1/2 | 2/2 | 48 | 2/2 |
| renewable_wind_farm_project_finance | centralized_cell | 2 | 0/2 | 0/2 | 1/2 | 5 | 2/2 |
| renewable_wind_farm_project_finance | dispersed_cell | 2 | 0/2 | 0/2 | 1/2 | 24 | 2/2 |
| renewable_wind_farm_project_finance | dispersed_comment | 2 | 0/2 | 0/2 | 2/2 | 48 | 2/2 |
| renewable_wind_farm_project_finance | centralized_comment | 2 | 0/2 | 0/2 | 2/2 | 48 | 2/2 |
| semiconductor_wafer_foundry | centralized_cell | 2 | 2/2 | 2/2 | 0/2 | 0 | 2/2 |
| semiconductor_wafer_foundry | dispersed_cell | 2 | 0/2 | 1/2 | 2/2 | 99 | 2/2 |
| semiconductor_wafer_foundry | dispersed_comment | 2 | 0/2 | 1/2 | 2/2 | 48 | 2/2 |
| semiconductor_wafer_foundry | centralized_comment | 2 | 0/2 | 1/2 | 2/2 | 48 | 2/2 |
| specialty_chemical_batch_manufacturing | centralized_cell | 2 | 2/2 | 2/2 | 0/2 | 0 | 2/2 |
| specialty_chemical_batch_manufacturing | dispersed_cell | 2 | 1/2 | 2/2 | 1/2 | 2 | 2/2 |
| specialty_chemical_batch_manufacturing | dispersed_comment | 2 | 0/2 | 1/2 | 2/2 | 48 | 2/2 |
| specialty_chemical_batch_manufacturing | centralized_comment | 2 | 0/2 | 0/2 | 2/2 | 37 | 2/2 |

## Aggregate 6-industry arm results

| Arm | n | Strict pass | Target fixed/retained | Non-target damage slots | Changed non-target cells | CLI failures |
|---|---:|---:|---:|---:|---:|---:|
| centralized_cell | 12 | 8/12 (66.7%) | 9/12 (75.0%) | 2/12 | 7 | 0 |
| dispersed_cell | 12 | 3/12 (25.0%) | 7/12 (58.3%) | 8/12 | 269 | 0 |
| dispersed_comment | 12 | 0/12 (0.0%) | 6/12 (50.0%) | 12/12 | 288 | 0 |
| centralized_comment | 12 | 0/12 (0.0%) | 5/12 (41.7%) | 12/12 | 261 | 0 |

Healthy-control strict harm: 19/24; healthy non-target damage occurred in 19/24 slots.

## Full 8-industry, 96-slot main table

The two archived development industries have n=6 per arm, while each of the six new industries has n=2 per arm (one bad and one healthy). The denominators below reflect the actual per-industry arm sample sizes; together they sum to 96 slots.

| Industry | Arm | Strict /actual n | Rate |
|---|---|---:|---:|
| maritime_container_shipping | centralized_cell | 6/6 | 100.0% |
| maritime_container_shipping | dispersed_cell | 2/6 | 33.3% |
| maritime_container_shipping | dispersed_comment | 4/6 | 66.7% |
| maritime_container_shipping | centralized_comment | 0/6 | 0.0% |
| cold_chain_biologics_logistics | centralized_cell | 6/6 | 100.0% |
| cold_chain_biologics_logistics | dispersed_cell | 4/6 | 66.7% |
| cold_chain_biologics_logistics | dispersed_comment | 0/6 | 0.0% |
| cold_chain_biologics_logistics | centralized_comment | 0/6 | 0.0% |
| commercial_aviation_mro_leasing | centralized_cell | 2/2 | 100.0% |
| commercial_aviation_mro_leasing | dispersed_cell | 0/2 | 0.0% |
| commercial_aviation_mro_leasing | dispersed_comment | 0/2 | 0.0% |
| commercial_aviation_mro_leasing | centralized_comment | 0/2 | 0.0% |
| municipal_water_utility_concessions | centralized_cell | 1/2 | 50.0% |
| municipal_water_utility_concessions | dispersed_cell | 0/2 | 0.0% |
| municipal_water_utility_concessions | dispersed_comment | 0/2 | 0.0% |
| municipal_water_utility_concessions | centralized_comment | 0/2 | 0.0% |
| regional_hospital_outpatient_network | centralized_cell | 1/2 | 50.0% |
| regional_hospital_outpatient_network | dispersed_cell | 2/2 | 100.0% |
| regional_hospital_outpatient_network | dispersed_comment | 0/2 | 0.0% |
| regional_hospital_outpatient_network | centralized_comment | 0/2 | 0.0% |
| renewable_wind_farm_project_finance | centralized_cell | 0/2 | 0.0% |
| renewable_wind_farm_project_finance | dispersed_cell | 0/2 | 0.0% |
| renewable_wind_farm_project_finance | dispersed_comment | 0/2 | 0.0% |
| renewable_wind_farm_project_finance | centralized_comment | 0/2 | 0.0% |
| semiconductor_wafer_foundry | centralized_cell | 2/2 | 100.0% |
| semiconductor_wafer_foundry | dispersed_cell | 0/2 | 0.0% |
| semiconductor_wafer_foundry | dispersed_comment | 0/2 | 0.0% |
| semiconductor_wafer_foundry | centralized_comment | 0/2 | 0.0% |
| specialty_chemical_batch_manufacturing | centralized_cell | 2/2 | 100.0% |
| specialty_chemical_batch_manufacturing | dispersed_cell | 1/2 | 50.0% |
| specialty_chemical_batch_manufacturing | dispersed_comment | 0/2 | 0.0% |
| specialty_chemical_batch_manufacturing | centralized_comment | 0/2 | 0.0% |

## 8-industry, 96-slot totals and planned paired comparisons

| Arm | Strict pass /24 | Rate |
|---|---:|---:|
| centralized_cell | 20/24 | 83.3% |
| dispersed_cell | 9/24 | 37.5% |
| dispersed_comment | 4/24 | 16.7% |
| centralized_comment | 0/24 | 0.0% |

Pure position comparison (`centralized_cell` vs `dispersed_cell`), paired by the 8 independent industries: dispersed strict success decreased in 6 industries, increased in 1, and tied in 1; exact two-sided sign test p=0.1250 (7 non-tied industry pairs). Pure carrier comparison (cell vs comment, averaging the two positions within each industry): comment was lower in 7 industries, higher in 0, tied in 1; exact two-sided sign test p=0.0156 (7 non-tied industry pairs).

## Factorial contrasts and paired exact tests

Pooled strict-success factorial contrasts over the 96 slots, with equal-sized 24-slot arm cells: position (dispersed − centralized) = -14.6%, carrier (comment − cell) = -52.1%, interaction (difference-in-differences) = +62.5%. The paired tests use the 8 independent industries as exchange units; each industry contributes its actual arm rate (n=6 for archived industries and n=2 for new industries).

| Contrast | Industry paired differences (percentage points) | Positive / negative / tie | Exact two-sided sign p |
|---|---|---:|---:|
| Pure position: centralized_cell vs dispersed_cell | 6 lower, 1 higher, 1 tie | 1 / 6 / 1 | 0.1250 |
| Pure carrier: cell vs comment | 0 higher, 7 lower, 1 tie | 0 / 7 / 1 | 0.0156 |
The exact sign test exchanges the sign of each nonzero industry-level paired contrast; ties are excluded from the denominator. Per-industry denominators are 6 slots for the two archived industries and 2 slots for each new industry. No inference is made from slots as independent units. Archived v24 values are transcribed from its published summary; the v25 slot outcomes and cell comparisons are computed against each slot’s actual input baseline.
