# Q 线脱敏复算与交付审计

model_calls=0，approved=false，public_release=hold，external_model_input=hold。human_audit_status=pending（0/104）。

已核查 19/19 个模块。待核验模块为 P01。回归通过只说明测试行为符合预期。

## 真实锁盘

主实验 430 个唯一锁中，418 槽可评，366 过，52 未过。另有 12 次配额异常。T9F 的 14 锁中 8/8 可评通过，6 槽配额异常，余 98 未派。新五族和合并十三族的完整比较仍待补齐。原快照 416 锁单独复核。裁剪 39 槽和两次技术启动均排除在主分母外。

OpenAI 身份未核验，Strict 217/264，FloatTol 226/264。族等权 K−U 为 +12.18 个百分点，精确 p=0.078125。Gemini 身份已核验。原八族共同可评 146 槽，双过、仅 Gemini、仅 OpenAI、双败为 123/18/1/4。C、K、U、H 净差分别为 2、4、9、2。

评分回放 469 锁、458 可读，五档通过数 413/401/401/401/401。L 的 3430 个对账值在 1e-12 内一致。H 按布局保留 189/198 与 143/198，族均差 −23.08 个百分点。N 四层分母 14/12/12/28。M 的 123 层中 87 层退化。O 去重后 C 64、H 46，逐族剔除 152 行。

## 回归边界

真实全表与完整模拟表分别打乱 20 次，比较 Q 计数、P0-3 全快照与 I 全摘要。部分接入时 P0-3 和 I 使用基线 416 槽，Q 单列新增 14 槽。两入口均拒绝缺槽、重复键及不完整扩展。单字符改动仍可通过上游输入函数，Q 额外比对冻结清单与逐槽锁后硬拒绝。模拟输出仅保存在独立目录。

## 纳检范围

|模块|候选文件|检查项|结果|
|---|---:|---:|---|
|A|3|3|VERIFIED|
|B|6|3|VERIFIED|
|C|4|2|VERIFIED|
|D|6|3|VERIFIED|
|E|8|10|VERIFIED|
|F|9|3|VERIFIED|
|G|8|6|VERIFIED|
|P01|2|3|PENDING_VERIFY|
|P02|3|5|VERIFIED|
|P03+P1|5|2|VERIFIED|
|H|6|9|VERIFIED|
|I|3|2|VERIFIED|
|J|5|4|VERIFIED|
|K|3|5|VERIFIED|
|L|4|5|VERIFIED|
|M|3|4|VERIFIED|
|N|7|11|VERIFIED|
|O|3|4|VERIFIED|
|P|3|52|VERIFIED|

## 证据缺口

- P01 · wave1 · Wave-1 仅提供脱敏列联表。32/38、32/33 可由汇总复核，但缺 38 项匿名标签与逐项定位、动态验证记录。C14 已另由 H 逐项复核。

AI-A 仅为辅助预检。复算使用本地匿名表及既有模块，部分历史基线、选择特征和冻结清单不在本轮推仓清单中。脱离工作区运行仍需这些依赖。

## 隐私扫描

按白名单读取 91 个候选源文件，其中 12 个经内存脱敏。仅扫描投影后的 UTF-8 文本及 Q 三件交付物，禁件与隐私规则命中 0。逐文件原始摘要与投影摘要见总账。作者字段、邮箱、链接、凭据及路径采用模式检测，无法证明自由文本完全不含人名。未改上游文件，未执行推仓。以下原件不可直接照搬。

- D/human_audit_status.json
- D/preflight_and_manifest_parity.json
- D/independent_recheck_v36.py
- D/v36_lineD_report.md
- E/new_families_ckuh_manifest.json
- E/selection_bias_full_updated.csv
- E/selection_bias_full_updated.json
- E/v36_lineE_batch9_10_report.md
- F/v36_lineF_report.md
- F/t9f_wave1_8_canary_report.md
- P01/v36_p01_aia52_audit_report.md
- H/c_recovered_manifest.json
