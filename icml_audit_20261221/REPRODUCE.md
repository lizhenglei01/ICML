# 版本、复核范围与排除项

本目录是代码审查副本。远端父提交为 233fe9deaeae4cca54339706f70d48d7b8d874fb。原工作区快照为 73f279b4bd9c6b05d56f67eeb1f2d8c7f301050e 加四份未提交的 agy 断点代码。原提交未合入此分支。v31 初版 6f693ed、兼容层 69e34b1、v33 与共用归一 73f279b。完整来源版本见 [versions.json](versions.json)，时间为源提交时间，不能据此认定运行器当时与提交完全相同。

## 安全离线复核

使用具备 [requirements.txt](requirements.txt) 所列依赖的 Python 3.13 环境，在本目录运行以下命令。实际测试环境版本以 versions.json 为准。

```sh
sha256sum -c SHA256SUMS
PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 python -B -m pytest -p no:cacheprovider -q cfbench/test_v33_bench.py test_public.py
```

仅测试纯函数和脱敏结果一致性。需要本地 124 项私有清单的测试会跳过。没有执行真实答题、生成底稿、重新跑 LO 或测试付费 API。历史重算依赖 LibreOffice，原 CLI 隔离依赖 Linux、bubblewrap、xdg-dbus-proxy、rg、Codex 或 Antigravity。Gemini 适配层另用 httpx、Pillow。历史依赖清单不保证覆盖所有运行器。

## 发布边界

- cfbench 下的 v30、v31 为选定函数。v31 调度示例改用清单内排序，不能恢复原随机顺序。v33 移除了目标、驱动及手选索引。测试中的单元格是合成占位。归一包括简单表名引号和单格绝对引用，不能视为一般语义等价证明。
- archive 下为 v31、v32 评分和锁的参考副本，计划摘要已替换。views 为 AST 控制流视图，文本、字节串、格式模板和部分数值去除或替代，不用于执行。包含旧生成链、v27–v33 测试和归档运行器。来源状态及原文件 SHA-256 见 sources.json。其指纹只用于本地核对。
- 断点模块和 Gemini 兼容层的真实入口在审计副本中禁用。合成提示、部署配置、宿主诊断和外部执行依赖不随包提供。转换层归属与 Apache-2.0 许可见 cfbench/gemini_preflight。未使用该路线完成正式实验。
- 排除个人信息、登录态、令牌、会话、请求与模型原文、私有路径、原始工作簿、第三方底稿、私有判分答案、逐格修法、逐题映射、运行日志和未审历史。早期私有目录只提供匿名清点，见 reports/legacy_archives.json。既有公开报告与代码按父提交索引，不对既有远端历史作安全背书。
- 完整复现需要另行取得合法底稿、私有题目映射、冻结环境、原始交件以及对应 CLI 授权。当前包可核对算法、统计分母及控制流，无法凭汇总数独立重新判卷。
