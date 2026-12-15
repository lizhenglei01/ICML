# 一题八轮压力探针

[实测强度](probe_strength_audit.md)在正式验收前已交付。一个酒店底稿，一次有状态会话。第一轮只给公开的三份原稿和通知，之后只输入前轮首次交件与新通知。冻结版以 8 轮目标状态分别计分，错误不会改变下一轮的标准，也不会用参考件替换首交。日志合规单列。

|冻结前检查|结果|
|---|---|
|8 次结算的 88 种补全|Python 与 SQLite 一致。补全共用公开事实、作用域预处理及初始计算图，决策和关键票据分别执行。|
|遮蔽|7 类事实与 8 个通知均有改变结果的备选。接件映射遮蔽一对，保持一一对应。|
|置换|记录倒序、编号对换、二者同时变化，24 个逐轮对照通过。|
|原生验证|8 份正例、2 份等价表达通过，24 份故障交件在预期分层被拦。重算只复制流水算术到 Calc 隔离副本，使用实值及一组隐藏变动。|
|泄露|固定文档与 ZIP 时间，旧编号公式无命中，检查首轮页序及证据排列，禁止隐藏数据。旧通用规则会拒绝所有批注及条件格式。新模式仅允许 C5 的一条业务批注和 E6 的负数条件格式，原诊断单独保存。|
|构建问题|最早撤回轮渲染不支持净变化为零，已改用初版重置。T4 复现时 JSON 键排序改变了通知顺序，已恢复种子原顺序。首次插行对照仅触发结构检查，补全全部业务行的原位检查后再验收。|

运行环境沿用原项目的 Python、Worldloom、Node Office 工具、Linux Bubblewrap 及 LibreOffice。复建需本机已封存的酒店图和原始任务归档。设置 PRIVATE 为私有归档根，OUT 为新工作目录。stage 间查看自审及异常输出。正式实验仅一次，重放不调用模型。

```sh
python office_ceiling_material.py "$OUT/specimen" "$PRIVATE"
python office_ceiling_strength.py "$OUT/specimen"
python office_ceiling_gate.py "$OUT/specimen" "$OUT/gate"
python office_ceiling_run.py isolate "$OUT/specimen" "$OUT/smoke"
python -m pytest -q test_office_ceiling.py test_office_followup.py test_office_selective.py test_approval_conflict.py test_office_t3_order.py
```

首次封存命令为 `python office_ceiling_run.py seal "$OUT/specimen" "$OUT/gate" "$PRIVATE" "$OUT/smoke"`，已有封存目录拒绝覆盖。运行命令为 `python office_ceiling_run.py blind "$PRIVATE" "$OUT/blind"`。首例异常先核题意及评分，再做离线对照。1 个底稿永远达不到至少 2 个独立确认失败的扩样门槛。旧批次只读。
