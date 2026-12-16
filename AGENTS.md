# Git 提交约定

- 完成并验证每一轮代码修改后，为本轮改动创建一个独立的 Git 提交。提交说明写明改动目的。
- 提交前检查暂存范围。跟踪自研源码、测试、配置和复现脚本。生成资产、模型日志、凭据和上游检出保存在本地，由 `.gitignore` 排除。
- 开始修改前检查本地与远程分支是否同步。每次提交后推送到 `lizhenglei01/ICML` 的 `origin/main`，遵循仓库的分支保护设置。
- 推送后核对远程 `main` 和本地 `HEAD` 的提交号，并在交付时说明提交号和同步状态。

## 实验归档

- 完成实验后保存唯一运行标识，归档实际输入、实际提交、原评分、工具轨迹和 Oracle。原始文件与预期值保存在项目忽略的私有归档目录。
- 用 `research_archive.py` 保存公开摘要，核验本地证据哈希，并更新 `docs/PROJECT_STATUS.md`、`docs/EXPERIMENT_REGISTRY.md` 和 `docs/KNOWN_ISSUES.md`。
- 原评分与复核分别保留。注明基线是否是事后补测，以及连续组的实际起点。

## Office 桌面交付

- 将最新一轮的简短 Markdown 与必交分析、审计和评分回归 JSON 平铺在同一个桌面目录。报告和附件合计不超过 10 个，每份 Markdown 不超过 2,500 字符。完整 JSON 取封存原件，不截断、不上传 Git。
- 生成器完成本轮封存后直接调用 `publish_office_pack.publish(brief, run_archive=archive.private, required=report_names, inventory_sha256=pin)`。必交文件为本轮清单中 `post/` 下的文件名。按清单校验源文件、待发布副本和桌面副本。缺件或校验失败时保留上一包。
- 聊天中的交付链接直接指向桌面同一文件夹内的文件。历史原件、过程日志及评分留在本地研究归档。
