# DeepSeek 跨厂商后端单槽探活

日期：2026-12-22（Asia/Shanghai）

## 范围与隔离

仅使用公开未作答开发题 B-M2-A：`cfbench/v34_bline_dev/unified_b_pilot/public/m2/fm02_m2_a.xlsx` 和配套任务说明。工作副本位于本目录 `live/deepseek/work/`。没有访问 11 套留出表、A 线目录或 `v5_third_family/`，没有 push。

新增 `agent.py` 作为轻量 OpenAI 兼容工具代理，API 地址为 DeepSeek 官方兼容端点，默认模型为 `deepseek-reasoner`，支持通过 `DEEPSEEK_MODEL` 选择 `deepseek-chat`。宿主代理在进程内读取 `/home/lzl/.config/deepseek/env`；凭据不进入子进程环境、参数、账本、日志、报告或输出。Python/shell 工具通过 bwrap 执行，只挂载隔离 `/work` 和 Python 运行时。容器看不到宿主密钥文件、仓库路径或留出数据。

## 离线隔离探针

1 秒超时上限的离线 bwrap 探针实际完成：容器可导入 openpyxl 3.1.5，只看见 `/work/TASK.md` 和工作簿副本，宿主凭据路径与仓库路径不可见。执行前源码及目录文件对凭据明文的扫描结果为 clean；未打印或保存密钥。

## 单槽真实探活

独立 SQLite 账本 `slots.sqlite` 在调用前将唯一 `deepseek-reasoner` 槽置为 claimed。真实 API 代理进程执行 1 次，耗时约 0.04 秒，退出码 1。为避免保存任何可能包含敏感材料的错误正文，stderr 和 API 错误体均未留存；失败原因无法进一步归因。依照 at-most-once 槽策略没有重试。

因此模型未完成可确认的读表、改表和交卷闭环；没有新 `output.xlsx` 提交，也没有调用 B 线评分器，评分结论为“无结果”，不能记为通过或失败分数。机器摘要与账本在 `live/deepseek/result.json`、`slots.sqlite`。

## 结论

后端封装与离线隔离探针已完成，但 DeepSeek 端到端探活被该单次请求的非零退出阻断。需要新的独立授权槽位才能进一步排查或重测；本槽不可复用。

## v2 修复与独立槽探活（2026-12-22）

修复了 `export DEEPSEEK_API_KEY=...` 行名解析。离线解析自检在 1 秒限制内通过，只输出成功标记；源码扫描未发现凭据明文。代理现将每轮 assistant/tool 交互写入 `live/deepseek_v2/session.jsonl`，HTTP 错误只保留状态码、异常类型及正则脱敏后的短摘要。凭据只在宿主代理内存中。

新账本 `slots_v2.sqlite` 的 `deepseek-reasoner` 槽只调用一次，约 78.7 秒后因达到代理的 24 轮工具调用上限停止；API 未返回工具不支持的 HTTP 400，因此没有启动 `deepseek-chat` 槽。模型已改写隔离工作副本，但未给出最终完成消息。对实际生成的 `output.xlsx` 随后运行 B 线离线评分器，B-M2-A 结果为 PASS。过程轨迹共记录 49 条交互事件，最终凭据明文扫描 clean。

此 v2 结果表明工作簿产物通过评分，但代理在 24 轮后终止，不能称为正常完成的端到端交互；同一 reasoner 槽未重试。
