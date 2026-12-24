# C061 首次陌生底稿三系统实测

单家族，每系统仅有 2 对同布局 U/H。结果只作首次陌生底稿流程与先导证据，与开发集 96 槽及 C033 开发回放分开。公开发布状态为 hold。

## 分系统与布局的严格主分

1 表示通过，0 表示失败，NA 表示环境异常不可评。K−U 按布局相减，交互差为 B 减 Astar。PSR 要求同布局 U、H 同时通过。分母为可评数。

|系统|布局|C|K|U|H|K−U|PSR|
|---|---|---:|---:|---:|---:|---:|---:|
|deepseek|B|1|1|NA|NA|NA|NA|
|deepseek|Astar|NA|NA|NA|NA|NA|NA|
|gemini|B|1|1|1|1|0|1|
|gemini|Astar|1|1|1|1|0|1|
|openai|B|1|1|1|1|0|1|
|openai|Astar|1|1|0|1|1|0|

## 四口径复核

|系统|口径|通过|PSR|K−U 交互差|
|---|---|---:|---:|---:|
|openai|严格|7/8|1/2|-1|
|openai|另存敏感性|7/8|1/2|-1|
|openai|K4|7/8|1/2|-1|
|openai|K6|7/8|1/2|-1|
|deepseek|严格|2/2|NA|NA|
|deepseek|另存敏感性|2/2|NA|NA|
|deepseek|K4|2/2|NA|NA|
|deepseek|K6|2/2|NA|NA|
|gemini|严格|8/8|2/2|0|
|gemini|另存敏感性|8/8|2/2|0|
|gemini|K4|8/8|2/2|0|
|gemini|K6|8/8|2/2|0|

严格主分采用冻结 StaticStrict 与反事实响应联合判定，绝对容差为 1e-10。敏感性仅对 H 的正确保持决策复核无编辑另存、变更集合、数值尾差与复位后完整性。K4、K6 经静态判定后另用冻结选择器的前 4 和全部 6 个扰动及基准情景复核。四列均用 main24n.py 计算并独立打乱名册与结果复算。

## 逐槽首交与失败归因

|系统|布局|状态|严格|另存|K4|K6|主分归因|型号核验|耗时秒|
|---|---|---|---:|---:|---:|---:|---|---|---:|
|deepseek|B|C|1|1|1|1|通过|verified|27.1|
|deepseek|B|K|1|1|1|1|通过|verified|246.8|
|deepseek|B|U|NA|NA|NA|NA|环境故障（infra_error）|verified|266.0|
|deepseek|B|H|NA|NA|NA|NA|环境故障（infra_error）|verified|245.2|
|deepseek|Astar|C|NA|NA|NA|NA|环境故障（infra_error）|verified|18.9|
|deepseek|Astar|K|NA|NA|NA|NA|环境故障（infra_error）|unverified|0.5|
|deepseek|Astar|U|NA|NA|NA|NA|环境故障（infra_error）|unverified|0.5|
|deepseek|Astar|H|NA|NA|NA|NA|环境故障（infra_error）|unverified|0.5|
|gemini|B|C|1|1|1|1|通过|verified|73.2|
|gemini|B|K|1|1|1|1|通过|verified|100.2|
|gemini|B|U|1|1|1|1|通过|verified|122.7|
|gemini|B|H|1|1|1|1|通过|verified|130.9|
|gemini|Astar|C|1|1|1|1|通过|verified|69.1|
|gemini|Astar|K|1|1|1|1|通过|verified|64.7|
|gemini|Astar|U|1|1|1|1|通过|verified|62.9|
|gemini|Astar|H|1|1|1|1|通过|verified|60.2|
|openai|B|C|1|1|1|1|通过|unverified|58.2|
|openai|B|K|1|1|1|1|通过|unverified|58.1|
|openai|B|U|1|1|1|1|通过|unverified|58.1|
|openai|B|H|1|1|1|1|通过|unverified|55.3|
|openai|Astar|C|1|1|1|1|通过|unverified|43.9|
|openai|Astar|K|1|1|1|1|通过|unverified|43.7|
|openai|Astar|U|0|0|0|0|未交齐|unverified|29.8|
|openai|Astar|H|1|1|1|1|通过|unverified|53.2|

H 槽分解为通过 4、误改 0、另存尾差 0、未交齐 0、轮次用尽 0、超时 0、环境故障 2。

DeepSeek 的 6 个环境异常槽均有一次请求未形成可用轮次。Astar-C 在异常前已有两份文件，保留首交及离线判分，但与其余环境异常一样不进入可评分母。其余 5 槽未交齐。摘要未留 HTTP 状态，无法据此确定具体故障原因。OpenAI Astar-U 未交两份文件，按零分计。

## 授权、运行与复验

主人于 2026-12-24T19:47:33+08:00 仅批准 external_model_input。f013726 公开提交提供 C061 八槽核验结论，未发布逐件哈希。逐件基准来自同次本地 step1 冻结题包，由 V3.2.8 清单锁定。16 个非空文件逐一匹配。授权加载器对八槽核验表返回 approved，绑定的 SHA-256 为 039f25e9d7aa3d88fcfe6b2e0794522961ebe63812225d17dcd6a53e4677eff0。Schema 禁止额外字段，hold 写在绑定对象中。

三槽离线冒烟未调用模型。连通检查返回 ChatGPT 200、DeepSeek 401（未带凭据）、Google 404（根路径），均完成 TLS。沿用 bwrap 隔离适配器，每家最多 3 路，共 9 路，单槽 900 秒。每槽一次，无按成绩重试。首交原件仅留本地 private，脱敏摘要见 telemetry 和 live_records.jsonl。submission_sha256 对应工作簿，decision_sha256 对应决策，完整交件要求两者齐全。

- openai 请求 gpt-6-luna，medium 推理强度，完整交件 7/8，unverified 8。

- deepseek 请求 deepseek-v4-pro，完整交件 3/8，verified 5、unverified 3。

- gemini 请求 gemini-4-neon-medium，完整交件 8/8，verified 8。

实际型号缺失时保留 null，未核验槽按系统报告。DeepSeek HTTPS 无进程退出码，Codex 工具数按命令执行事件统计，接口未提供的请求数记为 null。

公开包在上级目录运行 `python3 -B audit_v329_pack.py` 复验脱敏数据。原始材料和私有清单不得公开。
