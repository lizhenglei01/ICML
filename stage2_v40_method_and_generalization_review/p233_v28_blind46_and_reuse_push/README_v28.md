# v28 · 盲测、五来源盘点与四表复用

- [P230 终验](p230/p230_report.md)　冻结 v10 在非财务盲测全池 0/46、适用池 0/27，40 个候选块仅 7 个通过前置检查，最终无包，包级精度无定义。另对 P225 开发集 14 簿 17 包检查空白行，直接模板泄露 0/17，仍可能通过业务推理作答。
- [P231 两层盘点](p231/p231_report.md)　基础层 7,119 个位置、1,178 份实测。原件可用 255 份，只有三库达到十簿。计入去除路径元数据并复核的副本后共 989 份，GitHub、EUSES、Enron、SB2V、WTM 分别为 109、117、78、68、617。尚未冻结题目。进阶层沿用开发集 17 包，盲测无新增。
- [P232 复用核查](p232/p232_report.md)　四态 59 组对应 32 簿，历史三级 32 个任务对应 31 簿，v10 共 14 簿，防误改共 5 簿。历史三级、v10、防误改共享 E16/X005 和 E17/X001。底稿相同不保证成绩可复用，严格抵扣仅 SB2V014。

## 四表重合矩阵（独立原件 SHA-256）

|集合|四态|历史三级|v10|防误改|
|---|---:|---:|---:|---:|
|四态|32|1|0|0|
|历史三级|1|31|11|5|
|v10|0|11|14|2|
|防误改|0|5|2|5|

|集合|原件 SHA|家族名|公式签名|
|---|---:|---:|---:|
|四态 ∩ 历史三级|1|1|1|
|四态 ∩ v10|0|0|0|
|四态 ∩ 防误改|0|0|0|
|历史三级 ∩ v10|11|10|11|
|历史三级 ∩ 防误改|5|5|5|
|v10 ∩ 防误改|2|0|2|
|四态 ∩ 历史三级 ∩ v10|0|0|0|
|四态 ∩ 历史三级 ∩ 防误改|0|0|0|
|四态 ∩ v10 ∩ 防误改|0|0|0|
|历史三级 ∩ v10 ∩ 防误改|2|0|2|
|四态 ∩ 历史三级 ∩ v10 ∩ 防误改|0|0|0|

## 新增预算（槽）

|方案|Astra High|Gemini Neon High|合计|
|---|---:|---:|---:|
|A_delta3|9|9|18|
|B_U_delta3|29|29|58|
|B_CKUH_delta3|89|89|178|
|A+C5_delta3|29|29|58|
|A+C14_delta3|65|65|130|
|A_books14|39|40|79|
|B_U_books14|59|60|119|
|B_CKUH_books14|119|120|239|
|A+C5_books14|59|60|119|
|A+C14_books14|95|96|191|
|A_packages17|48|49|97|
|B_U_packages17|68|69|137|
|B_CKUH_packages17|128|129|257|
|A+C5_packages17|68|69|137|
|A+C14_packages17|104|105|209|
|C5|20|20|40|
|C14|56|56|112|

A 保留表 2 与表 4，各新增 0。delta3 仅补相对 v9 的反事实 V0 三簿（工资、SB2V021、X079），每簿重答三版。若改补历史 SHA 从未出现的 X025、X040、X079，仍为每家 9 槽，两套名单仅 X079 相同。两种增补均不能据此宣称统一覆盖 14 簿。books14 每簿一包，packages17 保留 X006 四包。严格沿用冻结输入、说明、目标、金标及判分协议，只有 SB2V014 可抵 Astra 3、Gemini 2。

B_U 另加 EUSES 与 Enron 各 10 题，每家增加 20；B_CKUH 每家增加 80。需先清理 Enron 副本元数据并复核。C 单列放弃旧结果后每簿两方法 × V0/H0，A+C 为独立重跑相加，未假设共享 Blind。若表 3 新答 V0 与表 4 Blind 完全同协议且允许共用，每家每个共用交件再减一。均不含失败重试、造题或离线评分。

## 只读验收

