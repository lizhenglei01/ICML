# 半自动开发样例

仅适用六开发族私有数据。遵循 protocol.md。历史执行与失败记录保留于私有 audit40_semi。初选由执行者逐行查看开发副本后填入 freeze.py，prepare.py 记录复核改动。没有独立人工签字。复现时在隔离副本预建空的 audit40_semi/private，保存 protocol.md 的 sha256sum 到 protocol.sha256。先运行 pytest -q cfbench/audit36/test_acceptance.py cfbench/audit38/controls.py 到 pretest.log。用 audit34.screen.inspect 逐个开发 gold 写 preflight.json（族名映射到 sha 与 inspect 的所有字段），异常即停。

依次以 python -m cfbench.audit40_semi 加点和模块名执行 freeze、prepare、replay、verify，再运行本目录 pytest。禁止在既有结果上重跑。replay 用独立临时 LibreOffice 配置，保留基准和扰动值、输出哈希，临时重算副本随进程清理。verify 使用已冻结 audit37 本地开发证据。三臂包与私有答案必须分别隔离。历史首次失败的脚本副本仅供审计，勿用于派题。未实现面向任意交件的等价判决或通用发布门禁。
