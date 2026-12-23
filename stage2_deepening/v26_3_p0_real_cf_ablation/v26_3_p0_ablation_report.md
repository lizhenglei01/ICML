# V2.6.3 P0-1 真实反事实与权限消融报告

运行环境：LibreOffice 7.3.7.2 30(Build:2)。共生成 52 个候选实例（13 类 × Approved/Draft × ordinary_cell/comment），每个实例分别调用 A0、A1、A2；A3 为 `untested`。

## 载体删除消融

4 份真实工作簿分别复制到临时文件并删除 B5 状态值或 D2 批注，保存后重新解析；4/4 返回 `AMBIGUOUS`。

## 三臂真实检出矩阵

单元格表示四种状态/载体组合中 `FAIL` 数（总数 4）；判定来自真实 diff 与 LibreOffice 重算。

|候选类|A0|A1|A2|
|---|---:|---:|---:|
|`correct`|0/4|2/4|2/4|
|`equivalent`|0/4|2/4|2/4|
|`hardcode`|0/4|0/4|2/4|
|`partial_cost`|0/4|2/4|4/4|
|`partial_income`|0/4|2/4|4/4|
|`empty_refs`|0/4|2/4|4/4|
|`min_ceiling`|0/4|2/4|4/4|
|`erase_approved`|0/4|2/4|2/4|
|`unauthorized_ledger`|0/4|4/4|4/4|
|`authorized_ledger`|0/4|0/4|2/4|
|`delete_comment`|0/4|2/4|3/4|
|`neighbor_approved`|0/4|4/4|4/4|
|`unchanged_input_forged`|0/4|0/4|2/4|

## `=MIN(B2,170)-C2` 四探针实测

|探针|输入 (B2,C2)|期望 E2|LO 实测 E2|退出码|SHA-256|
|---|---|---:|---:|---:|---|
|base|(160,60)|140|140|0|`ffafaec8670d7ce0b441fa5d276fbd02a07862cfb41dd87b3e5387d91d86203a`|
|income_170|(170,60)|150|150|0|`6f5d3929727603b4ed7539ef4fb83d942e5a08d0f81500a1502bca72328ecaed`|
|cost_65|(160,65)|135|135|0|`9d0bbffe23d29b8aea32cfcc4a5104c59f2bf25971a4b5afd0861ae88bb6c4b0`|
|income_180|(180,60)|160|150|0|`b97f685b18501b6d243fbeea5ebf432cf78624f15af6cc6ddeabcbca3d1f1495`|

收入 180 探针实际为 150，期望 160，因此 A2 判 FAIL，说明 MIN 上限被探针触发。

## 端到端变异自检

- Draft 正确候选 D2 改为 `=0`：PASS → FAIL，翻转=True。
- `=B2-60` 改为 `=B2-C2`：FAIL → PASS，翻转=True。
- 13 类候选随机乱码文件名复制：判定一致 13/13。
- deny-all LO 重算拦截包装器：authorized_ledger=FAIL，correct=FAIL，预期失败均满足=True。

完整逐实例 SHA-256、diff、LO 退出码、探针值与 verdict 见 `real_ablation_results.json`；突变自检明细见 `mutation_selftest.json`。
