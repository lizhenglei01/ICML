# 规则指导程度与载体配对先导实验

冻结基线 93875c7885db0f21e5574a6596c1ebd362e57eff。只用同一酒店 GD-581 底稿，三臂各两次冷启动，种子 2026121617 打乱派发。每次 GPT-6.2-sol medium，2400 秒，新隔离工作区，只传通知和三件套，首交封存。无补样。主比较 A/B。B/C 只能解释为分散与载体变化的综合影响。

分别报 Office 只读结构和重算、业务与裁决、日志六字段与文件覆盖和首次写入时序。不合并总分。运行器中的 whole_pass 仅是 Office 轨的兼容字段。日志不能证明每次修改前均已记录。回显来自成功工具的实际输出，命令中的搜索词不算。无回显保留证据不足。错误需结合提交、判定脚本和回显复核。

六张缺票的 64 种补全下，4 图发布、6 图关键缺票、2 图同权终裁。没有整图始终被明确驳回的案例，所有图的两份签批在权限、工时与签发时次上同级。本题不能评估所有优先级选择或估计跨域成功率。

在含原归档、既有依赖及凭据的环境中，于实验代码提交运行下列命令。每次使用全新目录。模型试验仅限登记的六次。

    python guidance_run.py check "$PRIVATE_ROOT" "$CHECK"
    python guidance_run.py seal "$CHECK" "$JOB"
    python guidance_run.py launch "$JOB"

## 结果复核

运行中引用的盲测程序和评分器由 24136f9 锁定。后验处理使用结果提交中的 guidance_post.py，调用 collect 加本地任务目录可重建证据索引。私有归档的 post/conclusion.md、post/observations.md 为人工复核摘要，不参与评分。无需重新启动模型即可核对本地归档。

    python - "$PRIVATE_ROOT" <<'PY'
    from research_archive import Path,read,verify_inventory
    import sys
    m=read(Path('experiments/guidance_dispersion/manifest.json'))
    verify_inventory(Path(sys.argv[1])/m['run_id'],m['private_archive']['inventory_sha256'])
    PY

完整提交与轨迹只保留在本地研究归档，公开仓库不含首交原件、参考材料或账户信息。封存前的协议原文保留在 24136f9 和私有归档 post/protocol.md。
