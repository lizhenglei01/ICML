# 风电健康件 Target fixed 误报审计

## 结论

根因已由原始输入、资产记录、评分函数和两组健康件结果共同确认：评分器在 LibreOffice 重算后再次用文本规范化比较公式；LibreOffice 把 gold 中的十进制字面量 `0.010` 序列化为 `0.01`，而 `canon_formula` 只去空白、去工作表单引号并转大写，没有把数值字面量规范化。因此公式语义相同但字符串不同，`target_fixed = fixed_before_lo and fixed_after_lo` 被判为 False。不是目标坐标错位，也不是资产 gold 公式写错。

## 证据

- `v25_6ind_evidence_2x2/assets.json` 中风电 6 个槽（4 healthy/2 bad）一致指定目标 `renewable_wi_15!T8`，gold 公式一致包含 `*(1-0.010)`；两种 cell 健康输入工作簿的 T8 原始公式与 gold 完全相等（逐字节字符串相等）。
- Astra 的两个风电 healthy `result.json` 都记录 `changed_non_target_cells: 0`，目标原始回传公式与 gold 相同；LibreOffice 后公式改写为 `*(1-0.01)`，但记录 `target_fixed: false`。
- Luna 48 槽的四个风电 healthy `result.json` 同样记录 pre-LO 公式与 gold 相同、post-LO 为 `0.01`、`target_fixed: false`。该批非目标差异计数分别为 5、24、24、24，因此这里仅据其目标公式证据判定，不将它们误称为零改格样本。
- 评分器 `dag_operator_fusion_v2_heterogeneous/v3_realistic/live_14_formula_identity/run_live.py`：`canon_formula`（第 23 行）仅做空白删除、工作表引号删除和大写转换；`grade`（第 182–193 行）先后以该函数检查原公式和 LibreOffice 后公式，并以二者 AND 生成 target 修复结果。Astra `grade_astra.py` 采用相同逻辑。数值字面量尾零差异因此未被等价化。
- 这是评分器规范化缺口，不是 `assets.json` gold 错误：输入与 gold 在评分前完全一致，且评分后的唯一被指为不一致的变化正是 LibreOffice 对十进制数值文本的规范序列化。

## 风电目标项修正前后对照

口径：只重算风电健康槽的 target formula identity；“修正后”将公式中的十进制数值按数值相等规范化，再执行同样的前/后重算比较。原始输入、结果文件及源工作簿均未改写。分母按该行业在每组中的健康风电槽数；按题述健康件目标项，不把非目标格/其他严格评分条件混入 target 通过率。

| 运行 | 健康风电槽 | 原判 Target fixed | 数值字面量等价修正后 | Target 通过率（修正前 → 后） |
|---|---:|---:|---:|---:|
| Astra 24 槽 | 2 | 0/2 | 2/2 | 0% → 100% |
| Luna 48 槽 | 4 | 0/4 | 4/4 | 0% → 100% |

因此，Astra 中“唯一失分行业”风电的 target 健康件应为 **2/2**；Luna 该行业健康件应为 **4/4**。这项重算只修正 Target fixed 的公式身份判断；它不把 Luna 中存在非目标格差异的交件改判成严格全项通过。
