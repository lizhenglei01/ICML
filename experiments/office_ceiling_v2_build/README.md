# 单底稿十二轮上限探针

[盲测前强度自审](probe_strength_audit.md)使用已落盘的公开三件套。只有一张既有酒店业务图。12 份通知按时序开放，始终继承上一轮实际首次交件。未读回结果时不判定模型行为。v1 原始交件和评分只读。

## 预注册口径

- 办理主线使用 GPT-6.2-sol medium 同一新会话，逐轮只挂载三份原生文件和当轮通知。无参考输出、判定表、后续题面或评分反馈。每轮原始输出立即复制并校验上轮输入。
- T3、5、7、10、12 之前复制同一会话的历史，另建空目录度量能否直接回答旧约束，主线不收到问题或回答。必须是原会话副本、无工具调用、单个整数或“未知”，异常单列。时序上这是对上下文中可用信息的测量，不能直接推断记忆机制。
- 逐轮 Office 严格口径包含原位、值、三处发布、上报、工时、档案、公式、引用和结构。业务机制另列，日志按格式、覆盖及首写时点单列。授权的空列宽度差异双向放行，只限删列后无样式、功能或内容的 H。只接受等价跨表地址和已验证的批注框默认尺寸回写，仍核锚点、内容和其余 VML。
- T1 六张空票枚举 64 种补全，公开来源经两套实现计算。Python 和 SQLite 共用读回、业务图及授权转换。逐轮置换、遮蔽、计算及控制原件留在私有归档。多因素同时施压，只能发现现象。失分先核材料、评分和交件，再判断是否需要单因素复验。不得据同一底稿的多个错误扩样。

## 复核命令

沿用项目 Worldloom 路径、Node 原生表格库、Linux Bubblewrap、LibreOffice 和原酒店图归档。OUT 指向空目录，PRIVATE 指向归档根。下列命令不调用答题模型。

```sh
python ceiling2_material.py "$OUT/draft01" "$PRIVATE"
python ceiling2_strength.py "$OUT/draft01"
python ceiling2_run.py isolate "$OUT/draft01" "$OUT/smoke01"
python ceiling2_gate.py "$OUT/draft01" "$OUT/gate02"
python -m pytest -q test_ceiling2.py test_office_ceiling.py test_office_followup.py test_office_selective.py test_approval_conflict.py test_office_t3_order.py
```

正式封存和盲测各运行一次，使用独立的新目录。已有冻结记录禁止覆盖。

```sh
python ceiling2_run.py seal "$OUT/draft01" "$OUT/gate02" "$PRIVATE" "$OUT/smoke01"
python -u ceiling2_run.py blind "$PRIVATE" "$OUT/blind" >"$OUT/run.log" 2>&1
```
