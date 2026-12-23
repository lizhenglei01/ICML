# v27 P1-2 shortcut-free builder report

重写后重新生成了 48 份盲命名工作簿。comment 臂的 ApprovalLedger 状态列全部为 `PENDING_REVIEW`，25 条 `Approved`/`Draft` 状态只写在 25 个候选格的批注中；cell 臂只在台账单元格写状态，候选格批注为零。`public_parser.py` 的接口为 `parse(path: Path) -> dict`，只读取文件中真实存在的载体。

## 验收结果

- LibreOffice 7.3.7.2：48/48 重算成功，48/48 零公式错误。
- 原始工作簿公开解析：48/48 正确分类。
- 真实上游输入扰动及 LO 重算：48/48 的 Summary 均联动；每份有 11 或 12 个动态决策公式格变化。
- 从磁盘副本中清除目标审批状态列（cell 臂）或全部 25 条批注（comment 臂），保存后调用同一个 parser：48/48 返回 `AMBIGUOUS`。
- 8 种不读审批语义的攻击器命中率均低于 20%；具体比例记录在 `shortcut_free_audit.json`。
- 反向突变把目标行固定至 `Ops_5!H7` 后，`maximum_sheet` 攻击器命中 48/48（100%）。

以上验证均在临时副本上完成；未调用模型。
