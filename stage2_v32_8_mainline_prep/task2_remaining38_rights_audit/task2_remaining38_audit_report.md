# 剩余 38 族许可与体量快筛

**Batch-3A 为空，合计 0 字节。** 38 个本地代表中 15 个达到 80,000 字节，其中 13 个未核实授权，2 个受限。改用 81,920 字节仅减少 F103，队列不变。零开表，零模型调用。所有文件保持封存，external_model_input 与 public_release 均为 hold。

## 申请建议

仅 3 个代表有明确 MIT 正文，全部低于门槛。按来源清晰度排列 Batch-3B，优先核实工作簿、数据和模板权利。

|顺序|合并族|本地代表|字节|复核重点|
|---|---|---|---:|---|
|1|F063|src_036|27,658|较低，核实发行人披露及模型授权|
|2|F061|src_026|55,216|核实聚合财报和行情使用条款，教育用途说明待核|
|3|F062|src_028|40,212|多平台数据与第三方模板，须确认实际嵌入范围和授权|

## 范围与证据

reconciled_61_families_70_files.csv 的 70 个文件归为 60 个 merged_family_id。扣除 subpool_rights_22_detailed.csv 的 22 族，剩余 38 族、43 个本地文件。登记表的 merged_rep 保留跨池 ID，candidate_id 是本地封存代表。F061 选 src_026，另一个成员 src_019 有 170,124 字节但未证实授权。F065 选 src_020，其余四个成员另列。CSV 与 JSON 的 other_members 保留这五个成员的独立证据。字节数仅通过 os.path.getsize 获取。

历史 coldstart_license_tiers.csv 匹配 39 个文件，许可接口 200/403/404 各 4/8/27 次。逐文件保留历史与修复登记表状态，空值表示无记录。经代理按固定提交请求根 LICENSE 和 README.md，分别为 4/39 和 39/4 次 200/404，无新增 403。对四个 README 缺失仓及 F112 的根目录树查询均返回 200，前四个未见常见 README 或许可文件。404 只说明该路径未取到文件。摘要基于项目说明与关键词，不保证覆盖所有条款、隐私或第三方来源。

代表许可为 MIT 3、NOASSERTION 35。后者含 No-License 32、Restrictive 2、Hold 1。F106 明确保留权利，F112 的 MIT 表述与非商教育限制冲突，F118 只有 README 声称 MIT，完整条款待核。F117 提到 商业终端 核对且声明未转载。仓库许可不能单独证明第三方数据授权。

## 逐族结果

