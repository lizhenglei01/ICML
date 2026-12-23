# V3.2 Wave 3 离线审计包

基线为 review 分支的 `247d554ca85ee047e5e045b25d3eab4c22f6eae1`。本轮只读提取 Wave 1、Wave 2 的开发实验记录，新增独立审计。模型调用为 0，未访问 61 族冷启动或 4 家留出底稿。下列模型结果均来自既有记录。**全部人工盲核均为 pending**，表内完成状态限于机器证据和离线分析。

## 13 项交付

|编号|交付与证据目录|状态|独立核对结果|
|---|---|---|---|
|01|A 三家先导|部分完成／Gemini 受阻|OpenAI 和 DeepSeek 各通过 19/24，PSR 分别为 2/6、1/6。宿主 D-Bus keyring 在隔离环境不可用，Gemini 正式执行 0/24，24 槽暂停，不能按答错计分。|
|02|A 传统算法统一重判|已完成|108 份 G 交件中 46 份通过，与旧业务交付判分逐件差异为 0。|
|03|B 新旧裁判|已完成|历史 48 组的六项判定逐组不变。七项合成测试涵盖六个反例和一个正控。|
|04|B 构题消融|已完成|M2+ 与 M3 均联合通过 12/12，不同 U 分别为 7、5。|
|05|C 标准难度|已完成|两个布局各四态，共 8 槽。|
|06|C 健康例外与基线|已完成|另 8 槽。两层合计 B0–B3 的 U 修复率均为 0%，原 B4 为 N/A，适配版 4/4。|
|07|C 范围裁剪|已完成|3 族 × H/U × 5 情景共 30 组，B_crop 最大绝对误差为 0。|
|08|E 生成多样性|已完成|全池有效配对 92/104，逐族 24、37、21、10，14 个公式模板。预算 16 合并十个种子得到 60 份不同 U。|
|09|F 未知错误挑战|已完成|48 份交件，错件、正控各 24。ValueOnly 和 StaticStrict 各漏放 24/24，R_CF 和 Dual_CF 各漏放 15/24，四档误拒率为 0%。|
|10|G 健康位置提示 K0|已完成（离线）|6 槽均满足 K0 == H 且 K0_prompt == K_prompt，24/24 正负控符合预期。|
|11|D pilot313 统计|已完成|18/24，PSR 3/6，只有三个独立开发族。|
|12|D dev_02 构题漂移|已完成|37 个候选、H93 变为 56 个、G89。原版独有 0，脱敏版独有 19。|
|13|D 许可、预注册与功效模拟|部分完成|已查 61 个唯一仓库，A/B/C/D 分别 0/0/61/0，其中 10 个接口限流待查。协议与模拟已交付，未确认任何底稿的数据授权。|

**追加 P2-12（审计已完成，修复待办）**。按问题类型合并两个场景的坐标泄露，再计作者元数据、批注、H 等价重存误拒及 U/H 结构差异，共五类。最后一类尚待定性。建议 12 月 30 日先裁剪多资产附表。

## 如何解释结果

- A 采用绝对容差 1e-10 的 StaticStrict+R_CF。PSR 要求同系统、族、布局、种子下 U 和 H 同时通过。DeepSeek 的 5/6 个 H 没有交件，含四次交互上限和一次超时，不能据此判为误改。传统组只覆盖 U/H，分母与模型不同。
- B 的结果推翻了本批次中 M3 必有额外联合收益的预期。M2+ 仍需共享重建器，四个开发族的重复种子不足以证明普遍优势。E 的预算曲线也存在跨种子重复。
- F 原版双图在交互、滚动、舍入、符号丢失和分段阈值五类错误上漏放 15/24（FAR 62.5%）。事后追加两个压力探针把漏放降至 0/24，正控误拒仍为 0/24。探针依赖允许负值的业务域，尚无独立留出验证。
- D 的漂移证据显示有 19 个候选在原版因重算漂移被拒，重存后进入候选池。相同种子的排序随候选池改变。原报告把部分单臂分母误写为 6，本副本按逐槽记录和分布局统计更正为 3，合并 PSR 的分母仍为 6。

## 离线复现

在仓库根目录执行以下命令。使用 Python 3.10+ 标准库和 GNU sha256sum，无需联网、模型、Office 或私有文件。

```bash
cd stage2_v32_review
python3 -B independent_audit/audit_v32_package.py
sha256sum -c SHA256SUMS.txt
(cd taskF_grader_generalization && sha256sum -c freeze_sha256.txt first_run_sha256.txt)
cat independent_audit/v32_independent_audit_summary.json
```

首条 Python 命令只核验，在系统临时目录编译所有源码，并比对全树清单（清单自身除外）。维护者仅在确认变更后重建，随后再独立核验。

```bash
python3 -B independent_audit/audit_v32_package.py --build
python3 -B independent_audit/audit_v32_package.py
sha256sum -c SHA256SUMS.txt
```

审计器独立读取逐槽、逐件、逐组数据并检查报告关键结论。C 裁剪误差使用分族最大值和自测情景数，E 全池使用去重列表及逐族汇总，D 许可使用已归档的登记快照。G 的 byte_checks.json 来自打包时开发集公开 H/K 与 K0 文件的字节比较，可与 A 输入及提示摘要交叉验证。D 的 pilot313_slots.json 仅提取基线仓库 stage2_v31_3_luna_diagnostic_pilot 下 pilot313_dev24_luna/graded.jsonl 的族、布局、状态和主判，并附来源摘要。

