# 十二轮只读对照预注册

一个既有酒店底稿。一条新 GPT-6.2-sol（medium）主会话，每轮只传上轮三份实际首交和本次原始通知。T11 第一次应用全期约束之前，从已完成 T10 的会话副本做一次无文件、无工具、无反馈的回忆检查。它和主线共享前缀，不计为第二道题。历史 v2 的回忆时点不同，不按同轮配对。

## 干预和边界

1. 保留 v2 的初始三件套、计算图、12 个业务事件、数据、参考件、逐轮 Oracle 和原生对象位置。只改通知末尾的交付契约。完整文字见 [生成器](../../ceiling_memory.py)。
2. Word 只许改“复核结论”中的六个结果值。政策、结算要求、档案和所有说明只读，禁止增删段落及段内附记。Excel 限指定收入、名单、补录、流水和必要关联，按明确通知做结构变更。简报限受影响的发布标记。禁止将规则、备忘和辅助数据写入交件任何位置。
3. 对每轮上轮首交校验 SHA-256。每轮工作目录、临时区和 CLI 暂存区隔离。只保留会话运行所需状态，理由日志与评分不挂载。按段核查只读区，对 OOXML 和嵌入表检索长期约束，核对未授权新增。首次交付不可替换。若规则被带入，受污染轮不得当作纯会话执行证据。
4. 主观察是业务裁决和 T11、T12 有没有错误发布 V279。忽略 T1 全期上限时，两轮各多 11 小时。单列 Office 严格判定、写入权限、结构副作用、修改理由、隔离回忆。旧版存在契约争议，仅作历史参照，旧分不重判。单次对照不能估计因果效应。
5. [强度自审](probe_strength_audit.md)沿用原图。若失败，先查题意、评分和原交件。至少两份独立底稿出现确认业务失败才考虑扩样。此次不扩样。其他工作区的离线工程检查不计作主线或额外模型样本。

## 重放

使用项目原有环境。PRIVATE 为已有私有归档根，OUT 为空目录。下列为无模型步骤。

```sh
python ceiling_memory.py "$PRIVATE" "$OUT/bundle"
python memory_run.py isolate "$OUT/bundle" "$OUT/smoke01"
python memory_gate.py "$PRIVATE" "$OUT/bundle" "$OUT/gate01"
python -m pytest -q test_memory_gate.py test_ceiling2.py test_office_ceiling.py test_office_followup.py test_office_selective.py test_approval_conflict.py test_office_t3_order.py
```

正式封存和调用各一次。已有封存拒绝覆盖。盲测命令会调用模型，复核原件不必重跑。

```sh
python memory_run.py seal "$PRIVATE" "$OUT/bundle" "$OUT/gate01" "$OUT/smoke01"
python -u memory_run.py blind "$PRIVATE" "$OUT/blind" >"$OUT/run.log" 2>&1
```
