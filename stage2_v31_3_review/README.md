# V3.1.3 离线复核包

## 复核索引

以下结论来自随包报告和归档记录。本次打包未重新运行实验，模型答题调用为 0 次。

- [主线 1 · 冻结构建器](track1_frozen_dev24_builder/v31_3_builder_report.md) 构题规则使用 0 个定制字符串白名单。原版 gate24 通过全部 24 槽，名册哈希与主线 2 一致。盲审原始记录以 gzip 保存。
- [主线 2 · 解耦运行器](track2_unified_runner_decoupled/runs_acceptance313_dev24_offline_144.json) 6 种离线情形各 24 槽，144 份回放均完成执行和归档核验，执行错误为 0。负对照按预期接受评分，不能把回放通过解读为答题全对。[归档审计](track2_unified_runner_decoupled/runs_acceptance313_dev24_archive_audit.json) 核验了 288 个文件。本包提供汇总、审计记录和两组配对统计，不含原始工作簿。
- [G · 传统基线](taskG_traditional_baselines/taskG_baselines_report.md) 正式冻结 24 槽按 1-to-1 对齐，冻结集结果文件以 eval_frozen_dev24_ 开头。
- [H · 构建器消融](taskH_builder_ablation/taskH_ablation_report.md) M0 至 M3 四档消融由独立裁判评估。人工盲核表仅含匿名编号和待填列。
- [I · 竞品调查](taskI_competitor_survey/v31_3_competitor_matrix.md) 任务 I 正式采纳 GPT 47 证据包（含 SB2 Verified）作为论文 Related Work 主底稿，本目录仅作补充交叉核验。

## 脱敏与盲态保护

本地留存的 `private_blind_audit_key.json` 的 SHA-256 为 `6ca676b7b8883e13406a1022d0f67632f757c5250454d3bdba02c2d6c2481cbf`。私有底稿、公司映射和盲核密钥均未随包提供。以下三份副本与源文件存在内容差异。

- `track1_frozen_dev24_builder/desensitize_and_build_dev24.py` 将内嵌的 ALIASES 替换为读取同目录下未随包提供的 local_aliases.json。源文件 SHA-256 为 `81bda717daa7dd995a37efb8d340f54b13dcaa591a9d3b522d63c9518207bcd5`。
- `taskH_builder_ablation/ablation_frozen_config.json` 删除 manual_seed，避免直接重建盲核表对应关系。源文件 SHA-256 为 `59224c48eb9f7d065ebc9744b58dd55d9fe6380f47e4da8fcfd387a8f1ddb555`。
- `taskH_builder_ablation/taskH_ablation_results.json` 删除 config.manual_seed，避免直接重建盲核表对应关系。源文件 SHA-256 为 `228a81ffea38aa4380efc6a03127c239fd3482c808cac774422107b1a7f34acc`。

其余源文件按字节校验，`blind_audit_raw.json.gz` 解压后的 SHA-256 为 `d7738019707aaf1268e79ceec8a04e7006de3db6b28821b2162d4cc282bfb81c`。在本目录运行 `sha256sum -c SHA256SUMS.txt` 可核验除清单自身外的全部发布文件，压缩文件按压缩后的字节校验。