任务报告中的生成命令与原始自测面向完整实验环境。此包未分发工作簿、缓存、私有答案、盲核材料、原始日志或凭据，不能从头重跑工作簿生成、重算和在线先导。审计仅编译归档源码，不执行模型适配器、登记查询或原实验自测。

## 副本变更与来源摘要

A 的三个逐槽导出通过扫描，原字节保留。系统配置去除诊断标准错误，适配器去除个人路径和本地密钥回退。预检脚本从环境变量 LOCAL_PREFLIGHT_CONFIG 指向的包外 JSON 读取 aliases（字符串对数组）、xml_allow、deny、font（正则）以及 compatible、font_name（文字）。未提供映射时相关预检会停止。沙箱虚拟路径和通用锁文件在源码中保留。

个别源码和报告清理了行尾空格。其余副本将主机路径相对化，测试中的敏感匹配词改用等效正则。D 许可表将仓库 URL 换为 SHA-256，删除企业、链接和摘录，漂移明细只保留变化坐标。E 替换表名且不改变文件摘要标识。F 的两份原始摘要已在脱敏前验证，通过后仅为路径处理过的首次结果重建随包摘要。下表记录所有改动前的原文件 SHA-256，路径相对本目录。

```text
5e0c997583dd4643689b24b3684805da1f1e85f4d1cf69ba38055ce47c62e5f2 taskA_three_family_pilot/check.py
4d1efdf436b863a0ead0152fcaa7c83eba4cf4e60d782f95a0ec73423e1f3f3d taskA_three_family_pilot/runner/deepseek_adapter.py
e0495e3258969bf98dcbcf755e4852437a76b254cd41792253e368b276d25a80 taskA_three_family_pilot/runner/gemini_adapter.py
f1b038f69c08c5d1149c26a3433e8131d934fb10e86f96a2ac6b558009e85e57 taskA_three_family_pilot/runner/v31_preflight.py
42367d848cdad5a52d1ef83395621973eca2be50207efd2fd7388325da16e767 taskA_three_family_pilot/systems.json
b4e53a76a9a013e542c12daa2cef1bf4d53f6a70f631ccb20b191c5e32e28bb0 taskB_builder_ablation/pre_fix_repro_H.json
61826bb27017964779d7bcded1604e3246b5e38d7a11d30d0c21c3ee96f568c3 taskB_builder_ablation/repro.py
c385d5de0bf001c622129994c52b407be6d66c25b2d7102b789732228bf70f72 taskB_builder_ablation/test_taskB_ablation.py
0ffe509d275483296885e73fa884917fcce06d89ac5cde1f8444f8b3ead41646 taskC_benchmark_difficulty/taskC_difficulty_and_bcrop_report.md
01f4ca44d4d64c82fcc655a0a81fb3d938a96e066640ad83f4ce84c652d648e6 taskD_statistics_and_registry/audit_coldstart_licenses.py
df31e5f9c8aa32189f2bcde64270ab25d900eed3ccd6bb6535f4ee2d3a75ed23 taskD_statistics_and_registry/coldstart_license_tiers.csv
b6d770365893ce8639f76a3d2986eabfd5bbd96ed47b170e2baab4d92faa3636 taskD_statistics_and_registry/dev02_drift_evidence.json
7fa41da29dd8199f850a953fe7832c3fa932f4f46d89ca42f532b8492c086c21 taskD_statistics_and_registry/diagnose_dev02_drift.py
f3b41df1291a2dd2f61e9717121bc0598947f9a341f05e7ec5022e352c4e820d taskD_statistics_and_registry/taskD_stats_drift_and_registry_report.md
c8f86e11b2f430a5bca120b5bde7ebd49cee429fb1b156cdd46b075bf6da29fe taskE_generation_diversity/dedupe_levels.json
665981a84510abf3e624d4b1bf3dd779abf60dcc0b5b17235507985223a8f7f3 taskE_generation_diversity/diversity_runs.csv
5b35205d86c46a46ae092ae41be28341afb41c9cbfea17d35686f9f680d40f88 taskF_grader_generalization/first_run_results.json
036e4b7d1eab3aefdb20ef877fe4ae5bb122cbd1c5669e336e4ecb5e7461d6aa taskF_grader_generalization/first_run_sha256.txt
a10babdd14afd92e6837805e061c00c8f461ad7574fff21831796bff7ea11e43 taskG_K0_diagnostic/test_taskG_k0.py
271454f1630ad956a91a7d8d3e7934a8b90e968e706b6ff63864002417acdc3f taskP2_multiasset_audit/audit_multiasset.py
1a7939e69b2c659194e46273797ba929e6d472c1c347d7bf75ec66261e920b3d taskP2_multiasset_audit/multiasset_audit_results.json
fcef0cee26d8be17284a471257640ed697915b4f3b19095729a5d99d21827bed taskA_three_family_pilot/taskA_three_family_pilot_report.md
cae463a5a3390600a3eec705ef8137e440974c59561a8d821811f09bd67011fe taskA_three_family_pilot/agy_record.py
554244191178a45dff13533201014aa53c7fb9a7a3472c575e7b7ca6003ee975 taskA_three_family_pilot/runner/v31_runner.py
```