用 Python 3 在 Linux 上运行 `python3 -B verify_p233.py`，可从任意工作目录传入脚本路径。归档未新增模型调用，未收录工作簿。原实验脚本仅作证据，P230 和 P232 原验收依赖上游，请只运行本层验收。P231 原封存的唯一脚本 verify_p231.py 包含盘点复核逻辑。P232 验收源码中的敏感标识匹配词改为等价字符类。

本地校验相邻 P217 锁文件，独立克隆仅核对 P230 预注册、封存和本清单中的固定锁摘要。进程检查覆盖可见的办公软件及相关工作进程。隐私检查覆盖相对路径和 UTF-8 正文。清单记录逐文件字节数与 SHA-256，清单自身按原字节长度、仅将自身摘要替换为 64 个零后计算。

## 文件清单（83 份）

- [README_v28.md](README_v28.md)
- [manifest_v28.json](manifest_v28.json)
- [p230/audit.py](p230/audit.py)
- [p230/blind/022554b75c06ae21ef8f93a93e1171267e20ed1c23695e98cfbed28c2e3cf09a/diagnostics.json](p230/blind/022554b75c06ae21ef8f93a93e1171267e20ed1c23695e98cfbed28c2e3cf09a/diagnostics.json)
- [p230/blind/028a115f386b74834ba3e78e7d5b0a3a2c6ba1b045840a79ca5f96b20a2f0d3a/diagnostics.json](p230/blind/028a115f386b74834ba3e78e7d5b0a3a2c6ba1b045840a79ca5f96b20a2f0d3a/diagnostics.json)
- [p230/blind/03173c4baf0912d1ea7f4b0913cbf4ddc85fd76465a9df934b245dee39c258ae/diagnostics.json](p230/blind/03173c4baf0912d1ea7f4b0913cbf4ddc85fd76465a9df934b245dee39c258ae/diagnostics.json)
- [p230/blind/0339ff144faace1587b62b69a53749b03d65140617a43d4393f8fe4dbecb544d/diagnostics.json](p230/blind/0339ff144faace1587b62b69a53749b03d65140617a43d4393f8fe4dbecb544d/diagnostics.json)
- [p230/blind/0c112f17bf03a00d0386f276dc2b82d470d4e45b80d63297a61c5d3fd9040eae/diagnostics.json](p230/blind/0c112f17bf03a00d0386f276dc2b82d470d4e45b80d63297a61c5d3fd9040eae/diagnostics.json)
- [p230/blind/0d87b3e35475ad0720dbbd2221c5d88571110a6b9209e7c74ef72e934d5fd7c9/diagnostics.json](p230/blind/0d87b3e35475ad0720dbbd2221c5d88571110a6b9209e7c74ef72e934d5fd7c9/diagnostics.json)
- [p230/blind/10b7e94518080cad5e8590a1d9e3bb6ba28a5d4c37362c0c0fb4310eca628f12/diagnostics.json](p230/blind/10b7e94518080cad5e8590a1d9e3bb6ba28a5d4c37362c0c0fb4310eca628f12/diagnostics.json)
- [p230/blind/1e37960f4749abd2b8f71387b8ba5f69f77cfcddc14d528dd192d66991ddcc01/diagnostics.json](p230/blind/1e37960f4749abd2b8f71387b8ba5f69f77cfcddc14d528dd192d66991ddcc01/diagnostics.json)
- [p230/blind/28df3e392a5f8565362e9160dfd1aa824e6f92960be67dc20b46d2b109d1ca2b/diagnostics.json](p230/blind/28df3e392a5f8565362e9160dfd1aa824e6f92960be67dc20b46d2b109d1ca2b/diagnostics.json)
- [p230/blind/30570b813aee2f9ad452511d99efff0cc2d4fe8dcf4c5565f7b096b309f24115/diagnostics.json](p230/blind/30570b813aee2f9ad452511d99efff0cc2d4fe8dcf4c5565f7b096b309f24115/diagnostics.json)
- [p230/blind/322f83f7073dac0587e384014eeeb1b010cd33948cde6bca444f330361e1e5e6/diagnostics.json](p230/blind/322f83f7073dac0587e384014eeeb1b010cd33948cde6bca444f330361e1e5e6/diagnostics.json)
- [p230/blind/412b5c81d0ecbb7c2eda65054383418f0ac28884b926ada6e56d8eef8175e664/diagnostics.json](p230/blind/412b5c81d0ecbb7c2eda65054383418f0ac28884b926ada6e56d8eef8175e664/diagnostics.json)
- [p230/blind/4505cce4b17e1e04f5419168b621eb1a17dae74d6431137880e47f20a3bfc400/diagnostics.json](p230/blind/4505cce4b17e1e04f5419168b621eb1a17dae74d6431137880e47f20a3bfc400/diagnostics.json)
- [p230/blind/493dad4fb8259f587960b95bd63d99d237620970d3ab2ad02a783e8488d263a8/diagnostics.json](p230/blind/493dad4fb8259f587960b95bd63d99d237620970d3ab2ad02a783e8488d263a8/diagnostics.json)
- [p230/blind/4990b0f27d26f9d3f49a138dbe110837d967f979b4d4af045cdaa9161cb45c49/diagnostics.json](p230/blind/4990b0f27d26f9d3f49a138dbe110837d967f979b4d4af045cdaa9161cb45c49/diagnostics.json)
- [p230/blind/4d00f56534af74635a9386ccfc8f6cea737af10ca38131aea99a2774ae180302/diagnostics.json](p230/blind/4d00f56534af74635a9386ccfc8f6cea737af10ca38131aea99a2774ae180302/diagnostics.json)
- [p230/blind/5135b8c13e0c610c522ac367e6ff4411654e2f81bb182088d4c7c421011f03cc/diagnostics.json](p230/blind/5135b8c13e0c610c522ac367e6ff4411654e2f81bb182088d4c7c421011f03cc/diagnostics.json)
- [p230/blind/54dcd56ffb3aed8b1220b98c8b684cd8738f46ac63309822cd99013e12f4d0f9/diagnostics.json](p230/blind/54dcd56ffb3aed8b1220b98c8b684cd8738f46ac63309822cd99013e12f4d0f9/diagnostics.json)
- [p230/blind/55fbaca4515808f412f8994bcd099c975cf1331a0483ac993015aec5b5dcecde/diagnostics.json](p230/blind/55fbaca4515808f412f8994bcd099c975cf1331a0483ac993015aec5b5dcecde/diagnostics.json)
- [p230/blind/651d9a6c7517bb0c9780f8f7ed738e895ef73a63daf9a12f761980147f8786fc/diagnostics.json](p230/blind/651d9a6c7517bb0c9780f8f7ed738e895ef73a63daf9a12f761980147f8786fc/diagnostics.json)
- [p230/blind/6f2d4a8bcde6764e24dc677f5539cfc110f2bcf496faa5ec4ee4248c6bfbe9c9/diagnostics.json](p230/blind/6f2d4a8bcde6764e24dc677f5539cfc110f2bcf496faa5ec4ee4248c6bfbe9c9/diagnostics.json)
- [p230/blind/72c17c13bbcf65439d8717ad66f591e05554400f3787f8816e325a8eb4078a3b/diagnostics.json](p230/blind/72c17c13bbcf65439d8717ad66f591e05554400f3787f8816e325a8eb4078a3b/diagnostics.json)
- [p230/blind/7384ee747c5e632d4b00bacae3d9ef2328035cbd0ce21df7fea56ce47d2a5b84/diagnostics.json](p230/blind/7384ee747c5e632d4b00bacae3d9ef2328035cbd0ce21df7fea56ce47d2a5b84/diagnostics.json)
- [p230/blind/7b7f38af9b91f1c1362dce003b415e580d04faf7a683a39beaa739f75212826b/diagnostics.json](p230/blind/7b7f38af9b91f1c1362dce003b415e580d04faf7a683a39beaa739f75212826b/diagnostics.json)
- [p230/blind/7bdf48a1cb9d86dea284ab87342a9c9c21002feb4155e1cfc749cdee841616ba/diagnostics.json](p230/blind/7bdf48a1cb9d86dea284ab87342a9c9c21002feb4155e1cfc749cdee841616ba/diagnostics.json)
- [p230/blind/8509800a3ae6ff6cbb632bdcb7d1aa8186b74f6623bfbe0dd5595b26963940c5/diagnostics.json](p230/blind/8509800a3ae6ff6cbb632bdcb7d1aa8186b74f6623bfbe0dd5595b26963940c5/diagnostics.json)
- [p230/blind/8575301c8a3bc968aa6b4bcdd54e4bd77f81e1a1084a3c3c71c8fe474b62f771/diagnostics.json](p230/blind/8575301c8a3bc968aa6b4bcdd54e4bd77f81e1a1084a3c3c71c8fe474b62f771/diagnostics.json)
- [p230/blind/92a3467f6896ef534a0218aa2ac29cca5056830befcf5160e2aaee0428a2d0b1/diagnostics.json](p230/blind/92a3467f6896ef534a0218aa2ac29cca5056830befcf5160e2aaee0428a2d0b1/diagnostics.json)
- [p230/blind/9b908b0ab5f86bb21dea7d5c630626ab1280ec4231043fcdf5e31eccc78f1e19/diagnostics.json](p230/blind/9b908b0ab5f86bb21dea7d5c630626ab1280ec4231043fcdf5e31eccc78f1e19/diagnostics.json)
- [p230/blind/acc87d2dc984e2bad87d26594e4e0c62024769a874c0ff12ae1f27c95929ec19/diagnostics.json](p230/blind/acc87d2dc984e2bad87d26594e4e0c62024769a874c0ff12ae1f27c95929ec19/diagnostics.json)
- [p230/blind/aedfb536485a44e02ace616dc0535bd902409f5e241eff63d769f2f81f5074df/diagnostics.json](p230/blind/aedfb536485a44e02ace616dc0535bd902409f5e241eff63d769f2f81f5074df/diagnostics.json)
- [p230/blind/bb7ef04c89d324a8c6ee808b9757178c476d5d1f5a14398aa23cbd19fdf9f588/diagnostics.json](p230/blind/bb7ef04c89d324a8c6ee808b9757178c476d5d1f5a14398aa23cbd19fdf9f588/diagnostics.json)
- [p230/blind/c976087e2f501d54ac15bead7403be62c2ef996cf09fe049b9155b418e648b9c/diagnostics.json](p230/blind/c976087e2f501d54ac15bead7403be62c2ef996cf09fe049b9155b418e648b9c/diagnostics.json)
- [p230/blind/ca1cd523e593bee05cbebb09adf6570d76e8c2c4c100c20bba38a1e73ac88dfc/diagnostics.json](p230/blind/ca1cd523e593bee05cbebb09adf6570d76e8c2c4c100c20bba38a1e73ac88dfc/diagnostics.json)
- [p230/blind/cc558e5c0d41a7b0dbcc3e9ac78a5fc673431b1746d61b1102a1e94a8e2cc18e/diagnostics.json](p230/blind/cc558e5c0d41a7b0dbcc3e9ac78a5fc673431b1746d61b1102a1e94a8e2cc18e/diagnostics.json)
- [p230/blind/cf45e8e2e551713171022fd3124e67a3fda189c96c10be8a2c6c7f0de461d393/diagnostics.json](p230/blind/cf45e8e2e551713171022fd3124e67a3fda189c96c10be8a2c6c7f0de461d393/diagnostics.json)
- [p230/blind/d0aec01e3dfe86ce0c3a2015c0a503080ca337688a72fc80f39b5768df331a55/diagnostics.json](p230/blind/d0aec01e3dfe86ce0c3a2015c0a503080ca337688a72fc80f39b5768df331a55/diagnostics.json)
- [p230/blind/d4e698159704962d6ec91a81381e89410113009c220533b88fe91fe6164eee1c/diagnostics.json](p230/blind/d4e698159704962d6ec91a81381e89410113009c220533b88fe91fe6164eee1c/diagnostics.json)
- [p230/blind/d8974eed796ace36e52bc99cfd76de2d67a0f3ae48e0aeb0b440bdfbf84bd6f8/diagnostics.json](p230/blind/d8974eed796ace36e52bc99cfd76de2d67a0f3ae48e0aeb0b440bdfbf84bd6f8/diagnostics.json)
- [p230/blind/d8cc0f84246d0e468c47896b480e3515371af0a97e185ae65436e149d2e15df1/diagnostics.json](p230/blind/d8cc0f84246d0e468c47896b480e3515371af0a97e185ae65436e149d2e15df1/diagnostics.json)
- [p230/blind/ed6b9892c1a1f298f41bff2ae84e6ec45bf8e4fbf4ae93acf0a8008afbc1f15b/diagnostics.json](p230/blind/ed6b9892c1a1f298f41bff2ae84e6ec45bf8e4fbf4ae93acf0a8008afbc1f15b/diagnostics.json)
- [p230/blind/ee9f00e04afaf78d1812a443e5f39d5ced13994c5375c912e66464b8123f5a32/diagnostics.json](p230/blind/ee9f00e04afaf78d1812a443e5f39d5ced13994c5375c912e66464b8123f5a32/diagnostics.json)
- [p230/blind/eeed2f7120ee89a72b92c4c724176683de4f6151c174b278d04de065f63d1b0a/diagnostics.json](p230/blind/eeed2f7120ee89a72b92c4c724176683de4f6151c174b278d04de065f63d1b0a/diagnostics.json)
- [p230/blind/ef15c5d28312df463f459642f5cfe0a299748e33fa70e1514ff0b55101aa2947/diagnostics.json](p230/blind/ef15c5d28312df463f459642f5cfe0a299748e33fa70e1514ff0b55101aa2947/diagnostics.json)
- [p230/blind/f3ef9c654b02acd3bdb1ce7542ec3f079eed1a8e7b3ec7f02622c143db8158e2/diagnostics.json](p230/blind/f3ef9c654b02acd3bdb1ce7542ec3f079eed1a8e7b3ec7f02622c143db8158e2/diagnostics.json)
- [p230/blind/f634c0b7b71797b9b915b9262516e2d13d2000d25b9d8410bd1c7200189dbae8/diagnostics.json](p230/blind/f634c0b7b71797b9b915b9262516e2d13d2000d25b9d8410bd1c7200189dbae8/diagnostics.json)
- [p230/blind46_domain_summary.csv](p230/blind46_domain_summary.csv)
- [p230/blind46_ledger.csv](p230/blind46_ledger.csv)
- [p230/finish.json](p230/finish.json)
- [p230/integrity.json](p230/integrity.json)
- [p230/launch.json](p230/launch.json)
- [p230/p225_17_blank_row_leak_audit.csv](p230/p225_17_blank_row_leak_audit.csv)
- [p230/p225_17_blank_row_leak_audit.json](p230/p225_17_blank_row_leak_audit.json)
- [p230/p225_array_masks.json](p230/p225_array_masks.json)
- [p230/p225_v0_masks.json](p230/p225_v0_masks.json)
- [p230/p230_report.md](p230/p230_report.md)
- [p230/precommit.json](p230/precommit.json)
- [p230/qualified_packages.json](p230/qualified_packages.json)
- [p230/replay.json](p230/replay.json)
- [p230/seal.py](p230/seal.py)
- [p230/start.py](p230/start.py)
- [p230/table1_master_funnel.csv](p230/table1_master_funnel.csv)
- [p230/tables.py](p230/tables.py)
- [p230/v0_capture.py](p230/v0_capture.py)
- [p230/verify_p230.py](p230/verify_p230.py)
- [p231/calc_evidence.csv](p231/calc_evidence.csv)
- [p231/five_source_base_inventory.csv](p231/five_source_base_inventory.csv)
- [p231/historical_reuse_and_budget.csv](p231/historical_reuse_and_budget.csv)
- [p231/integrity.json](p231/integrity.json)
- [p231/inventory_summary.json](p231/inventory_summary.json)
- [p231/p231_report.md](p231/p231_report.md)
- [p231/source_index.csv](p231/source_index.csv)
- [p231/stealth_tier2_inventory.csv](p231/stealth_tier2_inventory.csv)
- [p231/verify_p231.py](p231/verify_p231.py)
- [p232/inventory_builder.py](p232/inventory_builder.py)
- [p232/p232_report.md](p232/p232_report.md)
- [p232/reuse_summary.json](p232/reuse_summary.json)
- [p232/verify_p232.py](p232/verify_p232.py)
- [p232/workbook_reuse_matrix.csv](p232/workbook_reuse_matrix.csv)
- [verify_p233.py](verify_p233.py)
