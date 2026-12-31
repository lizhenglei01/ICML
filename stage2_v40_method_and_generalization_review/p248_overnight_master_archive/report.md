# P248 跨年夜归档

- [六问统一交账](six_questions_summary.md) 和 [四张主表](paper_four_tables_draft.md)
- [逐源覆盖](coverage.csv)、[匿名底稿总账](inventory.csv)、[逐槽结果](slots.csv)、[预算](budget.csv)、[门禁对照](gates.csv)、[原始报告指纹](references.csv)
- v11.4 开发与盲测去重 93，合并 v10 为 110。盲测 139 含六态 24。459 项属于 v11.5。新实测仅 18 次，归档新增 0 次。

用 Python 3 运行 verify.py 可离线核对公开账本。compile_archive.py 需在原研究目录内读取本地证据，源码摘录仅供审查，依赖的上游环境和工作簿未随附。匿名编号按原件摘要二次散列截断。逐槽只留短题号、档位、后端、判定和原因，codex 对应 GPT，agy 对应 Gemini。未发布原卷、金标、私测情景、答卷、命令轨迹或认证材料。

仅向 stage2-v26-review 提交本目录经白名单审查的文本。推送回执 push_receipt.json 在本机核对远端后生成，避免自引用。业务许可、历史复用条件和 v11.5 新样本实测仍待确认。
