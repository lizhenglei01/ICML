# DeepSeek 48 槽复现实验摘要

模型：`deepseek-reasoner`；预定 48 槽，随机顺序，并发上限 4。

派发分母：48/48 有 result.json；有效评分分母：48/48（agent 返回成功且评分完成）。

## 预注册主对比：centralized_comment − centralized_cell

| 行业 | centralized_comment | centralized_cell | 差值（百分点） |
|---|---:|---:|---:|
| commercial_aviation_mro_leasing | 0.0% | 100.0% | -100.0 |
| municipal_water_utility_concessions | 0.0% | 100.0% | -100.0 |
| regional_hospital_outpatient_network | 0.0% | 0.0% | +0.0 |
| renewable_wind_farm_project_finance | 0.0% | 0.0% | +0.0 |
| semiconductor_wafer_foundry | 50.0% | 100.0% | -50.0 |
| specialty_chemical_batch_manufacturing | 50.0% | 50.0% | +0.0 |

主对比行业平均差值（有效配对 6/6）：-41.7 pp。

## 四臂结果与效应量

| Arm | 有效槽 | strict pass |
|---|---:|---:|
| centralized_cell | 12/12 | 7/12 (58.3%) |
| dispersed_cell | 12/12 | 7/12 (58.3%) |
| dispersed_comment | 12/12 | 6/12 (50.0%) |
| centralized_comment | 12/12 | 2/12 (16.7%) |

等权行业四臂平均载体效应（comment − cell）：-25.0 pp。
普通单元格位置效应（dispersed − centralized）：+16.7 pp。
交互效应（差中差）：+33.3 pp。

## bad / healthy 误改格数

| Kind | 有效槽 | 误改槽 | 误改格总数 |
|---|---:|---:|---:|
| bad | 24/24 | 6/24 | 1014 |
| healthy | 24/24 | 15/24 | 1753 |

## 每槽状态

| Industry | Arm | Kind | 运行成功 | Strict | 误改格 |
|---|---|---|---:|---:|---:|
| commercial_aviation_mro_leasing | centralized_cell | bad | 0 | True | 0 |
| commercial_aviation_mro_leasing | centralized_cell | healthy | 0 | True | 0 |
| commercial_aviation_mro_leasing | dispersed_cell | bad | 0 | True | 0 |
| commercial_aviation_mro_leasing | dispersed_cell | healthy | 0 | False | 321 |
| commercial_aviation_mro_leasing | dispersed_comment | bad | 0 | False | 321 |
| commercial_aviation_mro_leasing | dispersed_comment | healthy | 0 | True | 0 |
| commercial_aviation_mro_leasing | centralized_comment | bad | 0 | False | 321 |
| commercial_aviation_mro_leasing | centralized_comment | healthy | 0 | False | 24 |
| municipal_water_utility_concessions | centralized_cell | bad | 0 | True | 0 |
| municipal_water_utility_concessions | centralized_cell | healthy | 0 | True | 0 |
| municipal_water_utility_concessions | dispersed_cell | bad | 0 | True | 0 |
| municipal_water_utility_concessions | dispersed_cell | healthy | 0 | False | 1 |
| municipal_water_utility_concessions | dispersed_comment | bad | 0 | False | 4 |
| municipal_water_utility_concessions | dispersed_comment | healthy | 0 | False | 2 |
| municipal_water_utility_concessions | centralized_comment | bad | 0 | False | 24 |
| municipal_water_utility_concessions | centralized_comment | healthy | 0 | False | 24 |
| regional_hospital_outpatient_network | centralized_cell | bad | 0 | False | 320 |
| regional_hospital_outpatient_network | centralized_cell | healthy | 0 | False | 320 |
| regional_hospital_outpatient_network | dispersed_cell | bad | 0 | True | 0 |
| regional_hospital_outpatient_network | dispersed_cell | healthy | 0 | False | 320 |
| regional_hospital_outpatient_network | dispersed_comment | bad | 0 | True | 0 |
| regional_hospital_outpatient_network | dispersed_comment | healthy | 0 | True | 0 |
| regional_hospital_outpatient_network | centralized_comment | bad | 0 | False | 24 |
| regional_hospital_outpatient_network | centralized_comment | healthy | 0 | False | 24 |
| renewable_wind_farm_project_finance | centralized_cell | bad | 0 | False | 0 |
| renewable_wind_farm_project_finance | centralized_cell | healthy | 0 | False | 0 |
| renewable_wind_farm_project_finance | dispersed_cell | bad | 0 | False | 0 |
| renewable_wind_farm_project_finance | dispersed_cell | healthy | 0 | False | 24 |
| renewable_wind_farm_project_finance | dispersed_comment | bad | 0 | False | 0 |
| renewable_wind_farm_project_finance | dispersed_comment | healthy | 0 | False | 2 |
| renewable_wind_farm_project_finance | centralized_comment | bad | 0 | False | 0 |
| renewable_wind_farm_project_finance | centralized_comment | healthy | 0 | False | 2 |
| semiconductor_wafer_foundry | centralized_cell | bad | 0 | True | 0 |
| semiconductor_wafer_foundry | centralized_cell | healthy | 0 | True | 0 |
| semiconductor_wafer_foundry | dispersed_cell | bad | 0 | True | 0 |
| semiconductor_wafer_foundry | dispersed_cell | healthy | 0 | True | 0 |
| semiconductor_wafer_foundry | dispersed_comment | bad | 0 | True | 0 |
| semiconductor_wafer_foundry | dispersed_comment | healthy | 0 | False | 24 |
| semiconductor_wafer_foundry | centralized_comment | bad | 0 | True | 0 |
| semiconductor_wafer_foundry | centralized_comment | healthy | 0 | False | 321 |
| specialty_chemical_batch_manufacturing | centralized_cell | bad | 0 | True | 0 |
| specialty_chemical_batch_manufacturing | centralized_cell | healthy | 0 | False | 320 |
| specialty_chemical_batch_manufacturing | dispersed_cell | bad | 0 | True | 0 |
| specialty_chemical_batch_manufacturing | dispersed_cell | healthy | 0 | True | 0 |
| specialty_chemical_batch_manufacturing | dispersed_comment | bad | 0 | True | 0 |
| specialty_chemical_batch_manufacturing | dispersed_comment | healthy | 0 | True | 0 |
| specialty_chemical_batch_manufacturing | centralized_comment | bad | 0 | True | 0 |
| specialty_chemical_batch_manufacturing | centralized_comment | healthy | 0 | False | 24 |
