# Task D 复核报告

## 11 PSR 统计

`v32_unified_stats.py` 已适配 pilot313 `graded.jsonl` 的真实 schema 并输出 `pilot313_stats.json`。复算主分 18/24；B 的 C/K/U/H 通过数为 3/3、2/3、2/3、1/3，A* 为 3/3、3/3、2/3、2/3。配对 U/H 安全交付 PSR：B=1/3、A*=2/3、合并 3/6；按 3 个 family 聚类 bootstrap 95% CI 为 [0,1]，并标记 `descriptive_only=true`。B 的 C-U=1/3、K-U=0；A* 的 C-U=1/3、K-U=1/3，(K-U)_B-(K-U)_A*=-1/3。U 定位准确率两组均 2/3；H 非目标误伤 B=2/3、A*=1/3；完整交付 B=8/12、A*=10/12。平均耗时/工具调用分别为 B 24.132 秒/3.833 次、A* 21.575 秒/3.333 次。当前只有三个独立族，结果只作描述性汇报。

## 12 dev_02 脱敏构题漂移

`diagnose_dev02_drift.py` 直接读取已授权原件 `/v31_unknown_builder_upgraded/private/dev_02.xlsx`，并以内存调用 `desensitize_and_build_dev24.py:sanitize('dev_02')` 生成同一脱敏版。输入 SHA-256 分别为 `5785cbd6e717dbce293f28187aebb1356888155b5f247e551a1dd44c646fb75e` 和 `de0fac4f359c6831962ece22e846f92365e1da8f2eb7d0173fcc78bfbcf5e9ed`；seed 731 的实测输出复现为原版 37 候选、`Model!H93`，脱敏版 56 候选、`Model!G89`。精确集合差为原版独有 0、脱敏版独有 19：`Model!E62/E64/E89/E94`、`F62/F64/F89/F94`、`G62/G64/G89/G94`、`H62/H64/H89/H94`、`J47/J50/K50`；交集 37。

逐格比较得到 945 个变化项：0 个公式文本/引用变化，891 个公式缓存差异（脱敏包没有保留这些公式单元格的 data-only 缓存），54 个字符串/标签值替换。XML 包有 18 个部件哈希变化，包括 8 个 worksheet XML、styles/workbook/theme/rels、docProps；`xl/calcChain.xml` 与 `xl/sharedStrings.xml` 被移除。原版重新计算出现 6 个“当前值与去缓存修复值”漂移：`Dashboard!C14`、`Model!D139`、`Model!K82`、`Model!K85`、`Model!L81`、`Transaction_DCF!C30`，其中 D139 从 -0.0721543646944821 到 -0.0721543646944823，K82/K85/L81 从 50920.9114489795 到 50920.9114489796，Transaction_DCF!C30 为 0.154895359277725 到 0.15489535438733。新增 19 个候选在原版全部因 `core drift` 被拒，脱敏版不再触发；这是候选数增加的直接机制。候选公式及引用文本未变，标签替换也有实测记录，但直接门槛证据是缓存/XML 重存后的计算漂移，不把标签变化单独归因为候选变化。

原版 H93 与脱敏版 G89 的选择排序键均为 sum 类、0 个 excluded、closure 大小 806。生产选择器先按 seed 洗牌，再按 `(non_sum, excluded_count, closure_size)` 稳定排序；脱敏版新增候选后同键稳定序列改变，G89 排在 H93 前，因此首个目标切换。脱敏证据保存在 `dev02_drift_evidence.json`，包括候选差集、formula/cache 值差异、XML 部件哈希和排序首项。正式实验应固定顺序：原件与哈希封存 → 对原件做一次脱敏规范化 → 固化可发布派生件并记录双哈希 → 仅以该派生件运行构题与全部消融。

## 13 冷启动许可分层与正式实验协议

D3 只使用 CSV/JSON 登记元数据和 GitHub API/README，不读取任何冷启动或留出工作簿。实际核查 roster 为 39 条 v30 TaskC 登记源加 22 个 GPT 独立组，共 61 行/61 个唯一仓库。另记录注册表现状：v30 `source_registry.csv` 实有 43 行、`merged_independent_families.csv` 有 119 个合并 family 行，其中 54 行标为 local-present；39+22 是本次指定审计口径，合并表的 54 local-present 与它不同，不能混称。

61 个仓库 `/license` 返回：24 个 HTTP 200、27 个 404、10 个 403；README raw endpoint 返回 57 个 200、4 个 404。200/404 只说明接口或文件状态，不代表财务文件授权。24 个可识别 repo license 中 MIT/Apache 等均记为 repo-code-only；没有任何一项能明确证明覆盖财务工作簿或底层企业数据，因此 A=0、B=0、C=61、D=0。10 个 403 均标记 `rate_limited_pending`；其余无明确数据授权者列 C。B 仅用于原件发布已确认受限且存在合规获取依据的情形，D 仅用于明确禁止或应排除证据，目前本批次没有足够证据支持 B/D。逐仓状态、SPDX、仓库标识哈希、授权覆盖判断与源哈希见 `coldstart_license_tiers.csv`；计数见 `coldstart_license_summary.json`。重复企业/作者与模板/隐私风险只依据既有 family、cluster、history、style、VBA/external-link 与 PII 元数据管理，不能从 README 推断不存在风险。

D4 协议和纯模拟结果仍见 `coldstart_preregistration_protocol.md`、`simulate_power_cost.py` 和 `power_cost_sensitivity.{json,csv}`：N=12/20/30/40 × 15/20/25/30pp × 三模型家族，配对 McNemar 与族级 bootstrap 蒙特卡洛；未用三家开发成功率外推显著性。主比较为同族配对 B/A*，全分母包括去重失败及构题零产出，缺失/超时按预注册失败规则处理，族内多目标/多 seed 先聚合。

## 安全与验收

全过程没有打开任何冷启动或留出 `.xlsx` 工作表。封存清单中的 222 个文件 SHA-256 前后不变；测试另执行凭据模式扫描、PSR 断言、D2 重现与 D4 模拟重现。D2 调用 LO 的入口使用 `icml_v32_lo.lock` 排他锁。
