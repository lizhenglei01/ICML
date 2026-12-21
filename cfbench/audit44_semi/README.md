# 105 槽离线专用演练

仅 Linux 本机隔离副本，需 bwrap、/usr/bin/python3.10、LibreOffice 及本地开发数据。仓库根目录准备全新空 artifacts_research_archive/phase3_mechanism_local/audit44_semi。不要复用已有账本。设置 umask 077、PYTHONDONTWRITEBYTECODE=1。历史核查为可选步骤，需要旧归档。运行顺序如下。

```bash
python -m cfbench.audit44_semi.history
python -c 'from cfbench.audit44_semi.runner import *;prepare()'
python -m cfbench.audit44_semi.controls
python -c 'from cfbench.audit44_semi.runner import *;b=ROOT/"batch";init(b);run(b,inject=True)'
python -c 'from cfbench.audit44_semi.runner import *;b=ROOT/"batch";shutil.copyfile(b/"ledger.db",ROOT/"stopped.db");run(b,resume=True)'
python -m cfbench.audit44_semi.verify
PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 python -m pytest -q -p no:cacheprovider cfbench/audit44_semi cfbench/audit36/test_acceptance.py
```

脚本仅支持内置假 CLI。主机侧评分读取私有参照，沙箱只见本槽任务、公开输入、输出、私有于本槽的假会话和只读系统运行库。A/H 固定复制，C 用给出位置的右邻公式平移。仅针对开发样件，不测模型表现。实际首次演练额外保留加载器故障、修复后冒烟日志和旧指纹。正式模式恒拒。中断恢复仅覆盖已保存合法线程且首段主动报告失败的场景，不得推广到任意崩溃恢复。
