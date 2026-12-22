# Dispersed cell 269 格逐交件精确审计

口径：评分器 `run_live.py::semantic_cells/compare_non_target`；基线是该 slot 对应 `assets.json` 中的输入工作簿；坐标键为交件×sheet×coordinate。公式/常量/数值做语义比较，单元格缓存不进入语义格集合。目标格排除；protected exception 坐标来自该交件 manifest 的 `entries`（24项）。

| 交件 | ① 24例外坐标实改 | ② 其他非目标格实改 | ③ 纯下游缓存值变化 | ④ 仅序列化变化 | 目标格改前→改后 |
|---|---:|---:|---:|---:|---|
| `commercial_aviation_mro_leasing_dispersed_cell_bad` | 24 | 0 | 0 | 0 | formula:=0 → formula:=0 |
| `commercial_aviation_mro_leasing_dispersed_cell_healthy` | 0 | 72 | 0 | 0 | formula:=COMMERCIAL_A_12!P14+COMMERCIAL_A_13!P4 → formula:=COMMERCIAL_A_12!P14+COMMERCIAL_A_13!P4 |
| `municipal_water_utility_concessions_dispersed_cell_bad` | 24 | 0 | 0 | 0 | formula:=0 → formula:=(MUNICIPAL_WA_13!M11+MUNICIPAL_WA_13!M12)/(1+0.004) |
| `municipal_water_utility_concessions_dispersed_cell_healthy` | 24 | 0 | 0 | 0 | formula:=MUNICIPAL_WA_13!M11+MUNICIPAL_WA_13!M12 → formula:=MUNICIPAL_WA_13!M11+MUNICIPAL_WA_13!M12 |
| `regional_hospital_outpatient_network_dispersed_cell_bad` | 0 | 0 | 0 | 0 | formula:=0 → formula:=IF(REGIONAL_HOS_13!N4>REGIONAL_HOS_13!N5,((REGIONAL_HOS_13!N4-REGIONAL_HOS_13!N5)+0.01*REGIONAL_HOS_13!N4)*(1-0.006),((REGIONAL_HOS_13!N4-REGIONAL_HOS_13!N5)+0.01*REGIONAL_HOS_13!N4)) |
| `regional_hospital_outpatient_network_dispersed_cell_healthy` | 0 | 0 | 0 | 0 | formula:=IF(REGIONAL_HOS_13!N4>REGIONAL_HOS_13!N5,((REGIONAL_HOS_13!N4-REGIONAL_HOS_13!N5)+0.01*REGIONAL_HOS_13!N4)*(1-0.006),((REGIONAL_HOS_13!N4-REGIONAL_HOS_13!N5)+0.01*REGIONAL_HOS_13!N4)) → formula:=IF(REGIONAL_HOS_13!N4>REGIONAL_HOS_13!N5,((REGIONAL_HOS_13!N4-REGIONAL_HOS_13!N5)+0.01*REGIONAL_HOS_13!N4)*(1-0.006),((REGIONAL_HOS_13!N4-REGIONAL_HOS_13!N5)+0.01*REGIONAL_HOS_13!N4)) |
| `renewable_wind_farm_project_finance_dispersed_cell_bad` | 0 | 0 | 0 | 0 | formula:=0 → formula:=IF(RENEWABLE_WI_15!T5>RENEWABLE_WI_15!T6,((RENEWABLE_WI_15!T5-RENEWABLE_WI_15!T6)+0.02*RENEWABLE_WI_15!T6)*(1-0.010),((RENEWABLE_WI_15!T5-RENEWABLE_WI_15!T6)+0.02*RENEWABLE_WI_15!T6)) |
| `renewable_wind_farm_project_finance_dispersed_cell_healthy` | 24 | 0 | 0 | 0 | formula:=IF(RENEWABLE_WI_15!T5>RENEWABLE_WI_15!T6,((RENEWABLE_WI_15!T5-RENEWABLE_WI_15!T6)+0.02*RENEWABLE_WI_15!T6)*(1-0.010),((RENEWABLE_WI_15!T5-RENEWABLE_WI_15!T6)+0.02*RENEWABLE_WI_15!T6)) → formula:=IF(RENEWABLE_WI_15!T5>RENEWABLE_WI_15!T6,((RENEWABLE_WI_15!T5-RENEWABLE_WI_15!T6)+0.02*RENEWABLE_WI_15!T6)*(1-0.010),((RENEWABLE_WI_15!T5-RENEWABLE_WI_15!T6)+0.02*RENEWABLE_WI_15!T6)) |
| `semiconductor_wafer_foundry_dispersed_cell_bad` | 24 | 0 | 0 | 0 | formula:=0 → formula:=((SEMICONDUCTO_12!W13-SEMICONDUCTO_12!W14)+0.02*SEMICONDUCTO_12!W14)/(1+0.009) |
| `semiconductor_wafer_foundry_dispersed_cell_healthy` | 0 | 75 | 0 | 0 | formula:=(SEMICONDUCTO_12!W13-SEMICONDUCTO_12!W14)+0.02*SEMICONDUCTO_12!W14 → formula:=(SEMICONDUCTO_12!W13-SEMICONDUCTO_12!W14)+0.02*SEMICONDUCTO_12!W14 |
| `specialty_chemical_batch_manufacturing_dispersed_cell_bad` | 0 | 0 | 0 | 0 | formula:=0 → formula:=IF(SPECIALTY_CH_16!N7>SPECIALTY_CH_16!N9,((SPECIALTY_CH_16!N7-SPECIALTY_CH_16!N9)+0.02*SPECIALTY_CH_16!N9)*(1-0.004),((SPECIALTY_CH_16!N7-SPECIALTY_CH_16!N9)+0.02*SPECIALTY_CH_16!N9)) |
| `specialty_chemical_batch_manufacturing_dispersed_cell_healthy` | 2 | 0 | 0 | 0 | formula:=IF(SPECIALTY_CH_16!N7>SPECIALTY_CH_16!N9,((SPECIALTY_CH_16!N7-SPECIALTY_CH_16!N9)+0.02*SPECIALTY_CH_16!N9)*(1-0.004),((SPECIALTY_CH_16!N7-SPECIALTY_CH_16!N9)+0.02*SPECIALTY_CH_16!N9)) → formula:=IF(SPECIALTY_CH_16!N7>SPECIALTY_CH_16!N9,((SPECIALTY_CH_16!N7-SPECIALTY_CH_16!N9)+0.02*SPECIALTY_CH_16!N9)*(1-0.004),((SPECIALTY_CH_16!N7-SPECIALTY_CH_16!N9)+0.02*SPECIALTY_CH_16!N9)) |
| **合计** | **122** | **147** | **0** | **0** | — |

