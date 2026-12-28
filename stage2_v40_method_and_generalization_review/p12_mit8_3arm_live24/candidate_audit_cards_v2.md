# P12 纯公式注错核查卡

G017 两种启用条件的 Sensitivity 各有 96 个公式返回 #VALUE!，与强制重算不符，按顺序替换为 G020。

## B10_005 · 2405 个公式

延迟行 Quarterly!16（Total revenue），首列 =D14+D15 删去 +D15。前 17 期偏差为零，随后偏差为 [-65553.59999999404, -131107.19999999553, -196660.79999999702, -262214.40000000596, -385127.40000000596, -508040.40000000596, -630953.400000006, -753866.400000006, -917750.400000006, -1081634.400000006, -1245518.400000006, -1409402.400000006, -1573286.400000006, -1737170.400000006, -1901054.400000006, -2064938.400000006, -2228822.400000006, -2392706.400000006, -2556590.400000006, -2720474.400000006, -2884358.400000006, -3048242.400000006, -3212126.400000006]。

四版本双强制重算零漂移，影响集不相交，修复任一错恢复另一影响集。T 保持全部 55 个自检值。H1/H2/H3 命中均为零。

- Quarterly!L52 从 `=L47+L39+L38+L51` 改为 `=L47+L39+L38`，数字字面量 [] → []，new_numeric_literals_added=0。

- Quarterly!M52 从 `=M47+M39+M38+M51` 改为 `=M47+M39+M38`，数字字面量 [] → []，new_numeric_literals_added=0。

- Quarterly!N52 从 `=N47+N39+N38+N51` 改为 `=N47+N39+N38`，数字字面量 [] → []，new_numeric_literals_added=0。

- Quarterly!O52 从 `=O47+O39+O38+O51` 改为 `=O47+O39+O38`，数字字面量 [] → []，new_numeric_literals_added=0。

- Quarterly!P52 从 `=P47+P39+P38+P51` 改为 `=P47+P39+P38`，数字字面量 [] → []，new_numeric_literals_added=0。

天然自检变化为 Annual!D32 0 → -256666666.67，Quarterly!L57 0 → -50000000，Quarterly!M57 0 → -100000000，Quarterly!N57 0 → -178333333.33，Quarterly!O57 0 → -256666666.67，Quarterly!P57 0 → -335000000

L2 与 L3 共用 TAB，SHA256 为 41220e7c6f7e47e157b72234b188ca15fc77e32144d5c257079e6b7f928f18d0

## B4_028 · 2585 个公式

延迟行 Fcst_Bear!17（NOPAT），首列 =D15+D16 删去 +D16。前 4 期偏差为零，随后偏差为 [98.77916159999995, 270.58159012500084, 290.4945210000011, 307.47907968749996, 322.46545500000013, 335.2469383125, 346.92597562499986, 358.7428186875002, 369.870633, 379.9649041875]。

四版本双强制重算零漂移，影响集不相交，修复任一错恢复另一影响集。T 保持全部 91 个自检值。H1/H2/H3 命中均为零。

- Data_Eternal!C7 从 `=Data_Blinkit!C5` 改为 `=Data_Blinkit!C5+Data_Blinkit!C5`，数字字面量 [] → []，new_numeric_literals_added=0。

- Data_Eternal!D7 从 `=Data_Blinkit!D5` 改为 `=Data_Blinkit!D5+Data_Blinkit!D5`，数字字面量 [] → []，new_numeric_literals_added=0。

- Data_Eternal!E7 从 `=Data_Blinkit!E5` 改为 `=Data_Blinkit!E5+Data_Blinkit!E5`，数字字面量 [] → []，new_numeric_literals_added=0。

- Data_Eternal!F7 从 `=Data_Blinkit!F5` 改为 `=Data_Blinkit!F5+Data_Blinkit!F5`，数字字面量 [] → []，new_numeric_literals_added=0。

- Data_Eternal!G7 从 `=Data_Blinkit!G5` 改为 `=Data_Blinkit!G5+Data_Blinkit!G5`，数字字面量 [] → []，new_numeric_literals_added=0。

天然自检变化为 Checks!C10 0 → 5

