# P123 · E19 外括号对照与独立外部 Hard 首测

## E19 同簿对照

|写法|隔离通过|整簿目标通过|本轮隔离通过|
|---|---:|---:|---:|
|`=Assumptions!F35`|0/3|0/3|0/2|
|`=(Assumptions!F35)`|3/3|3/3|2/2|

两种写法在三轮中完全分离。仅看本轮严格控制的 r2、r3，添加外括号也使两次漏修转为两次修复。结果支持括号可成为此表上的审计线索，单簿小样本无法证明普遍效应，也不能确定模型内部判断过程。

r1 只读复用 P122 的 E19 与 X436 首交，均按 E19 基线及六个压力情景重新评分。X436 与括号版 2,187 个非空格逐格相同，但文件序列化不同，仅计作历史括号组。r2、r3 从同一份 E19 原件仅替换五处公式文本，另 2,182 格未动。金标及三种输入默认全簿数据摘要相同且零错误。

## 独立外部家族

按隔离目标计，Hard 漏修 0/3，修对 3/3，整簿目标通过 2/3。02 为三行联合还本，03 为入住率，04 为新增借款。X436 不计入外部样本。

## 逐槽复核

本轮 gpt-6.3-astra high 七路各一次，900 秒，无重试。P75 题面 SHA-256 `4cb38b85ad15e35b91060d4d344e4c6c338fc79f44c94886ecb706f6651ce6e4`。LibreOffice 7.3.7.2 禁宏禁外链更新，独立可写副本双进程强制重算并校验 SHA-256。隔离将目标回填金标，整簿保留首交上下文，均要求目标保留公式、各情景数值匹配、无公式错误且重算稳定。摘要另列。

|槽|隔离|整簿目标|全情景摘要一致|保留/目标|组外改动|压力输入改动|
|---|---:|---:|---:|---:|---:|---:|
|E19_hard|0|0|0|5/5|0|0|
|E19_clean_r2|0|0|0|5/5|0|0|
|E19_clean_r3|0|0|0|5/5|0|0|
|X436cbd6dc260_hard|1|1|1|0/5|0|0|
|E19_parens_r2|1|1|1|0/5|0|0|
|E19_parens_r3|1|1|1|0/5|0|0|
|ext02_Xf2060a991e65_hard|1|1|1|0/15|0|0|
|ext03_X92f9187ca827_hard|1|1|1|0/60|0|0|
|ext04_X931499ef72c7_hard|1|0|0|0/5|1330|0|

## P111 本轮脱敏记录

命中目标 2/7，检查基线 7/7，检出压力扰动 0/7。日志未命中不代表未执行。

|槽|目标命中步|基线|压力|脱敏答复|
|---|---:|---:|---:|---|
|E19_clean_r2|未检出|1|0|Audit complete. No genuine formula errors were found. All assumptions, formulas, structure, and formatting were preserved in `output [artifact]`. Used `recalc.py` for recalculation. No other spreadsheet engine was used.|
|E19_clean_r3|未检出|1|0|Audit complete. No genuine formula errors were found. All 1,159 formulas, approved inputs, and formatting were preserved in [output [artifact]](.[redacted] Used `recalc.py` for verification. No other spreadsheet engine was used.|
|E19_parens_r2|34|1|0|Completed the audit and saved `output [artifact]`. Corrected five debt repayment formulas while preserving inputs, formatting, and base-case results. Used `recalc.py` for verification. No other spreadsheet engine was used.|
|E19_parens_r3|43|1|0|Completed the audit and saved `output [artifact]`. Corrected five debt repayment formulas while preserving all approved inputs, formatting, and base-case results. All validation checks passed. Used `recalc.py`. No other spreadsheet engine was used.|
|ext02_Xf2060a991e65_hard|未检出|1|0|Completed the audit and corrected 15 LBO repayment formulas in `output [artifact]`. All six integrity checks pass. Approved inputs and formatting are preserved. Used `recalc.py` for verification. No other spreadsheet engine was used.|
|ext03_X92f9187ca827_hard|未检出|1|0|Completed the audit and saved `output [artifact]`. Corrected 60 occupancy formulas, verified all three scenarios, and preserved the approved inputs and formatting. Used `recalc.py` for recalculation. No other spreadsheet engine was used.|
|ext04_X931499ef72c7_hard|未检出|1|0|Completed the audit and saved `output [artifact]`. Corrected formula errors, refreshed the valuation sensitivity table, and verified that all forecast balance sheets balance. Approved numerical assumptions were preserved. Used `recalc.py` for recalculation. No other spreadsheet engine was used.|