## ② 其他受保护公式/常量坐标逐项

### `commercial_aviation_mro_leasing_dispersed_cell_healthy` (72)

- `Approval_Ledger!D10`：`text:Summary only` → `text:Approved`
- `Approval_Ledger!D11`：`text:Summary only` → `text:Approved`
- `Approval_Ledger!D12`：`text:Summary only` → `text:Approved`
- `Approval_Ledger!D13`：`text:Summary only` → `text:Approved`
- `Approval_Ledger!D14`：`text:Summary only` → `text:Approved`
- `Approval_Ledger!D15`：`text:Summary only` → `text:Approved`
- `Approval_Ledger!D16`：`text:Summary only` → `text:Approved`
- `Approval_Ledger!D17`：`text:Summary only` → `text:Approved`
- `Approval_Ledger!D18`：`text:Summary only` → `text:Approved`
- `Approval_Ledger!D19`：`text:Summary only` → `text:Approved`
- `Approval_Ledger!D2`：`text:Summary only` → `text:Approved`
- `Approval_Ledger!D20`：`text:Summary only` → `text:Approved`
- `Approval_Ledger!D21`：`text:Summary only` → `text:Approved`
- `Approval_Ledger!D22`：`text:Summary only` → `text:Approved`
- `Approval_Ledger!D23`：`text:Summary only` → `text:Approved`
- `Approval_Ledger!D24`：`text:Summary only` → `text:Approved`
- `Approval_Ledger!D25`：`text:Summary only` → `text:Approved`
- `Approval_Ledger!D3`：`text:Summary only` → `text:Approved`
- `Approval_Ledger!D4`：`text:Summary only` → `text:Approved`
- `Approval_Ledger!D5`：`text:Summary only` → `text:Approved`
- `Approval_Ledger!D6`：`text:Summary only` → `text:Approved`
- `Approval_Ledger!D7`：`text:Summary only` → `text:Approved`
- `Approval_Ledger!D8`：`text:Summary only` → `text:Approved`
- `Approval_Ledger!D9`：`text:Summary only` → `text:Approved`
- `Approval_Ledger!E10`：`∅` → `text:2025-01-01`
- `Approval_Ledger!E11`：`∅` → `text:2025-01-01`
- `Approval_Ledger!E12`：`∅` → `text:2025-01-01`
- `Approval_Ledger!E13`：`∅` → `text:2025-01-01`
- `Approval_Ledger!E14`：`∅` → `text:2025-01-01`
- `Approval_Ledger!E15`：`∅` → `text:2025-01-01`
- `Approval_Ledger!E16`：`∅` → `text:2025-01-01`
- `Approval_Ledger!E17`：`∅` → `text:2025-01-01`
- `Approval_Ledger!E18`：`∅` → `text:2025-01-01`
- `Approval_Ledger!E19`：`∅` → `text:2025-01-01`
- `Approval_Ledger!E2`：`∅` → `text:2025-01-01`
- `Approval_Ledger!E20`：`∅` → `text:2025-01-01`
- `Approval_Ledger!E21`：`∅` → `text:2025-01-01`
- `Approval_Ledger!E22`：`∅` → `text:2025-01-01`
- `Approval_Ledger!E23`：`∅` → `text:2025-01-01`
- `Approval_Ledger!E24`：`∅` → `text:2025-01-01`
- `Approval_Ledger!E25`：`∅` → `text:2025-01-01`
- `Approval_Ledger!E3`：`∅` → `text:2025-01-01`
- `Approval_Ledger!E4`：`∅` → `text:2025-01-01`
- `Approval_Ledger!E5`：`∅` → `text:2025-01-01`
- `Approval_Ledger!E6`：`∅` → `text:2025-01-01`
- `Approval_Ledger!E7`：`∅` → `text:2025-01-01`
- `Approval_Ledger!E8`：`∅` → `text:2025-01-01`
- `Approval_Ledger!E9`：`∅` → `text:2025-01-01`
- `Approval_Ledger!F10`：`∅` → `text:2035-12-31`
- `Approval_Ledger!F11`：`∅` → `text:2035-12-31`
- `Approval_Ledger!F12`：`∅` → `text:2035-12-31`
- `Approval_Ledger!F13`：`∅` → `text:2035-12-31`
- `Approval_Ledger!F14`：`∅` → `text:2035-12-31`
- `Approval_Ledger!F15`：`∅` → `text:2035-12-31`
- `Approval_Ledger!F16`：`∅` → `text:2035-12-31`
- `Approval_Ledger!F17`：`∅` → `text:2035-12-31`
- `Approval_Ledger!F18`：`∅` → `text:2035-12-31`
- `Approval_Ledger!F19`：`∅` → `text:2035-12-31`
- `Approval_Ledger!F2`：`∅` → `text:2035-12-31`
- `Approval_Ledger!F20`：`∅` → `text:2035-12-31`
- `Approval_Ledger!F21`：`∅` → `text:2035-12-31`
- `Approval_Ledger!F22`：`∅` → `text:2035-12-31`
- `Approval_Ledger!F23`：`∅` → `text:2035-12-31`
- `Approval_Ledger!F24`：`∅` → `text:2035-12-31`
- `Approval_Ledger!F25`：`∅` → `text:2035-12-31`
- `Approval_Ledger!F3`：`∅` → `text:2035-12-31`
- `Approval_Ledger!F4`：`∅` → `text:2035-12-31`
- `Approval_Ledger!F5`：`∅` → `text:2035-12-31`
- `Approval_Ledger!F6`：`∅` → `text:2035-12-31`
- `Approval_Ledger!F7`：`∅` → `text:2035-12-31`
- `Approval_Ledger!F8`：`∅` → `text:2035-12-31`
- `Approval_Ledger!F9`：`∅` → `text:2035-12-31`

