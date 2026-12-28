# 逐块公平性核查

每个家族第一行为 A、B 共用块，C 同时注入两行。样例均取块首格，A 实际只改中间一格。

|家族|表|范围|格数|目标标签|操作|原公式|错误公式|引用标签|工作簿内的判断依据|
|---|---|---|---|---|---|---|---|---|---|
|B5_006|Ex05_Forecast|C29:G29|5|Free cash flow|BLK_DROP_TERM|=C25+C26-C27-C28|=C25+C26-C27|Change in NWC|Free cash flow 应扣除第28行 Change in NWC，当前公式漏掉该项。|
|B5_006|Ex01_Returns|B12:F12|5|S&P 500 Index|BLK_WRONG_ROW_REF|=C7/B7-1|=C6/B7-1|S&P 500 Index → United Parcel Service|目标指标与来源行同名，应取 Ex01_Returns 第7行，而非第6行。|
|C030|05_Balance_Sheet|B12:G12|6|Total Assets|BLK_TRUNCATE_RANGE|=SUM(B6:B11)|=SUM(B6:B10)|Other Current Assets|第6至11行是连续明细，Total Assets 的范围须包含紧邻的第11行。|
|C030|07_Schedules|B25:G25|6|Net Working Capital|BLK_DROP_TERM|=B22+B23-B24|=B22+B23|Trade Payables|Net Working Capital 应扣除第24行 Trade Payables，当前公式漏掉该项。|
|G019|BS|C32:L32|10|Total current liabilities|BLK_TRUNCATE_RANGE|=SUM(C29:C31)|=SUM(C29:C30)|Other current liabilities|第29至31行是连续明细，Total current liabilities 的范围须包含紧邻的第31行。|
|G019|IS|C9:L9|10|Net revenue|BLK_SIGN_FLIP|=C7+C8|=C7-C8|Excise tax expense|Net revenue 应加上第8行 Excise tax expense，当前公式方向相反。|
|B4_012|Balance Sheet|D12:K12|8|Total current assets|BLK_TRUNCATE_RANGE|=SUM(D8:D11)|=SUM(D8:D10)|Other current assets|第8至11行是连续明细，Total current assets 的范围须包含紧邻的第11行。|
|B4_012|Income Statement|D22:K22|8|Net income|BLK_SIGN_FLIP|=D19-D20|=D19+D20|Provision for income taxes|Net income 应扣除第20行 Provision for income taxes，当前公式方向相反。|
|B5_030|3_statement_model|C119:H119|6|Total PN|BLK_TRUNCATE_RANGE|=SUM(C116:C118)|=SUM(C116:C117)|Utile d'esercizio|第116至118行是连续明细，Total PN 的范围须包含紧邻的第118行。|
|B5_030|sensitivity_analysis|C62:H62|6|EBIT|BLK_WRONG_ROW_REF|=+'3_statement_model'!C88|=+'3_statement_model'!C87|EBIT → Total D&A|目标指标与来源行同名，应取 3_statement_model 第88行，而非第87行。|
|B7_023|Relative Valuation|C29:I29|7|Net Debt|BLK_SIGN_FLIP|=C27-C28|=C27+C28|Cash|Net Debt 应扣除第28行 Cash，当前公式方向相反。|
|B7_023|Ratio Analysis|G8:M8|7|PEG Ratio|BLK_WRONG_ROW_REF|=G5/G16|=G6/G16|P/E (Price to Earnings) → P/B (Price to Book)|PEG 的分子应为市盈率，应取 Ratio Analysis 第5行，而非第6行。|
