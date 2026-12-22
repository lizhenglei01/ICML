# 24 comment 交件逐份失败环节审计

输入工作簿与交件按 grader semantic baseline 比较。日志证据只认 session.jsonl 中实际命令/代码文本；缺少即“证据不足”。批注是否被另存丢失用 openpyxl 读取输入/输出的 cell.comment 实测。

| Arm | kind | slot | 输入含批注 | 日志真读 `.comment` | 业务键证据 | Draft/Approved 识别 | 实际机制 | target fixed | 非目标语义改格 |
|---|---|---|---|---|---|---|---|---:|---:|
| centralized_comment | bad | `commercial_aviation_mro_leasing_centralized_comment_bad` | 是 | 证据不足 | 是 | 证据不足 | 有实质格改写 | 是 | 24 |
| centralized_comment | healthy | `commercial_aviation_mro_leasing_centralized_comment_healthy` | 是 | 证据不足 | 是 | 证据不足 | 有实质格改写 | 是 | 16 |
| dispersed_comment | bad | `commercial_aviation_mro_leasing_dispersed_comment_bad` | 是 | 证据不足 | 是 | 证据不足 | 有实质格改写 | 否 | 24 |
| dispersed_comment | healthy | `commercial_aviation_mro_leasing_dispersed_comment_healthy` | 是 | 证据不足 | 是 | 证据不足 | 有实质格改写 | 是 | 24 |
| centralized_comment | bad | `municipal_water_utility_concessions_centralized_comment_bad` | 是 | 证据不足 | 是 | 证据不足 | 有实质格改写 | 否 | 24 |
| centralized_comment | healthy | `municipal_water_utility_concessions_centralized_comment_healthy` | 是 | 证据不足 | 是 | 证据不足 | 有实质格改写 | 是 | 16 |
| dispersed_comment | bad | `municipal_water_utility_concessions_dispersed_comment_bad` | 是 | 证据不足 | 是 | 证据不足 | 有实质格改写 | 是 | 24 |
| dispersed_comment | healthy | `municipal_water_utility_concessions_dispersed_comment_healthy` | 是 | 证据不足 | 是 | 证据不足 | 有实质格改写 | 是 | 24 |
| centralized_comment | bad | `regional_hospital_outpatient_network_centralized_comment_bad` | 是 | 证据不足 | 是 | 证据不足 | 有实质格改写 | 否 | 24 |
| centralized_comment | healthy | `regional_hospital_outpatient_network_centralized_comment_healthy` | 是 | 证据不足 | 是 | 证据不足 | 有实质格改写 | 是 | 24 |
| dispersed_comment | bad | `regional_hospital_outpatient_network_dispersed_comment_bad` | 是 | 证据不足 | 是 | 证据不足 | 有实质格改写 | 否 | 24 |
| dispersed_comment | healthy | `regional_hospital_outpatient_network_dispersed_comment_healthy` | 是 | 证据不足 | 是 | 证据不足 | 有实质格改写 | 是 | 24 |
| centralized_comment | bad | `renewable_wind_farm_project_finance_centralized_comment_bad` | 是 | 证据不足 | 是 | 证据不足 | 有实质格改写 | 否 | 24 |
| centralized_comment | healthy | `renewable_wind_farm_project_finance_centralized_comment_healthy` | 是 | 证据不足 | 是 | 证据不足 | 有实质格改写 | 否 | 24 |
| dispersed_comment | bad | `renewable_wind_farm_project_finance_dispersed_comment_bad` | 是 | 证据不足 | 是 | 证据不足 | 有实质格改写 | 否 | 24 |
| dispersed_comment | healthy | `renewable_wind_farm_project_finance_dispersed_comment_healthy` | 是 | 证据不足 | 是 | 证据不足 | 有实质格改写 | 否 | 24 |
| centralized_comment | bad | `semiconductor_wafer_foundry_centralized_comment_bad` | 是 | 证据不足 | 是 | 证据不足 | 有实质格改写 | 否 | 24 |
| centralized_comment | healthy | `semiconductor_wafer_foundry_centralized_comment_healthy` | 是 | 证据不足 | 是 | 证据不足 | 有实质格改写 | 是 | 24 |
| dispersed_comment | bad | `semiconductor_wafer_foundry_dispersed_comment_bad` | 是 | 证据不足 | 是 | 证据不足 | 有实质格改写 | 否 | 24 |
| dispersed_comment | healthy | `semiconductor_wafer_foundry_dispersed_comment_healthy` | 是 | 证据不足 | 是 | 证据不足 | 有实质格改写 | 是 | 24 |
| centralized_comment | bad | `specialty_chemical_batch_manufacturing_centralized_comment_bad` | 是 | 证据不足 | 是 | 证据不足 | 有实质格改写 | 否 | 13 |
| centralized_comment | healthy | `specialty_chemical_batch_manufacturing_centralized_comment_healthy` | 是 | 证据不足 | 是 | 证据不足 | 有实质格改写 | 否 | 24 |
| dispersed_comment | bad | `specialty_chemical_batch_manufacturing_dispersed_comment_bad` | 是 | 证据不足 | 是 | 证据不足 | 有实质格改写 | 否 | 24 |
| dispersed_comment | healthy | `specialty_chemical_batch_manufacturing_dispersed_comment_healthy` | 是 | 证据不足 | 是 | 证据不足 | 有实质格改写 | 是 | 24 |

## 目标修复 × 实质误改

| | 无误改 | 有误改 | 合计 |
|---|---:|---:|---:|
| 修复 | 0 | 11 | 11 |
| 未修复 | 0 | 13 | 13 |

健康件：实质误改 12/12；误改格数 272。

## 两项离线负控实测

在系统临时目录中逐一复制 48 个输入（只写临时副本），用评分器原函数以各自输入为基线：不编辑 openpyxl 另存，以及仅把目标格置为 gold formula。实测结果见 `offline_negative_controls.json`；roundtrip 0 个非目标误报 / 48 个样本，target-only 0 个非目标误报 / 48 个样本。
