# 半自动诊断复核

仅六开发族。需要 audit40_semi 冻结归档和对应原始底稿。请在隔离副本下新建空的 artifacts_research_archive/phase3_mechanism_local/audit41_semi。先在仓库根目录用 python -m pytest -q -p no:cacheprovider cfbench/audit40_semi cfbench/audit36/test_acceptance.py cfbench/audit38/controls.py 保存 pretest.log 至该目录。依次运行 python -m cfbench.audit41_semi.diagnose 和 python -m cfbench.audit41_semi.cards，再执行本目录测试。每次使用新目录。诊断会独立分配 LibreOffice 配置，保留数值、哈希与输入，不保留临时转换输出。只交付 reviewer/review.md 给独立复核者。匿名顺序随机，需保留同批私有映射。禁止把诊断件当作冻结题覆盖历史样本。
