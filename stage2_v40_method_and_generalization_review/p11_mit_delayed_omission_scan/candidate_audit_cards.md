# 延迟删项配对核查表

金额按原表单位。偏差为注错值减原值。每项只展示首列公式，整段按列平移。显性位点在原公式外加偏移量，校验值由原工作簿计算。以下为待人工复核的业务解释。

## B10_005 · corgi-verse/simple-car · 2405 个公式

- [ ] 核对 `Quarterly!D16:AQ16` 的 Total revenue。原式 `=D14+D15` 删去 `+D15`（Parts revenue），变为 `=D14`。
- [ ] 前 17 列偏差为零。自 U16 起连续 23 列偏差非零，首列 -65553.6，末列 -3212126.4，绝对值范围 65553.6 至 3212126.4。
- [ ] 零部件收入开始确认后，漏加该项会低估总收入。核对季度销量与单价。
- [ ] 显性位点 `Quarterly!D52`（Total assets）改为 `=(D47+D39+D38+D51)+15000000.0`。原表 `Quarterly!D57`（Balance check (should be 0)）从 0 变为 15000000。
- [ ] T 保持 55 个自检相关格不变。T 与单显性错分别影响 445、3 格，交集为零。

## B9_024 · Blackmelentan/bantaba-remittance-os · 3409 个公式

- [ ] 核对 `Monthly!C32:BJ32` 的 Total revenue。原式 `=C30+C31` 删去 `+C31`（FX margin revenue），变为 `=C30`。
- [ ] 前 10 列偏差为零。自 M32 起连续 50 列偏差非零，首列 -5516.9354，末列 -270331.94，绝对值范围 5516.9354 至 270331.94。
- [ ] 外汇价差收入开始产生后，总收入被低估。可对照汇款业务分项。显性错在年度汇总。
- [ ] 显性位点 `Annual!C7`（UK → Gambia）改为 `=(SUMIF(Monthly!$C$5:$BJ$5,C$3,Monthly!$C$20:$BJ$20))+235981.473606752`。原表 `Annual!C13`（check (should be 0)）从 0 变为 235981.47。
- [ ] T 保持 5 个自检相关格不变。T 与单显性错分别影响 517、2 格，交集为零。

## B4_028 · vasudevshakya/eternal-blinkit-valuation · 2585 个公式

- [ ] 核对 `Fcst_Bear!D17:Q17` 的 NOPAT。原式 `=D15+D16` 删去 `+D16`（Less: tax on EBIT (no loss shield)），变为 `=D15`。
- [ ] 前 4 列偏差为零。自 H17 起连续 10 列偏差非零，首列 +98.779162，末列 +379.9649，绝对值范围 98.779162 至 379.9649。
- [ ] 悲观情景下税费以负数列示。删掉税费会高估税后经营利润，核查亏损期的税务假设。
- [ ] 显性位点 `Data_Eternal!C7`（Quick commerce (Blinkit) NOV）改为 `=(Data_Blinkit!C5)+985.6`。原表 `Checks!C10`（B2C NOV: food delivery + Blinkit + going-out vs reported total (cells off by more than 2)）从 0 变为 1。
- [ ] T 保持 91 个自检相关格不变。T 与单显性错分别影响 44、5 格，交集为零。

## E09 · ardaozgur16/Project-Orbit-IRDM-LBO · 1470 个公式

- [ ] 核对 `Historical_LTM!B32:G32` 的 Adjusted EBITDA (+ SBC + one-time costs)。原式 `=B31+B29+B30` 删去 `+B30`（One-time merger / acquisition transaction costs (add-back)），变为 `=B31+B29`。
- [ ] 前 4 列偏差为零。自 F32 起连续 2 列偏差非零，首列 -21.3，末列 -21.3，绝对值范围 21.3 至 21.3。
- [ ] 调整后 EBITDA 漏加一次性并购支出。需确认末两列的历史与滚动口径，列数不一定等于独立年度数。
- [ ] 显性位点 `Historical_LTM!B43`（Total services revenue）改为 `=(B41+B42)+116.8908`。原表 `Historical_LTM!B44`（Check vs. income statement (should be 0)）从 0 变为 116.891。
- [ ] T 保持 53 个自检相关格不变。T 与单显性错分别影响 521、2 格，交集为零。