|合并族|本地代表|仓库|字节|SPDX|分级|
|---|---|---|---:|---|---|
|F009|src_021|repo_src_021/cdc4ba29d56fdcd375c3c649f958edcd30bf08f5|32,532|NOASSERTION|No-License|
|F061|src_026|repo_src_026/58aaceacc02f6a6ef4bf269a04f2a0d73acff6e9|55,216|MIT|Batch-3B|
|F062|src_028|repo_src_028/26e963b7e34c075d642f8466f47b7057cd1f32e2|40,212|MIT|Batch-3B|
|F063|src_036|repo_src_036/7b694684ab18a5f2176771b98302cc25a261e062|27,658|MIT|Batch-3B|
|F064|src_016|repo_src_016/0159c47d268c582b8469cca1b012c5cebd52cda6|27,118|NOASSERTION|No-License|
|F065|src_020|repo_src_020/07ac46bf30329b1d4f0b171aed872d64cb69aef0|1,336,273|NOASSERTION|No-License|
|F069|src_017|repo_src_017/6e5e29e4c0e862f21a362a69bbe0368d06004a7f|48,828|NOASSERTION|No-License|
|F070|src_010|repo_src_010/10740e2a10b2f696d4a5961b1ad7d46c71b07421|87,655|NOASSERTION|No-License|
|F075|src_005|repo_src_005/bdc621613d408cfd88001fe61dd5e4e676bbc2a3|20,363|NOASSERTION|No-License|
|F091|src_001|repo_src_001/42415c88665f88bfb9772fa68452531132b405cc|103,730|NOASSERTION|No-License|
|F092|src_003|repo_src_003/dc3e67a86e18ae33389b80008f43d78b6fa90b3b|40,322|NOASSERTION|No-License|
|F093|src_004|repo_src_004/3648a78cd033fdfacc85a9c40b076a14de8abaee|21,384|NOASSERTION|No-License|
|F094|src_007|repo_src_007/d65e70421f15a8127ec78482b780489e2559f1f2|156,480|NOASSERTION|No-License|
|F095|src_008|repo_src_008/b752e93e3420c2a9ddd7721e71e92a9a0b951fc8|16,701|NOASSERTION|No-License|
|F096|src_009|repo_src_009/444688dc0e1088977763d8428b607cf0d784c391|60,110|NOASSERTION|No-License|
|F097|src_011|repo_src_011/25a433032a5bc08db951edde89e25971696757aa|550,259|NOASSERTION|No-License|
|F098|src_012|repo_src_012/83cdf10447857c97768038259c10892a987c922a|16,942|NOASSERTION|No-License|
|F099|src_013|repo_src_013/4bdbdf879677eda39b61f6858cab0389e5c34f25|46,136|NOASSERTION|No-License|
|F100|src_018|repo_src_018/cb8ff3281a88d87e0aa20a3f34f6d4d81f27b2fb|29,477|NOASSERTION|No-License|
|F101|src_022|repo_src_022/a71e87255f8ca933e0dd5b7088bc8068a200869c|99,711|NOASSERTION|No-License|
|F102|src_023|repo_src_023/f976a15112e459aa5e6ea28fb12b7240dc74dd81|50,432|NOASSERTION|No-License|
|F103|src_025|repo_src_025/71f40073811739808beb803678c41619e5e3ec20|80,876|NOASSERTION|No-License|
|F104|src_027|repo_src_027/43c36ebe041024d920cdc861bacb35c306c1e6b8|704,361|NOASSERTION|No-License|
|F105|src_029|repo_src_029/054805533fd03e2e3a378fbda48e7eb83fcd046e|513,318|NOASSERTION|No-License|
|F106|src_030|repo_src_030/fea315601398fea31b711994e46b362cbc04f96b|113,898|NOASSERTION|Restrictive|
|F107|src_031|repo_src_031/c8258f15aa7dc8d5afab286cb68541999c45068e|41,225|NOASSERTION|No-License|
|F108|src_033|repo_src_033/383b47a470f482b0d12ebed0f5e370169973bf32|85,434|NOASSERTION|No-License|
|F109|src_034|repo_src_034/6b088c10a6525d18af02a6dbb4d7bd6a0e3ab14d|50,173|NOASSERTION|No-License|
|F110|src_035|repo_src_035/bcdb1f29c55a00a2384c0d12299c329e0f9f61b5|46,503|NOASSERTION|No-License|
|F111|src_038|repo_src_038/649ba7aeff7a15955cb574bc7bc92e0228496b57|20,862|NOASSERTION|No-License|
|F112|src_039|repo_src_039/0ff2d61c594b694d0a439555485fb63f69f24261|191,252|NOASSERTION|Restrictive|
|F113|src_045|repo_src_045/e26b66eb87a3bdd009b25379d44e5a2ec9614496|558,995|NOASSERTION|No-License|
|F114|src_046|repo_src_046/6254b988b9d2a33f2ca9849cb8d37c283c75430f|480,864|NOASSERTION|No-License|
|F115|src_049|repo_src_049/1f58e94cf3f1a4b3db71c2dfbbfa5d516b637ddd|77,558|NOASSERTION|No-License|
|F116|src_051|repo_src_051/b2b6f8f9f0695de91375e7e7f02d4a3d06d684c0|105,407|NOASSERTION|No-License|
|F117|src_053|repo_src_053/58f2df54c6b92016c08216a5e78e6e1a5d2c5f02|45,785|NOASSERTION|No-License|
|F118|src_054|repo_src_054/6e85d973af2423bfd7f4fcf38e6daa7903c1905c|14,202|NOASSERTION|Hold|
|F119|src_055|repo_src_055/3ebe8be2ce3229b6880a1d10725503b9ab089241|34,084|NOASSERTION|No-License|
