# 采购第一阶段

从仓库根目录运行。使用已有研究归档和项目 Python 环境。需要 Node 运行时的 @oai/artifact-tool、LibreOffice、中文字体及可用的隔离网络命名空间。OFFICE_NODE_ROOT 可指定含 bin/node 和 node_modules 的目录。模块没有调用模型的入口。

与原项目相同，先把 synthetic-foundry/src 和仓库根目录加入 PYTHONPATH。构建过程只写新目录，保留既有归档。

    export PYTHONPATH="$PWD:$PWD/synthetic-foundry/src:$PYTHONPATH"
    python -m procurement_stage1.build build --out "$(mktemp -d)/replay"
    python -m unittest -v procurement_stage1.test_procurement

默认归档根目录是相邻 ICM2027 仓库的 artifacts_research_archive。构建先核验基线 8c01d4d 的五份清单，再从原程序生成新账，构建四组原稿并逐份读回。测试优先读默认构建目录，缺失时读首份封存目录，所有故障注入仅在临时副本执行。原运行用默认输出目录并在原基线执行一次 seal，拒绝覆盖同名档案。复现时比较业务内容，Office 库自行分配的关系 ID 可能跨进程不同。每次构建内部四组仍逐部件比对。

本地封存后可运行 python -m procurement_stage1.publish 将本轮作为最新一包发布到固定 Office 目录，替换此前桌面内容。Git 只登记代码、说明和哈希。完整预测、原稿、答案、PDF 及读回证据均留在私有归档。
