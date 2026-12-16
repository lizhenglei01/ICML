# 采购盲测 · 证据位置双轴

唯一正式批次使用 698be38 的采购原稿和私有预测。四个位置版本各三次，三批交叉，同批四个隔离客户端。只向工作区复制三件套和原题面，输入哈希、CLI 命令和 turn_context 分开保存。服务端不回显实际推理强度。严禁将评测端文件挂入答题工作区。

## 离线复查

在原项目的 Python 环境和归档目录下，按第一阶段 README 设置 PYTHONPATH。保留原始首交、协议及所有评分。以下调用只读核验归档。

    python -c 'from procurement_stage2.core import *; print(locks()); print(validate_metrics(baselines())); print(bypass()["same_total"])'
    python -c 'from procurement_stage2.core import *; verify_inventory(DEFAULT/JOB,read(Path("experiments")/LABEL/"manifest.json")["private_archive"]["inventory_sha256"])'

core.py 固定节点全集、并列期望、随机调度与证据标准。controls.py 制作正例和八个诊断副本。run.py 的 seal 与 run 是原实验的一次性操作，拒绝覆盖和重复派发。grade.py 分开读回 Excel、Word、图表缓存、嵌入表、配套表和只读结构，隔离重算并核对首次写入时间。stats.py 依赖人工填写的 review.json，校验工具事件行号，再查预注册签名库。输出匹配不能替代对执行证据的独立复核。

独立脚本 procurement_stage2_diagnostic.py 仅复核空白 before 的误判，不改四轨原分。procurement_stage2_report.py 发布归档索引和桌面摘要。按仓库约定，首交、原始工具输出和私有核准证据只在本地保存。四组共享一个业务图，不能把会话次数当作独立业务案例数。