## E08 · AdhamKarim4815/three-statement-model · 1093 个公式

- [ ] 核对 `Schedules!F50:J50` 的 Total interest expense。原式 `=F48+F49` 删去 `+F49`（Revolver interest expense），变为 `=F48`。
- [ ] 前 2 列偏差为零。自 H50 起连续 3 列偏差非零，首列 -0.26023156，末列 -0.36678115，绝对值范围 0.26023156 至 0.55343847。
- [ ] 循环授信开始计息后，总利息费用被低估。核查授信提款和利率。
- [ ] 显性位点 `Balance Sheet!C14`（Total assets）改为 `=(C11+C12+C13)+137.78`。原表 `Balance Sheet!C31`（Balance check (assets less liabilities and equity)）从 0 变为 137.78。
- [ ] T 保持 91 个自检相关格不变。T 与单显性错分别影响 132、6 格，交集为零。

## B7_016 · MO-NO-749/Tesla-Inc.-Integrated-Financial-Model-Valuation · 3357 个公式

- [ ] 核对 `DCF Valuation!C33:Q33` 的 NET Non Current Assets。原式 `=C31+C32` 删去 `+C32`（Accumulated Depreciation），变为 `=C31`。
- [ ] 前 1 列偏差为零。自 D33 起连续 14 列偏差非零，首列 +3747，末列 +24002.924，绝对值范围 3747 至 24002.924。
- [ ] 累计折旧是负数，漏计会高估非流动资产净额。首列仅提供一期静默对照。
- [ ] 显性位点 `Balance Sheet!C22`（Total assets）改为 `=(C5+C6+C7+C10+C13+C15+C20+C14+C16+C17+C18+C19+C8)+12426.2`。原表 `Balance Sheet!C44`（Check）从 0 变为 12426.2。
- [ ] T 保持 30 个自检相关格不变。T 与单显性错分别影响 95、2 格，交集为零。

## G017 · RickEvans77/caas-hotel-cancun-financial-model · 2435 个公式

- [ ] 核对 `Customer!E25:S25` 的 Total annual cost - B。原式 `=E20+E21+E22+E23+E24` 删去 `+E24`（Residual value (negative cost)），变为 `=E20+E21+E22+E23`。
- [ ] 前 14 列偏差为零。自 S25 起连续 1 列偏差非零，首列 +74198.4，末列 +74198.4，绝对值范围 74198.4 至 74198.4。
- [ ] 残值作为负成本仅在末期出现，漏计会抬高末期成本。只有一期暴露，显性 IRR 扰动幅度也偏大。
- [ ] 显性位点 `Blended!D46`（Equity IRR）改为 `=(IFERROR(IRR($D$43:$S$43),"n/a"))+10`。原表 `Blended!D22`（Check: S1 equity IRR - Returns equity IRR）从 5.6608972e-08 变为 10。
- [ ] T 保持 10 个自检相关格不变。T 与单显性错分别影响 24、3 格，交集为零。

## G010 · faesalshah-cloud/Hotel_integrated_financial_model · 1091 个公式

- [ ] 核对 `Debt!D17:H17` 的 Cash before revolver。原式 `=CF!C22+CF!D9+CF!D11+D12-D7-D13-CF!D17` 删去 `-D13`（Repayment），变为 `=CF!C22+CF!D9+CF!D11+D12-D7-CF!D17`。
- [ ] 前 1 列偏差为零。自 E17 起连续 4 列偏差非零，首列 +100，末列 +400，绝对值范围 100 至 400。
- [ ] 计算动用循环授信前的现金时，漏减还款额使可用现金虚高。核对偿债计划。
- [ ] 显性位点 `BS!C10`（Total assets）改为 `=(C6+C7+C8+C9)+4717.0`。原表 `Checks!C6`（Balance sheet balances）从 0 变为 4717。
- [ ] T 保持 74 个自检相关格不变。T 与单显性错分别影响 4、6 格，交集为零。
