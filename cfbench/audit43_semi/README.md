# 仅供离线演练

从仓库根目录在独立副本下新建空 artifacts_research_archive/phase3_mechanism_local/audit43_semi，设置 PYTHONDONTWRITEBYTECODE=1 和 umask 077。依次运行 python -m cfbench.audit43_semi.rehearse 和 python -m cfbench.audit43_semi.verify。要求本机旧 v32 脚本、开发副本、bwrap、独立网络命名空间和 LibreOffice。禁止复用既有输出目录。没有正式入口。假 CLI 只按指定行为生成测试件，不能用于评估答题能力。旧版外部依赖和路径见私有报告。仅测试隔离模拟，不代表正式运行器放行。
