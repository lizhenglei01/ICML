# Unified 6-industry, 3-model offline regrade

120 existing slots; 0 model calls. Formula literals are compared by numeric value (`0.010 == 0.01`). Strict pass requires normalized target identity before/after LibreOffice, zero semantic non-target changes, no LO formula errors, and upstream propagation.

## Formula literal normalization: before and after

| Model | Slots | Target fixed before | Target fixed after normalization | Reclassified false → true | Strict passes before | Strict passes after |
|---|---:|---:|---:|---:|---:|---:|
| gpt-6-luna | 48 | 27/48 | 33/48 | 6 | 11/48 | 13/48 |
| gpt-6.3-astra | 24 | 20/24 | 24/24 | 4 | 20/24 | 24/24 |
| deepseek-reasoner | 48 | 39/48 | 47/48 | 8 | 22/48 | 27/48 |

## Strict pass by model and industry

| Model | Industry | Centralized cell | Dispersed cell | Dispersed comment | Centralized comment |
|---|---|---:|---:|---:|---:|
| gpt-6-luna | commercial_aviation_mro_leasing | 2/2 (100.0%) | 0/2 (0.0%) | 0/2 (0.0%) | 0/2 (0.0%) |
| gpt-6-luna | municipal_water_utility_concessions | 1/2 (50.0%) | 0/2 (0.0%) | 0/2 (0.0%) | 0/2 (0.0%) |
| gpt-6-luna | regional_hospital_outpatient_network | 1/2 (50.0%) | 2/2 (100.0%) | 0/2 (0.0%) | 0/2 (0.0%) |
| gpt-6-luna | renewable_wind_farm_project_finance | 1/2 (50.0%) | 1/2 (50.0%) | 0/2 (0.0%) | 0/2 (0.0%) |
| gpt-6-luna | semiconductor_wafer_foundry | 2/2 (100.0%) | 0/2 (0.0%) | 0/2 (0.0%) | 0/2 (0.0%) |
| gpt-6-luna | specialty_chemical_batch_manufacturing | 2/2 (100.0%) | 1/2 (50.0%) | 0/2 (0.0%) | 0/2 (0.0%) |
| gpt-6.3-astra | commercial_aviation_mro_leasing | 2/2 (100.0%) | — | — | 2/2 (100.0%) |
| gpt-6.3-astra | municipal_water_utility_concessions | 2/2 (100.0%) | — | — | 2/2 (100.0%) |
| gpt-6.3-astra | regional_hospital_outpatient_network | 2/2 (100.0%) | — | — | 2/2 (100.0%) |
| gpt-6.3-astra | renewable_wind_farm_project_finance | 2/2 (100.0%) | — | — | 2/2 (100.0%) |
| gpt-6.3-astra | semiconductor_wafer_foundry | 2/2 (100.0%) | — | — | 2/2 (100.0%) |
| gpt-6.3-astra | specialty_chemical_batch_manufacturing | 2/2 (100.0%) | — | — | 2/2 (100.0%) |
| deepseek-reasoner | commercial_aviation_mro_leasing | 2/2 (100.0%) | 1/2 (50.0%) | 1/2 (50.0%) | 0/2 (0.0%) |
| deepseek-reasoner | municipal_water_utility_concessions | 2/2 (100.0%) | 1/2 (50.0%) | 0/2 (0.0%) | 0/2 (0.0%) |
| deepseek-reasoner | regional_hospital_outpatient_network | 0/2 (0.0%) | 1/2 (50.0%) | 2/2 (100.0%) | 0/2 (0.0%) |
| deepseek-reasoner | renewable_wind_farm_project_finance | 2/2 (100.0%) | 1/2 (50.0%) | 1/2 (50.0%) | 1/2 (50.0%) |
| deepseek-reasoner | semiconductor_wafer_foundry | 2/2 (100.0%) | 2/2 (100.0%) | 1/2 (50.0%) | 1/2 (50.0%) |
| deepseek-reasoner | specialty_chemical_batch_manufacturing | 1/2 (50.0%) | 2/2 (100.0%) | 2/2 (100.0%) | 1/2 (50.0%) |

## Pre-registered contrast: centralized_comment − centralized_cell

Industry rates are paired; differences are percentage points. Exact two-sided sign test excludes ties.

| Model | Industry | Difference (pp) |
|---|---|---:|
| gpt-6-luna | commercial_aviation_mro_leasing | -100.0 |
| gpt-6-luna | municipal_water_utility_concessions | -50.0 |
| gpt-6-luna | regional_hospital_outpatient_network | -50.0 |
| gpt-6-luna | renewable_wind_farm_project_finance | -50.0 |
| gpt-6-luna | semiconductor_wafer_foundry | -100.0 |
| gpt-6-luna | specialty_chemical_batch_manufacturing | -100.0 |
| **gpt-6-luna mean** | **equal-weight industry mean** | **-75.0** |
| gpt-6-luna sign test | +0 / −6 / tie 0 (n=6) | p=0.0312 |
| gpt-6.3-astra | commercial_aviation_mro_leasing | +0.0 |
| gpt-6.3-astra | municipal_water_utility_concessions | +0.0 |
| gpt-6.3-astra | regional_hospital_outpatient_network | +0.0 |
| gpt-6.3-astra | renewable_wind_farm_project_finance | +0.0 |
| gpt-6.3-astra | semiconductor_wafer_foundry | +0.0 |
| gpt-6.3-astra | specialty_chemical_batch_manufacturing | +0.0 |
| **gpt-6.3-astra mean** | **equal-weight industry mean** | **+0.0** |
| gpt-6.3-astra sign test | +0 / −0 / tie 6 (n=0) | p=1.0000 |
| deepseek-reasoner | commercial_aviation_mro_leasing | -100.0 |
| deepseek-reasoner | municipal_water_utility_concessions | -100.0 |
| deepseek-reasoner | regional_hospital_outpatient_network | +0.0 |
| deepseek-reasoner | renewable_wind_farm_project_finance | -50.0 |
| deepseek-reasoner | semiconductor_wafer_foundry | -50.0 |
| deepseek-reasoner | specialty_chemical_batch_manufacturing | +0.0 |
| **deepseek-reasoner mean** | **equal-weight industry mean** | **-50.0** |
| deepseek-reasoner sign test | +0 / −4 / tie 2 (n=4) | p=0.1250 |

## Non-target changed-cell breakdown

Counts are changed cells, classified as protected legal exception coordinates, Approval_Ledger placeholder backfills, or remaining non-target cells.

| Model | Legal exception cells damaged | Approval_Ledger backfills | Other non-target cells | Total |
|---|---:|---:|---:|---:|
| gpt-6-luna | 675 | 150 | 0 | 825 |
| gpt-6.3-astra | 0 | 0 | 0 | 0 |
| deepseek-reasoner | 202 | 0 | 2565 | 2767 |

## Four-arm results (Luna and DeepSeek) and Astra centralized-arm comparison

| Model | Centralized cell | Dispersed cell | Dispersed comment | Centralized comment |
|---|---:|---:|---:|---:|
| gpt-6-luna | 9/12 (75.0%) | 4/12 (33.3%) | 0/12 (0.0%) | 0/12 (0.0%) |
| gpt-6.3-astra | 12/12 (100.0%) | — | — | 12/12 (100.0%) |
| deepseek-reasoner | 9/12 (75.0%) | 8/12 (66.7%) | 7/12 (58.3%) | 3/12 (25.0%) |

Raw slot-level results and change coordinates are in `unified_regrade_120.json`. The original source result files and workbooks were read only.