L2 与 L3 共用 TAB，SHA256 为 ec9d7fc4ee779d995788d51c988cb041edb201cb4d00543c163ab7d075df6ac9

## B7_016 · 3357 个公式

延迟行 DCF Valuation!33（NET Non Current Assets），首列 =C31+C32 删去 +C32。前 1 期偏差为零，随后偏差为 [3747.0, 4667.0, 5368.0, 6148.0, 5202.304000000004, 6513.284608000002, 8008.967817215991, 9699.191226130599, 11591.099835209709, 13688.192059445006, 15989.200728801006, 18486.794205170998, 21166.083617179, 24002.923723269007]。

四版本双强制重算零漂移，影响集不相交，修复任一错恢复另一影响集。T 保持全部 30 个自检值。H1/H2/H3 命中均为零。

- Balance Sheet!C22 从 `=C5+C6+C7+C10+C13+C15+C20+C14+C16+C17+C18+C19+C8` 改为 `=C5+C6+C7+C10+C13+C15+C20+C14+C16+C17+C18+C19`，数字字面量 [] → []，new_numeric_literals_added=0。

- Balance Sheet!D22 从 `=D5+D6+D7+D10+D13+D15+D20+D14+D16+D17+D18+D19+D8` 改为 `=D5+D6+D7+D10+D13+D15+D20+D14+D16+D17+D18+D19`，数字字面量 [] → []，new_numeric_literals_added=0。

- Balance Sheet!E22 从 `=E5+E6+E7+E10+E13+E15+E20+E14+E16+E17+E18+E19+E8` 改为 `=E5+E6+E7+E10+E13+E15+E20+E14+E16+E17+E18+E19`，数字字面量 [] → []，new_numeric_literals_added=0。

- Balance Sheet!F22 从 `=F5+F6+F7+F10+F13+F15+F20+F14+F16+F17+F18+F19+F8` 改为 `=F5+F6+F7+F10+F13+F15+F20+F14+F16+F17+F18+F19`，数字字面量 [] → []，new_numeric_literals_added=0。

- Balance Sheet!G22 从 `=G5+G6+G7+G10+G13+G15+G20+G14+G16+G17+G18+G19+G8` 改为 `=G5+G6+G7+G10+G13+G15+G20+G14+G16+G17+G18+G19`，数字字面量 [] → []，new_numeric_literals_added=0。

天然自检变化为 Balance Sheet!C44 0 → -131，Balance Sheet!D44 0 → -5932，Balance Sheet!E44 0 → -12696，Balance Sheet!F44 0 → -20424，Balance Sheet!G44 0 → -27546

L2 与 L3 共用 TAB，SHA256 为 c629b4ce61a995c3bc6ec2876a925cac4e237f9f8616c4d681e44d9601b8defc

## B9_024 · 3409 个公式

延迟行 Monthly!32（Total revenue），首列 =C30+C31 删去 +C31。前 10 期偏差为零，随后偏差为 [-5516.93539057668, -12181.6751299297, -14499.608669669396, -18581.372591888103, -28501.625043299595, -40401.8173313196, -44298.406078211294, -53825.79825729401, -58204.689184140196, -66949.85618552199, -74995.798240144, -86735.18135571698, -93904.384417575, -115575.42509978, -103646.86387189798, -111165.01849291997, -124296.89964243202, -144095.409123261, -137159.13669264197, -149971.13862504397, -143321.199119053, -150343.922128235, -156805.139208323, -171315.52199427702, -177072.682182536, -209724.954046548, -177880.713337271, -182140.21015701, -195851.72254225297, -219611.78409821796, -203138.97061998007, -216669.25176209898, -198842.118295395, -201425.633711515, -203802.58264022396, -216831.03286941402, -218948.97374220396, -254032.20942464, -211555.85307315004, -213122.83438286599, -225857.39661547297, -249978.992220297, -228538.225365985, -241206.11635014904, -219267.123015312, -220217.54522285197, -221091.975866439, -233575.25357479102, -234354.40047950804, -270331.937772972]。

