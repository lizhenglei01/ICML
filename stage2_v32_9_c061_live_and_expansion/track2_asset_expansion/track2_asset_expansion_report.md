# V3.2.9 Track 2 动态资产扩容

本次登记 **21 个新作者的 21 份 MIT 仓库候选**，其中 12 份 ≥80,000 字节、9 份低于该值。工作簿下载、开封和模型答题均为 0。动态性依据 README 与路径推断，表内公式、个人信息及第三方授权仍待核。真实运行、外部模型输入和公开发布均未放行。

## 分级与历史边界

历史 38 族保留原快照，摘要、哈希及 35 个未核实许可的代表见 [历史索引](historical_snapshot_ref.json)。[分级器](classify_assets_v329.py) 只读取证据。重复、明确受限、高风险或明确无工作簿授权进入 hold_restricted，材料缺失、权利未知或许可未核进入 needs_rights_review。只有授权明确、许可核实、风险低或无风险、非重复且有有效大小才分入两个同等合格层。58,000 和 120,000 字节双样例及 79,999 和 80,000 边界均通过。

## Batch-3B 离线申请

**本批 F061 代表为 src_026。已成题 C061 属于 F087。** 三份固定提交的根 LICENSE 均为 MIT，保留版权和许可通知。README 与 LICENSE 按 Git blob 哈希核对，工作簿路径、大小与 blob 来自提交树，SHA-256 取自历史登记，未重新读取原件。公开说明未见个人敏感字段，不能排除表内存在。完整提交、来源链接及哈希见 [分项申请单](batch3b_approval_request.json)。

|族与代表|文件及字节|核验结果与建议|
|---|---|---|
|F063 · src_036|model/Lezcano-Facundo-Financial_Modeling__KHC.xlsx · 27,658|[KHC](src_036README.md) 引用 FY2025 10-K，未见商业终端声明。仅建议主人审批内部离线核查。|
|F061 · src_026|Titan_Valuation_Model.xlsx · 55,216|[Titan](src_026README.md) 引用 Screener.in 财报与 Yahoo Finance 股价，附教育用途说明。先核实数据使用条件。|
|F062 · src_028|DCF.xlsx · 40,212|[Accenture](src_028README.md) 提及 Alpha Spread、Stock Analysis on Net、Finbox 模板及基准，需核清实际嵌入与授权。|

三份均未获开封许可。后两份缺少第三方权利依据，暂缓一并报批。F063 的离线检查建议也不代表工作簿权利已经确认。

## 检索与冻结

2026-12-24 UTC 按 [事前规则](policy.txt) 查询 GitHub，限定 MIT、非 fork。八个成功查询返回 333 条，去重后 295 库。第九次搜索遇 403 停止。仅首查询前 100 库初筛，另七组仅作储备。排除历史作者 2、未入模型短名单 58，余 40 库取树。7 次 403 后退避并保留失败，33 棵树成功，4 库无 xlsx，8 库因证据不够、教学或工具模板、标的重合等排除。详见 [逐库漏斗](funnel.json)。

[登记表](new_candidates_registry.csv) 与 [JSON](new_candidates_registry.json) 使用 git ls-remote 固定 HEAD，递归树给出路径、字节与 Git blob SHA-1。已核对 MIT 授权正文，记录固定 README、LICENSE 链接及 SHA-256。按历史 70 行、60 族全量仓库 owner 忽略大小写去重。新库之间 owner 和 blob 均唯一，按文档与路径排除可识别的模板重复。不同账号背后的同一人、改名或改写模板仍可能漏检。两份 SaaS 分别是情景仪表板与月度现金跑道模型。

[冻结顺序](new_candidates_frozen_order.json) 按仓库全名忽略大小写排序，审批前预算 0，获批后首轮最多前 20 族，各一次，第 21 族留存，不按结果替补。全部 21 份仍在权利复核队列。在上级目录运行 `python3 -B audit_v329_pack.py` 可复验准入分层与登记去重。
