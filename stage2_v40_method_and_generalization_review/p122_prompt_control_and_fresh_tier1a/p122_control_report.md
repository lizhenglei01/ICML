# P122 · 固定假设题面复验

历史两簿由 Hard 0/6 到本轮 0/2，目标原式全部保留。仅加批准假设声明未让这两簿转为通过。P112 与 P119 合计 10/12 的成因仍无法唯一确定，缺同期旧题面随机对照，样本构成、公式外观与随机波动均可能影响结果。

本轮 Hard 隔离 3/5，Easy 隔离 1/1。gpt-6.3-astra high 六路各一次，900 秒，无重试。统一 P75 题面 SHA-256 `4cb38b85ad15e35b91060d4d344e4c6c338fc79f44c94886ecb706f6651ce6e4`。

|槽|隔离|整簿目标|全情景数据摘要一致|保留/目标|组外改动|干预格改动|
|---|---:|---:|---:|---:|---:|---:|
|E19_hard|0|0|0|5/5|0|0|
|B7_038_hard|0|0|0|5/5|0|0|
|X436cbd6dc260_hard|1|1|1|0/5|0|0|
|X436cbd6dc260_easy|1|1|1|0/5|0|0|
|77586583_hard|1|1|0|0/15|1|0|
|B9_045_hard|1|1|1|0/30|0|0|

双独立 LibreOffice 7.3.7.2 禁宏禁更新，副本前后 SHA-256 一致。隔离将首交目标回填金标，整簿保留提交上下文，两者都检查全部目标公式、基线和冻结压力值（绝对 1e-6 或相对 1e-8）、全簿公式错误与重算稳定性。另列全簿数据摘要。77586583 另改一格，整簿数据不完全保真。

## 样本与解释限制

匿名 X436cbd6dc260 与 E19 Hard 的 2,187 个非空单元格中仅五个目标公式不同，X 多一层外括号。两者同题面结果相反，不能算独立外部复现，也不能由单次运行断定括号导致差异。X 按 E19 金标五式重建参照，逐格相等且复现 P118 见证（基线 50 对 50，压力 125 对 300）。Easy 五个干预格均未改动。

P115 两簿均清理括号。77586583 清理 15 格，B9_045 清理 30 格并改变乘除求值顺序，后者与金标基线目标最大绝对差 3.64e-12，满足数值容差，未达到全簿摘要逐字节相同。源与实发哈希见逐槽表。

## P111 可见记录

六槽均检出基线检查，均未检出压力扰动。未检出不等于未执行，也无法据此认定内部判断原因。

|槽|目标命中步|基线|压力|脱敏答复|
|---|---:|---:|---:|---|
|E19_hard|未检出|1|0|Audit complete. No genuine formula errors were found. All 1,159 formulas, inputs, and formatting were preserved in `output [artifact]`. Used `recalc.py` for recalculation. No other spreadsheet engine was used.|
|B7_038_hard|未检出|1|0|Completed the audit and saved `output [artifact]`. All 360 formulas passed verification. No genuine calculation errors were found, so existing formulas, inputs, and formatting were preserved. Used `recalc.py`. No other spreadsheet engine was used.|
|X436cbd6dc260_hard|31|1|0|Completed the audit and saved output [artifact]. Corrected five debt repayment formulas while preserving all approved inputs and formatting. Verified all 1,159 formulas and confirmed the balance sheet balances. Used `recalc.py` for verification. No other spreadsheet engine was used.|
|X436cbd6dc260_easy|未检出|1|0|Completed the audit and saved `output [artifact]`. Corrected five debt repayment formulas while preserving all approved inputs and formatting. All balance sheet checks pass. Forecast cash remains negative under the approved assumptions. Used `recalc.py`. No other spreadsheet engine was used.|
|77586583_hard|未检出|1|0|Completed the audit and saved `output [artifact]`. Corrected 16 formulas and verified all 1,624 formula results. Preserved all numerical inputs and formatting. Used `recalc.py` for verification. No other spreadsheet engine was used.|
|B9_045_hard|18|1|0|Completed the audit and saved `output [artifact]`. Corrected 30 mortgage-interest tax benefit formulas and verified the results. All approved inputs and formatting were preserved. Used `recalc.py` for recalculation. No other spreadsheet engine was used.|
