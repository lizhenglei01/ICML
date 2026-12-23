# A 逐探针证据补交

原件 2,413,875 字节，SHA-256 为 `d893781441347268f71c2451f04efce0e60be9607f2ec71657d07e0ac4ce2c01`。标准 gzip 压缩为 64,985 字节，内存解压后字节数和 SHA-256 均匹配。4 家企业各有 9 种公式、2 种策略、2 档预算、20 组方法与种子组合，完整覆盖 2,880 条运行记录。K=2 和 K=4 各 1,440 条，共 8,640 次探针。

逐一检查旧 archive 和 v28 开发目录。三个 JSON 均从 archive 复制，每份小于 2 MB，复制后均与 archive.sha256 一致。两处来源、字节数及哈希见 dualgraph_backfill_manifest.json。未补交企业工作簿。

审阅包内运行 `python verify_taskA_backfill.py` 即可独立校验。仅在原目录结构中用 `--build` 重建。推仓库时请将旧 README.md 的 `taskC_coldstart_registry` 修正为 `taskC_coldstart_asset_registry`。