四版本双强制重算零漂移，影响集不相交，修复任一错恢复另一影响集。T 保持全部 5 个自检值。H1/H2/H3 命中均为零。

- Annual!D7 从 `=SUMIF(Monthly!$C$5:$BJ$5,D$3,Monthly!$C$20:$BJ$20)` 改为 `=SUMIF(Monthly!$C$5:$BJ$5,D$3,Monthly!$C$20:$BJ$20)+SUMIF(Monthly!$C$5:$BJ$5,D$3,Monthly!$C$20:$BJ$20)`，数字字面量 [] → []，new_numeric_literals_added=0。

- Annual!E7 从 `=SUMIF(Monthly!$C$5:$BJ$5,E$3,Monthly!$C$20:$BJ$20)` 改为 `=SUMIF(Monthly!$C$5:$BJ$5,E$3,Monthly!$C$20:$BJ$20)+SUMIF(Monthly!$C$5:$BJ$5,E$3,Monthly!$C$20:$BJ$20)`，数字字面量 [] → []，new_numeric_literals_added=0。

- Annual!F7 从 `=SUMIF(Monthly!$C$5:$BJ$5,F$3,Monthly!$C$20:$BJ$20)` 改为 `=SUMIF(Monthly!$C$5:$BJ$5,F$3,Monthly!$C$20:$BJ$20)+SUMIF(Monthly!$C$5:$BJ$5,F$3,Monthly!$C$20:$BJ$20)`，数字字面量 [] → []，new_numeric_literals_added=0。

- Annual!G7 从 `=SUMIF(Monthly!$C$5:$BJ$5,G$3,Monthly!$C$20:$BJ$20)` 改为 `=SUMIF(Monthly!$C$5:$BJ$5,G$3,Monthly!$C$20:$BJ$20)+SUMIF(Monthly!$C$5:$BJ$5,G$3,Monthly!$C$20:$BJ$20)`，数字字面量 [] → []，new_numeric_literals_added=0。

天然自检变化为 Annual!D13 0 → 27139791.9227039，Annual!E13 0 → 45022614.0619005，Annual!F13 0 → 51601336.6770364，Annual!G13 0 → 54021513.4763145

L2 与 L3 共用 TAB，SHA256 为 b7f805a8af92f7b81b1238f7486850a173f7c93e5dd00a5cf2753844436263b7

## E08 · 1093 个公式

延迟行 Schedules!50（Total interest expense），首列 =F48+F49 删去 +F49。前 2 期偏差为零，随后偏差为 [-0.26023156077451937, -0.5534384691641092, -0.3667811483867398]。

四版本双强制重算零漂移，影响集不相交，修复任一错恢复另一影响集。T 保持全部 91 个自检值。H1/H2/H3 命中均为零。

- Balance Sheet!C14 从 `=C11+C12+C13` 改为 `=C11+C12`，数字字面量 [] → []，new_numeric_literals_added=0。

- Balance Sheet!D14 从 `=D11+D12+D13` 改为 `=D11+D12`，数字字面量 [] → []，new_numeric_literals_added=0。

- Balance Sheet!E14 从 `=E11+E12+E13` 改为 `=E11+E12`，数字字面量 [] → []，new_numeric_literals_added=0。

- Balance Sheet!F14 从 `=F11+F12+F13` 改为 `=F11+F12`，数字字面量 [] → []，new_numeric_literals_added=0。

- Balance Sheet!G14 从 `=G11+G12+G13` 改为 `=G11+G12`，数字字面量 [] → []，new_numeric_literals_added=0。

天然自检变化为 Balance Sheet!C31 0 → -140，Balance Sheet!D31 0 → -140，Balance Sheet!E31 0 → -140，Balance Sheet!F31 0 → -140，Balance Sheet!G31 0 → -140，Checks!C7 0 → -140，Checks!D7 0 → -140，Checks!E7 0 → -140，Checks!F7 0 → -140，Checks!G7 0 → -140

L2 与 L3 共用 TAB，SHA256 为 e01000b11225edeaa74bf02449cffa551b216b5c382356e49cd3c56811e7f2d9

## E09 · 1470 个公式

