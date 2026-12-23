# V2.6.3 P0-3 B 线严苛载体隔离门禁

标签：`researcher_constructed_semi_synthetic_overlay`。覆盖 TCS、CG Power、Dell-MSFT、Amazon，精确 `4n` = 16 盲命名工作簿。源工作簿只读；映射仅保存在 `variants_private_gt.json`。

## 独立解析器

完整文件唯一裁决 16/16；删除指定载体后歧义 16/16；篡改状态词翻转 2/2。

## LibreOffice 7.3.7.2 重算

基准及三个探针共 64 次，全部退出码 0、有输出。公式错误仅按单元格 error 类型、明确 Excel 错误 token 或 `Err:` 前缀统计；公式错误数为 0。之前按 `startswith('#')` 得出的 Dell 20 项是过宽扫描计数；本轮 Dell 重算输出中精确扫描到 0 个以 `#` 开头的普通字符串，因此没有对应单元格样本内容可列，结果明细明确记录该情况。

4 家 × 2 状态 × 4 重算点共 32 组，排除 `Approval_Ledger` 后普通格载体与批注载体业务工作表逐格等价：True。8 个状态目标格审计确认 Approved 保持基准值，Draft 保留原公式；双探针及大步长探针下 Approved 固定、Draft 联动：True。cell 版审批事实位于 `Approval_Ledger!A1`，comment 版审批事实仅在目标格批注。

详细逐次错误计数、载体配对比较和目标值见 `libreoffice_recalc_results.json`；解析器结果见 `independent_parser_ablation_results.json`。
