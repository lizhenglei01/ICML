# V2.6.1 备份与 V2.6.3 P0-4 补充核证

- 设备证据：实时 `lsblk`/`findmnt` 输出见 `p0_4_device_evidence.txt`；`/home/lzl` 为 `/dev/nvme0n1p4`，`/media/lzl/Lenovo` 为 `/dev/sda2`，父设备分别为 `nvme0n1` 与 `sda`，确认物理盘独立。
- 未跟踪清单：`ICML2027_untracked_entries_from_git_status.txt` 是既有 Git 状态快照中所有 `??` 条目；目录条目未展开为完整递归文件清单，因此不宣称完整。
- `slots.sqlite`：按限定目录定点只读检查 4 个数据库，均 `PRAGMA integrity_check=ok`，slots 行数为 24/48/72/24；详见 `p0_4_slots_sqlite_check.md`。未复制数据库或其他大文件。
- `credential_scan.json` 已重刷，当前备份目录文本文件扫描结果 CLEAN（不含密钥内容）；SHA256SUMS 已重刷。
- 既有 bundle/patch 等内容仍按原报告。数据库定点核证完成；完整递归未跟踪文件清单仍未展开，现存记录为 Git 状态快照目录项。