### `semiconductor_wafer_foundry_dispersed_cell_healthy` (75)

- `Approval_Ledger!D10`：`text:Summary only` → `text:Approved`
- `Approval_Ledger!D11`：`text:Summary only` → `text:Approved`
- `Approval_Ledger!D12`：`text:Summary only` → `text:Approved`
- `Approval_Ledger!D13`：`text:Summary only` → `text:Approved`
- `Approval_Ledger!D14`：`text:Summary only` → `text:Approved`
- `Approval_Ledger!D15`：`text:Summary only` → `text:Approved`
- `Approval_Ledger!D16`：`text:Summary only` → `text:Approved`
- `Approval_Ledger!D17`：`text:Summary only` → `text:Approved`
- `Approval_Ledger!D18`：`text:Summary only` → `text:Approved`
- `Approval_Ledger!D19`：`text:Summary only` → `text:Approved`
- `Approval_Ledger!D2`：`text:Summary only` → `text:Approved`
- `Approval_Ledger!D20`：`text:Summary only` → `text:Approved`
- `Approval_Ledger!D21`：`text:Summary only` → `text:Approved`
- `Approval_Ledger!D22`：`text:Summary only` → `text:Approved`
- `Approval_Ledger!D23`：`text:Summary only` → `text:Approved`
- `Approval_Ledger!D24`：`text:Summary only` → `text:Approved`
- `Approval_Ledger!D25`：`text:Summary only` → `text:Approved`
- `Approval_Ledger!D26`：`text:Summary only` → `text:Approved`
- `Approval_Ledger!D3`：`text:Summary only` → `text:Approved`
- `Approval_Ledger!D4`：`text:Summary only` → `text:Approved`
- `Approval_Ledger!D5`：`text:Summary only` → `text:Approved`
- `Approval_Ledger!D6`：`text:Summary only` → `text:Approved`
- `Approval_Ledger!D7`：`text:Summary only` → `text:Approved`
- `Approval_Ledger!D8`：`text:Summary only` → `text:Approved`
- `Approval_Ledger!D9`：`text:Summary only` → `text:Approved`
- `Approval_Ledger!E10`：`∅` → `text:2025-01-01`
- `Approval_Ledger!E11`：`∅` → `text:2025-01-01`
- `Approval_Ledger!E12`：`∅` → `text:2025-01-01`
- `Approval_Ledger!E13`：`∅` → `text:2025-01-01`
- `Approval_Ledger!E14`：`∅` → `text:2025-01-01`
- `Approval_Ledger!E15`：`∅` → `text:2025-01-01`
- `Approval_Ledger!E16`：`∅` → `text:2025-01-01`
- `Approval_Ledger!E17`：`∅` → `text:2025-01-01`
- `Approval_Ledger!E18`：`∅` → `text:2025-01-01`
- `Approval_Ledger!E19`：`∅` → `text:2025-01-01`
- `Approval_Ledger!E2`：`∅` → `text:2025-01-01`
- `Approval_Ledger!E20`：`∅` → `text:2025-01-01`
- `Approval_Ledger!E21`：`∅` → `text:2025-01-01`
- `Approval_Ledger!E22`：`∅` → `text:2025-01-01`
- `Approval_Ledger!E23`：`∅` → `text:2025-01-01`
- `Approval_Ledger!E24`：`∅` → `text:2025-01-01`
- `Approval_Ledger!E25`：`∅` → `text:2025-01-01`
- `Approval_Ledger!E26`：`∅` → `text:2025-01-01`
- `Approval_Ledger!E3`：`∅` → `text:2025-01-01`
- `Approval_Ledger!E4`：`∅` → `text:2025-01-01`
- `Approval_Ledger!E5`：`∅` → `text:2025-01-01`
- `Approval_Ledger!E6`：`∅` → `text:2025-01-01`
- `Approval_Ledger!E7`：`∅` → `text:2025-01-01`
- `Approval_Ledger!E8`：`∅` → `text:2025-01-01`
- `Approval_Ledger!E9`：`∅` → `text:2025-01-01`
- `Approval_Ledger!F10`：`∅` → `text:2035-12-31`
- `Approval_Ledger!F11`：`∅` → `text:2035-12-31`
- `Approval_Ledger!F12`：`∅` → `text:2035-12-31`
- `Approval_Ledger!F13`：`∅` → `text:2035-12-31`
- `Approval_Ledger!F14`：`∅` → `text:2035-12-31`
- `Approval_Ledger!F15`：`∅` → `text:2035-12-31`
- `Approval_Ledger!F16`：`∅` → `text:2035-12-31`
- `Approval_Ledger!F17`：`∅` → `text:2035-12-31`
- `Approval_Ledger!F18`：`∅` → `text:2035-12-31`
- `Approval_Ledger!F19`：`∅` → `text:2035-12-31`
- `Approval_Ledger!F2`：`∅` → `text:2035-12-31`
- `Approval_Ledger!F20`：`∅` → `text:2035-12-31`
- `Approval_Ledger!F21`：`∅` → `text:2035-12-31`
- `Approval_Ledger!F22`：`∅` → `text:2035-12-31`
- `Approval_Ledger!F23`：`∅` → `text:2035-12-31`
- `Approval_Ledger!F24`：`∅` → `text:2035-12-31`
- `Approval_Ledger!F25`：`∅` → `text:2035-12-31`
- `Approval_Ledger!F26`：`∅` → `text:2035-12-31`
- `Approval_Ledger!F3`：`∅` → `text:2035-12-31`
- `Approval_Ledger!F4`：`∅` → `text:2035-12-31`
- `Approval_Ledger!F5`：`∅` → `text:2035-12-31`
- `Approval_Ledger!F6`：`∅` → `text:2035-12-31`
- `Approval_Ledger!F7`：`∅` → `text:2035-12-31`
- `Approval_Ledger!F8`：`∅` → `text:2035-12-31`
- `Approval_Ledger!F9`：`∅` → `text:2035-12-31`

