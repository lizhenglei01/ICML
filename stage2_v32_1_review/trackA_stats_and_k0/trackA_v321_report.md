# Track A v3.2.1 收官报告

## 统计核验

`v32_1_unified_stats.py` 对完整 unified export (180 行) 与 live JSONL (72 行) 执行严格 schema/类型/状态/数量检查。通过结果：codex 19/24、PSR 2/6；DeepSeek 19/24、PSR 1/6；Gemini 24/24、PSR 6/6；传统算法总计 108 行，其中 B0 为 60 行五种子结果，B1–B4 各 12 行，B4 12/12 且 PSR 6/6。

## DeepSeek 超时归因

只读 attempt record 显示该槽配置超时 900 秒，实际 901.176 秒，23 次工具调用、24 次 API request，adapter_error 为 TimeoutError，HTTP 状态为空，failure_type 为 harness_or_env_error。归因为模型 adapter 执行期间超过本地截止时间，未记录 HTTP 响应；日志内容未复制到报告，路径与凭据未输出。

## K0 控制

K0 semantic comparator 对 xlsx 解包后比较工作表单元格内容、sheet state 与合并区域，忽略 ZIP 编码差异。六个对照均通过预期：原样 preserve PASS；无损重包 preserve PASS；改目标内容但 preserve FAIL；未改却 repair FAIL；改目标格并 repair FAIL；改非目标格 FAIL。

## 自动验收

运行 `python test_trackA_v321.py`，退出码 0，4 项通过，包含导出统计、类型/缺失/pending/重复行拒绝、K0 六控制及公开目录凭据/宿主路径扫描。本次扫描覆盖整个 Track A 输出目录的 15 个非二进制文件，凭据、宿主路径、公司名称命中均为 0。公开包包含 6 套真实中性命名 workbook/prompt 文件，未加入私有 manifest；每套都通过原样 preserve、无损重包 preserve 与改内容 preserve 应失败三项校验。
