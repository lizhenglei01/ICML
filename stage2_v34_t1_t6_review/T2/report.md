# V3.4 T2 三厂商适配与两层评分离线验收

本轮 `model_calls=0`，`public_release=hold`，`external_model_input=hold`。只读查询 CLI 版本与帮助，未向厂商发题，未请求余额。以下结果不证明在线认证、额度或实际推理模型可用。

## 适配器和身份核查

|通道|本地核查与接入|身份依据|
|---|---|---|
|OpenAI|codex-cli 0.179.0，沿用 Q08 的 bwrap、只读输入、独立会话、exec JSON 和 workspace-write，默认 gpt-6-luna|核对 Q08A/B/C 历史首交锁共 64 个，64 个均为 unverified。解析 stdout、stderr 和本次会话 JSONL 的生命周期字段|
|Gemini|agy 1.6.3，帮助确认 -p、--model、--sandbox、--no-server、stream-json，默认 gemini-4-neon-medium。每槽单独临时目录，沿用本机登录环境|记录版本、脱敏参数、流字节数和元数据计数。仅模拟事件验证捕获，未实测在线回传|
|DeepSeek|deepseek-v4-pro，先 GET /user/balance，记录 HTTP 状态、is_available 和耗时。只有 200 且明确可用才进入 chat/completions。Python 工具复用断网沙箱|读取响应 model，逐请求保留状态和耗时。余额不足或 402 归入 provider_insufficient_balance，停止后续批次。预检失败不占首交|

CLI 只采信约定事件中的 actual_model、actual_model_id 或 model_id，配置名和普通文本不能证明实际身份。缺失或冲突时 actual_model_id 为空，actual_model_status 为 unverified，另记 identity_reason。唯一标识与请求不符记 mismatch。原始事件、鉴权、余额数值和答题文本不写入遥测。CLI 调用数按进程启动计，API 按请求计，无法确定时为 null。

## 冻结契约、封存和评分

Q24 审定契约要求 交付工作簿 和 decision.json。保留这两个原始文件，由运行器在槽目录生成 delivery_manifest.json，列出实交文件的 SHA-256。Tier-2 冻结题面缺少决策格式时在调用指令中附加 Q15C 格式说明，题面文件保持原字节。独立目录、进程互斥和独占写入保护首交，锁绑定输入、交付、模型配置和遥测。完成、空交和异常都封存，写盘中断须人工审计。续跑复核锁并跳过模型，可重新离线评分。并发上限依次为 OpenAI 4、Gemini 4、DeepSeek 2。

Tier-1 按 Q17 接入 Q06/Q04 的 New_K4、New_K6 与冻结 vg.grade 的 R_CF、Dual_CF，按槽核对 20 次乱序结果。Tier-2 从 H/U 唯一差异重建目标、驱动和下游，核验探针哈希，按基线、旧四点和新六点重算，Q15、Q27 两份 grade 交叉核对，最终通过还要求正确决策和越界保护。全部 43 题 × 2 布局的探针哈希与下游数量离线核对一致。LO 7.3.7.2 的版本检查、批转换和 UNO 重算各用独立 -env:UserInstallation。测试中 javaldx 发出 Java 启动警告，公式重算成功。

## 离线验收

六种组合均已干跑。最小 PATH 缺少 rg 时可继续执行。端到端测试替换厂商传输，实际执行封存、续跑和 LO 评分。覆盖余额不可用、异常余额、两阶段 402、429、503、超时、空交、单件、软链接、写回失败、输入和锁漂移、元数据冲突、并发互斥、重复槽、未授权拒绝及受限数据拦截。四路模拟续跑跳过 4/4，锁字节无变化。Tier-1 健康原样交付四项均通过。Tier-2 真修复和 A* 健康保留通过，基线值正确的常数公式、越界误改、A* 漏修均被拒绝。

最终 34/34 通过。