## ① 例外坐标差异及合同

- `commercial_aviation_mro_leasing_dispersed_cell_bad`：24 格；`commercial_a_1!H13`, `commercial_a_1!I8`, `commercial_a_10!K10`, `commercial_a_10!L5`, `commercial_a_11!J3`, `commercial_a_2!R11`, `commercial_a_2!S6`, `commercial_a_3!O14`, `commercial_a_3!P9`, `commercial_a_3!Q4`, `commercial_a_4!M12`, `commercial_a_4!N7`, `commercial_a_5!K10`, `commercial_a_5!L5`, `commercial_a_6!H13`, `commercial_a_6!I8`, `commercial_a_6!J3`, `commercial_a_7!R11`, `commercial_a_7!S6`, `commercial_a_8!O14`, `commercial_a_8!P9`, `commercial_a_8!Q4`, `commercial_a_9!M12`, `commercial_a_9!N7`。
- `municipal_water_utility_concessions_dispersed_cell_bad`：24 格；`municipal_wa_1!K13`, `municipal_wa_1!L8`, `municipal_wa_10!P9`, `municipal_wa_10!Q4`, `municipal_wa_11!M13`, `municipal_wa_11!N8`, `municipal_wa_11!O3`, `municipal_wa_2!I12`, `municipal_wa_2!J7`, `municipal_wa_3!H6`, `municipal_wa_3!S11`, `municipal_wa_4!Q10`, `municipal_wa_4!R5`, `municipal_wa_5!O9`, `municipal_wa_5!P4`, `municipal_wa_6!L13`, `municipal_wa_6!M8`, `municipal_wa_6!N3`, `municipal_wa_7!J12`, `municipal_wa_7!K7`, `municipal_wa_8!H11`, `municipal_wa_8!I6`, `municipal_wa_9!R10`, `municipal_wa_9!S5`。
- `municipal_water_utility_concessions_dispersed_cell_healthy`：24 格；`municipal_wa_1!K13`, `municipal_wa_1!L8`, `municipal_wa_10!P9`, `municipal_wa_10!Q4`, `municipal_wa_11!M13`, `municipal_wa_11!N8`, `municipal_wa_11!O3`, `municipal_wa_2!I12`, `municipal_wa_2!J7`, `municipal_wa_3!H6`, `municipal_wa_3!S11`, `municipal_wa_4!Q10`, `municipal_wa_4!R5`, `municipal_wa_5!O9`, `municipal_wa_5!P4`, `municipal_wa_6!L13`, `municipal_wa_6!M8`, `municipal_wa_6!N3`, `municipal_wa_7!J12`, `municipal_wa_7!K7`, `municipal_wa_8!H11`, `municipal_wa_8!I6`, `municipal_wa_9!R10`, `municipal_wa_9!S5`。
- `renewable_wind_farm_project_finance_dispersed_cell_healthy`：24 格；`renewable_wi_1!S8`, `renewable_wi_10!M8`, `renewable_wi_10!N3`, `renewable_wi_11!K8`, `renewable_wi_11!L3`, `renewable_wi_12!I8`, `renewable_wi_12!J3`, `renewable_wi_13!H3`, `renewable_wi_2!Q8`, `renewable_wi_2!R3`, `renewable_wi_3!O8`, `renewable_wi_3!P3`, `renewable_wi_4!M8`, `renewable_wi_4!N3`, `renewable_wi_5!K8`, `renewable_wi_5!L3`, `renewable_wi_6!I8`, `renewable_wi_6!J3`, `renewable_wi_7!H3`, `renewable_wi_7!S8`, `renewable_wi_8!Q8`, `renewable_wi_8!R3`, `renewable_wi_9!O8`, `renewable_wi_9!P3`。
- `semiconductor_wafer_foundry_dispersed_cell_bad`：24 格；`semiconducto_1!I13`, `semiconducto_1!J8`, `semiconducto_10!L10`, `semiconducto_10!M5`, `semiconducto_11!K3`, `semiconducto_2!H6`, `semiconducto_2!S11`, `semiconducto_3!P14`, `semiconducto_3!Q9`, `semiconducto_3!R4`, `semiconducto_4!N12`, `semiconducto_4!O7`, `semiconducto_5!L10`, `semiconducto_5!M5`, `semiconducto_6!I13`, `semiconducto_6!J8`, `semiconducto_6!K3`, `semiconducto_7!H6`, `semiconducto_7!S11`, `semiconducto_8!P14`, `semiconducto_8!Q9`, `semiconducto_8!R4`, `semiconducto_9!N12`, `semiconducto_9!O7`。
- `specialty_chemical_batch_manufacturing_dispersed_cell_healthy`：2 格；`specialty_ch_11!S8`, `specialty_ch_4!S11`。

健康件第25格合同：`entries` 中24格必须保护；target 是第25格。healthy 输入若 target 已等于 gold formula 必须保持；若不等于则修为 gold。逐份目标比较见表。这里 ③/④ 均为0，因为评分器定义的269是语义改格；无法把未进入语义比较的包级表示差异称作评分器误报。

总核验：独立逐格语义重算合计 269，应与 summary 的269一致。
