# GPT V2.7 P1-1 历史对账

`reconcile_history.py` 的旧 96 统计限定为 `v25_6ind_evidence_2x2/` 一级槽目录中的 `result.json`。本次找到 48 个结果，六个新行业按四臂分别汇总，每臂 n=12；未扫描该目录以外的模型、批次结果加入这些数字。

海运 `maritime_container_shipping` 与冷链 `cold_chain_biologics_logistics` 分别在 stage2_deepening 与 ICM2027 源根下按精确行业目录检查，均未找到可用逐案槽结果，标记 `dev_2ind_unobserved`，不以摘要数字补齐。故无法据原始数据核实旧表的 4 vs 2、3 vs 0 与 6+2 vs 12 差异。

audit39 未发现逐案审阅注释来源，算法自动筛选通过率仍为 null，并与人工事后审阅结论区分。v33/audit34/audit35 未发现可支持重算的原始命中矩阵；coverage 与 graph 不从摘要数字推定。

重跑：`python reconcile_history.py --root /mnt/docker_disk/tmp/data/ICM2027 --stage-root /media/lzl/Lenovo/ICML2027_Paper/stage2_deepening`。反向测试：`PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 python -m pytest -q test_reconcile_mutation.py`。全程 0 模型调用。