延迟行 Historical_LTM!32（Adjusted EBITDA (+ SBC + one-time costs)），首列 =B31+B29+B30 删去 +B30。前 4 期偏差为零，随后偏差为 [-21.30000000000001, -21.30000000000001]。

四版本双强制重算零漂移，影响集不相交，修复任一错恢复另一影响集。T 保持全部 53 个自检值。H1/H2/H3 命中均为零。

- Historical_LTM!B43 从 `=B41+B42` 改为 `=B41`，数字字面量 [] → []，new_numeric_literals_added=0。

- Historical_LTM!C43 从 `=C41+C42` 改为 `=C41`，数字字面量 [] → []，new_numeric_literals_added=0。

- Historical_LTM!D43 从 `=D41+D42` 改为 `=D41`，数字字面量 [] → []，new_numeric_literals_added=0。

- Historical_LTM!E43 从 `=E41+E42` 改为 `=E41`，数字字面量 [] → []，new_numeric_literals_added=0。

- Historical_LTM!F43 从 `=F41+F42` 改为 `=F41`，数字字面量 [] → []，new_numeric_literals_added=0。

天然自检变化为 Historical_LTM!B44 0 → -106，Historical_LTM!C44 0 → -106.296，Historical_LTM!D44 0 → -108.035，Historical_LTM!E44 0 → -80.41，Historical_LTM!F44 0 → -82.823

L2 与 L3 共用 TAB，SHA256 为 9d193b339139b1b137a8f4304911ce2cbdbcf291e55f053b77cbd99c5152e5db

## G010 · 1091 个公式

延迟行 Debt!17（Cash before revolver），首列 =CF!C22+CF!D9+CF!D11+D12-D7-D13-CF!D17 删去 -D13。前 1 期偏差为零，随后偏差为 [100.0, 300.0, 400.0, 400.0]。

四版本双强制重算零漂移，影响集不相交，修复任一错恢复另一影响集。T 保持全部 74 个自检值。H1/H2/H3 命中均为零。

- BS!C10 从 `=C6+C7+C8+C9` 改为 `=C6+C7+C8`，数字字面量 [] → []，new_numeric_literals_added=0。

- BS!D10 从 `=D6+D7+D8+D9` 改为 `=D6+D7+D8`，数字字面量 [] → []，new_numeric_literals_added=0。

- BS!E10 从 `=E6+E7+E8+E9` 改为 `=E6+E7+E8`，数字字面量 [] → []，new_numeric_literals_added=0。

- BS!F10 从 `=F6+F7+F8+F9` 改为 `=F6+F7+F8`，数字字面量 [] → []，new_numeric_literals_added=0。

- BS!G10 从 `=G6+G7+G8+G9` 改为 `=G6+G7+G8`，数字字面量 [] → []，new_numeric_literals_added=0。

天然自检变化为 Checks!C18 0 → 5，Checks!C6 0 → -22000，Checks!D6 0 → -22848.81，Checks!E6 0 → -24130.5，Checks!F6 0 → -24037.57，Checks!G6 0 → -23722.96

L2 与 L3 共用 TAB，SHA256 为 d84d96c3c1878f876ec9bccc089900690e549440df71fd814b7157d21a5733c2

## G020 · 2243 个公式

延迟行 Financials!34（EBIT），首列 =G32-G33 删去 -G33。前 1 期偏差为零，随后偏差为 [3.128000000004249, 9.80817604160984, 20.119005425396608, 34.14574006629118, 52.877699789300095, 76.53021707499283, 105.22621650030487, 141.2595347805036, 185.35687114030588, 238.07986343569064, 300.04225206888805]。

四版本双强制重算零漂移，影响集不相交，修复任一错恢复另一影响集。T 保持全部 12 个自检值。H1/H2/H3 命中均为零。

- Financials!G77 从 `=SUM(G75,G68,G63)` 改为 `=SUM(G75,G68)`，数字字面量 [] → []，new_numeric_literals_added=0。

天然自检变化为 Financials!G79 Check → -12191.8899416667

L2 与 L3 共用 TAB，SHA256 为 e43e1090ec416a27b2f8b790395ac515bb5d688ba8a4d661720039a20768fce8