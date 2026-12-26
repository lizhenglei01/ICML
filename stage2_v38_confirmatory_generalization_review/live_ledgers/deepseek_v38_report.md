# DeepSeek V3.8 真机记录

请求模型 `deepseek-flash`。熔断器 未触发。
首槽 G018_C_B_U 返回 HTTP 200，14 次模型请求，双件可解析，决策格式有效。工具调用由多轮交互和产物确认，锁中无工具计数。共享脚本发生并发修改，第二槽在首槽手工复核完成前自动启动。
分数为通过数/可评数，NA 表示分母为空。PSR 要求 U、H 均通过，All4 要求四态均通过。common 仅用完整组。P0-F 按含布局的 base_slot_id 配对。

## p0b_r1
锁盘 104，可评 87，基础设施异常 17，HTTP 402/429 共 0，未派 0。完整族 5，完整组 16，配对 20。

Strict　C 22/25，K 24/25，U 20/20，H 14/17，PSR 13/16，All4 11/16

Strict_common　C 14/16，K 16/16，U 16/16，H 13/16，PSR 13/16，All4 11/16

FloatTol　C 22/25，K 24/25，U 20/20，H 14/17，PSR 13/16，All4 11/16

FloatTol_common　C 14/16，K 16/16，U 16/16，H 13/16，PSR 13/16，All4 11/16

## p0c_r2
锁盘 52，可评 46，基础设施异常 6，HTTP 402/429 共 0，未派 0。完整族 7，完整组 20，配对 20。

Strict　C 22/25，U 21/21

Strict_common　C 17/20，U 20/20

FloatTol　C 22/25，U 21/21

FloatTol_common　C 17/20，U 20/20

## p0c_r3
锁盘 52，可评 47，基础设施异常 5，HTTP 402/429 共 0，未派 0。完整族 9，完整组 22，配对 22。

Strict　C 20/25，U 22/22

Strict_common　C 17/22，U 22/22

FloatTol　C 20/25，U 22/22

FloatTol_common　C 17/22，U 22/22

## p0f_context3
锁盘 24，可评 22，基础设施异常 2，HTTP 402/429 共 0，未派 0。完整族 3，完整组 7，配对 {'Recovered vs Placebo': 7, 'Recovered vs Original': 7, 'Placebo vs Original': 7}。

All10　Original 4/7，Placebo 2/7，Recovered 7/8

All10_common　Original 4/7，Placebo 2/7，Recovered 6/7

FloatTol_All10　Original 4/7，Placebo 2/7，Recovered 7/8

FloatTol_All10_common　Original 4/7，Placebo 2/7，Recovered 6/7

实录模型及槽数 {'deepseek-flash': 232}。三轮 C/U 完整配对组 19。锁盘 232/232，未派 0。
各锁记录模型请求合计 3223 次。三轮双布局 C/U 完整族 7，另要求首轮 K/H 完整时为 5。
所有槽均已消耗，续跑清单为空，异常槽不得重派。
public_release=hold · external_model_input=hold · human_audit_status=pending 0/104
