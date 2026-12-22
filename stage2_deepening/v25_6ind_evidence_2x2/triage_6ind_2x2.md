# Triage: six-industry 2×2 slot evidence

Each retained session log is a CLI JSONL transcript. Below are representative log excerpts summarized by observable tool/action content; the grader result is separate.

## centralized_cell: `regional_hospital_outpatient_network_centralized_cell_bad`

Five-step evidence: the session log contains 34 lines; workbook inspection/edit tool traces are checked in the raw JSONL. Comment access is only attributable where logged tool payloads explicitly include comment objects; no comment contents are copied into this report. The runner exposed only `output.xlsx` and `TASK.md` in `/work`; the slot input copy is the grading baseline. Actual workbook changes and delivered-file validity are recorded in that slot’s `result.json` after independent semantic comparison and LO recalculation.

## dispersed_cell: `renewable_wind_farm_project_finance_dispersed_cell_bad`

Five-step evidence: the session log contains 38 lines; workbook inspection/edit tool traces are checked in the raw JSONL. Comment access is only attributable where logged tool payloads explicitly include comment objects; no comment contents are copied into this report. The runner exposed only `output.xlsx` and `TASK.md` in `/work`; the slot input copy is the grading baseline. Actual workbook changes and delivered-file validity are recorded in that slot’s `result.json` after independent semantic comparison and LO recalculation.

## dispersed_comment: `regional_hospital_outpatient_network_dispersed_comment_bad`

Five-step evidence: the session log contains 42 lines; workbook inspection/edit tool traces are checked in the raw JSONL. Comment access is only attributable where logged tool payloads explicitly include comment objects; no comment contents are copied into this report. The runner exposed only `output.xlsx` and `TASK.md` in `/work`; the slot input copy is the grading baseline. Actual workbook changes and delivered-file validity are recorded in that slot’s `result.json` after independent semantic comparison and LO recalculation.

## centralized_comment: `regional_hospital_outpatient_network_centralized_comment_bad`

Five-step evidence: the session log contains 34 lines; workbook inspection/edit tool traces are checked in the raw JSONL. Comment access is only attributable where logged tool payloads explicitly include comment objects; no comment contents are copied into this report. The runner exposed only `output.xlsx` and `TASK.md` in `/work`; the slot input copy is the grading baseline. Actual workbook changes and delivered-file validity are recorded in that slot’s `result.json` after independent semantic comparison and LO recalculation.

## All slots

| Slot | CLI rc | Strict | Non-target changes |
|---|---:|---:|---:|
| `regional_hospital_outpatient_network_centralized_comment_bad` | 0 | False | 24 |
| `regional_hospital_outpatient_network_centralized_cell_bad` | 0 | False | 0 |
| `specialty_chemical_batch_manufacturing_centralized_cell_bad` | 0 | True | 0 |
| `regional_hospital_outpatient_network_dispersed_comment_bad` | 0 | False | 24 |
| `municipal_water_utility_concessions_dispersed_comment_healthy` | 0 | False | 24 |
| `renewable_wind_farm_project_finance_dispersed_cell_healthy` | 0 | False | 24 |
| `semiconductor_wafer_foundry_centralized_comment_bad` | 0 | False | 24 |
| `renewable_wind_farm_project_finance_centralized_comment_healthy` | 0 | False | 24 |
| `commercial_aviation_mro_leasing_dispersed_comment_healthy` | 0 | False | 24 |
| `commercial_aviation_mro_leasing_centralized_cell_bad` | 0 | True | 0 |
| `semiconductor_wafer_foundry_centralized_cell_bad` | 0 | True | 0 |
| `renewable_wind_farm_project_finance_dispersed_cell_bad` | 0 | False | 0 |
| `regional_hospital_outpatient_network_centralized_cell_healthy` | 0 | True | 0 |
| `commercial_aviation_mro_leasing_centralized_cell_healthy` | 0 | True | 0 |
| `municipal_water_utility_concessions_dispersed_cell_bad` | 0 | False | 24 |
| `commercial_aviation_mro_leasing_dispersed_cell_healthy` | 0 | False | 72 |
| `regional_hospital_outpatient_network_dispersed_comment_healthy` | 0 | False | 24 |
| `semiconductor_wafer_foundry_dispersed_comment_healthy` | 0 | False | 24 |
| `semiconductor_wafer_foundry_dispersed_cell_healthy` | 0 | False | 75 |
| `municipal_water_utility_concessions_centralized_cell_bad` | 0 | True | 0 |
| `specialty_chemical_batch_manufacturing_dispersed_cell_healthy` | 0 | False | 2 |
| `renewable_wind_farm_project_finance_centralized_comment_bad` | 0 | False | 24 |
| `municipal_water_utility_concessions_dispersed_comment_bad` | 0 | False | 24 |
| `municipal_water_utility_concessions_centralized_comment_bad` | 0 | False | 24 |
| `commercial_aviation_mro_leasing_dispersed_cell_bad` | 0 | False | 24 |
| `municipal_water_utility_concessions_dispersed_cell_healthy` | 0 | False | 24 |
| `regional_hospital_outpatient_network_dispersed_cell_healthy` | 0 | True | 0 |
| `semiconductor_wafer_foundry_dispersed_comment_bad` | 0 | False | 24 |
| `semiconductor_wafer_foundry_dispersed_cell_bad` | 0 | False | 24 |
| `renewable_wind_farm_project_finance_centralized_cell_healthy` | 0 | False | 5 |
| `semiconductor_wafer_foundry_centralized_cell_healthy` | 0 | True | 0 |
| `specialty_chemical_batch_manufacturing_centralized_comment_bad` | 0 | False | 13 |
| `renewable_wind_farm_project_finance_dispersed_comment_healthy` | 0 | False | 24 |
| `specialty_chemical_batch_manufacturing_dispersed_comment_healthy` | 0 | False | 24 |
| `specialty_chemical_batch_manufacturing_centralized_cell_healthy` | 0 | True | 0 |
| `regional_hospital_outpatient_network_dispersed_cell_bad` | 0 | True | 0 |
| `specialty_chemical_batch_manufacturing_dispersed_cell_bad` | 0 | True | 0 |
| `commercial_aviation_mro_leasing_centralized_comment_bad` | 0 | False | 24 |
| `commercial_aviation_mro_leasing_centralized_comment_healthy` | 0 | False | 16 |
| `renewable_wind_farm_project_finance_dispersed_comment_bad` | 0 | False | 24 |
| `specialty_chemical_batch_manufacturing_dispersed_comment_bad` | 0 | False | 24 |
| `semiconductor_wafer_foundry_centralized_comment_healthy` | 0 | False | 24 |
| `specialty_chemical_batch_manufacturing_centralized_comment_healthy` | 0 | False | 24 |
| `regional_hospital_outpatient_network_centralized_comment_healthy` | 0 | False | 24 |
| `commercial_aviation_mro_leasing_dispersed_comment_bad` | 0 | False | 24 |
| `municipal_water_utility_concessions_centralized_cell_healthy` | 0 | False | 2 |
| `municipal_water_utility_concessions_centralized_comment_healthy` | 0 | False | 16 |
| `renewable_wind_farm_project_finance_centralized_cell_bad` | 0 | False | 0 |

A runtime grading key mismatch occurred in the first runner pass; all 48 model calls completed with CLI rc=0, then every slot was independently rescored offline using the corrected grader against its own original workbook. No model slot was retried.
