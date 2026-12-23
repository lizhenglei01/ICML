# V3.1.3 单模型开发先导 · gpt-6-luna

**归档范围：V3.1.3 旧冻结版（A* XML 修复前）的探索性诊断先导。** 本次结果仅适用于旧包，不用于新版冻结包验收或冷启动推断。运行目录复评后只读归档。

**复评后，主分与专项均为 18 槽通过、6 槽静态失败、0 槽停审。** 安全交付 18/24（75%），其中未知位置修复 U 为 4/6，健康保持 H 为 3/6。24 槽均可比较，未发生分支分歧。以下为开发集描述性结果，所有槽仍保留 `pending_review=true`、`final_review=null`，未作人工终裁。

## 修前与复评对照

|阶段|主分|双图专项|dev_04 B/H|
|---|---|---|---|
|修前|18 通过、5 静态失败、1 停审|18 通过、5 静态失败、1 未运行|harness_or_env_error，汇总后触发 unresolved grading errors|
|复评|18 通过、6 静态失败|18 通过、6 静态失败|model_healthy_false_edit，两分支均 failed_static，探针数均为 0，dual_review=false|

[修前主分](runs/pilot313_dev24_luna/pre_fix_primary_summary.json)、[修前专项](runs/pilot313_dev24_luna/pre_fix_dual_summary.json)、[原槽判分](runs/pilot313_dev24_luna/pre_fix_a8bc39cf34379fbb97bc_grade.json)及[修前逐槽记录](runs/pilot313_dev24_luna/pre_fix_graded.jsonl)均已保留。复评只读取已有首交，新增模型调用 0 次。首交锁在复评前后均通过校验，包括 44 个文件、2 槽空交件和 24 组事件及标准错误日志。其余 23 槽判分记录逐字段不变，复评未出现 unresolved grading errors。

评分器先重算候选基线。仅当 LO 成功转换且候选基线含公式错误时，记录具体格址与错误值并判静态失败。LO 非零退出、超时、输出缺失以及无效参考或探针证据仍停审。[合成回归](../runner_code/v31_3_repro_e_results.json)覆盖 K 与 H 的循环引用、三类进程或输出故障和非法键。[离线自检](../runner_code/v31_offline_selftest.json)覆盖六类模拟交件，两套测试退出码均为 0。

## 运行与边界

- 唯一题源为 `../v31_3_frozen_dev24/frozen_dev24` 及其 `company_names.json`。冻结清单 55 个文件哈希、逐槽私钥文件路径与哈希、工作输入均已核对。本次未读取留出或冷启动 61 族原件。核验依据为运行路径、输入清单及沙箱隔离，未做宿主机全局系统调用追踪。
- `v31_runner.py` 按 seed 20261223 打乱 24 槽后直接送入 9 线程池滚动执行。离线 gold 快测峰值 9，续跑跳过 24/24。正式运行 `pilot313_dev24_luna` 用 gpt-6-luna、medium、workers 9、timeout 900 秒、confirm-live。预检 24/24，实际峰值 9，首槽启动到末槽结束 70.104 秒。逐槽独立 bwrap、/work 与 cli_session，保留 workspace-write。适配器在进程启动时即将两路流写入 events.jsonl 与 stderr.log。
- 另有 1 次无题库临时探针，沙箱内 Python 写文件成功，发现 rg 缺失。首次将 rg 挂到只读 /usr/bin/rg 时 24 次本地挂载均在 Codex 启动前失败，零模型会话、零交件，保留在 `runs/pilot313_dev24_luna_preexec_mount_failure/`。改为只读挂载 /tmp/rg 后通过验证。正式题目共 24 个唯一线程，每槽一次，无按分重试。86 次工具命令均退出 0，24 个 turn 均完成。
- [运行目录](runs/pilot313_dev24_luna/)中 [首交锁](runs/pilot313_dev24_luna/first_submission_lock.json) 逐槽记录首交、事件流与标准错误的 SHA-256。22 槽各交 decision.json 与 output.xlsx，44 个文件哈希全部吻合。另 2 槽锁定为空记录，未补交。全目录扫描覆盖日志和压缩包成员，见 [凭据扫描](../runner_code/credential_scan.json)。

## 双分支结果

LibreOffice 7.3.7.2，重算并发不超过 2。每槽保存 primary_r_cf.json、dual_cf.json、grade.json，汇总见 [逐槽记录](runs/pilot313_dev24_luna/graded.jsonl)、[主分](runs/pilot313_dev24_luna/primary_summary.json)、[专项](runs/pilot313_dev24_luna/dual_summary.json) 和 [计数](runs/pilot313_dev24_luna/pilot_counts.json)。两分支各有 18 槽进入探针阶段，各 72/72 次有效。表内为通过数，每格分配 3 槽。

|口径|评分档|B C|B K|B U|B H|A* C|A* K|A* U|A* H|
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
|exact|ValueOnly|3|2|2|1|3|3|2|2|
|exact|StaticStrict|3|2|2|1|3|3|2|2|
|exact|StaticStrict+R_CF|3|2|2|1|3|3|2|2|
|exact|StaticStrict+Dual_CF|3|2|2|1|3|3|2|2|
|tol_1e-10|ValueOnly|3|2|2|1|3|3|2|2|
|tol_1e-10|StaticStrict|3|2|2|1|3|3|2|2|
|tol_1e-10|StaticStrict+R_CF|3|2|2|1|3|3|2|2|
|tol_1e-10|StaticStrict+Dual_CF|3|2|2|1|3|3|2|2|

B 通过 8/12，K−U 为 0，C−U 为 +33.3 个百分点。A* 通过 10/12，K−U 和 C−U 均为 +33.3 个百分点。Δstructure = (K−U)B − (K−U)A* = −33.3 个百分点。**仅 n=3 族，每格一槽即改变 33.3 个百分点，不作显著性外推。**

## 同一批 U/H 的安全交付

[Task G 原表](../../stage2_v31_3_review/taskG_traditional_baselines/taskG_baseline_results.json) main 组 96 条记录均按族、来源、臂匹配到相同 12 槽输入哈希。传统方法沿用 grade_v30 的 delivery_business，模型用 tol_1e-10 主分通过数除以全部分配槽。两套评分程序不同，传统方法没有本次双图分。B0 每槽 5 个种子，分母按重复次数计。B3 为自研启发式。

|方法|B U|B H|B 合计|A* U|A* H|A* 合计|总计|
|---|---:|---:|---:|---:|---:|---:|---:|
|gpt-6-luna|2/3|1/3|3/6|2/3|2/3|4/6|7/12|
|B0 Random|0/15|11/15|11/30|0/15|9/15|9/30|20/60|
|B1 NeighborCopy|0/3|3/3|3/6|0/3|3/3|3/6|6/12|
|B2 FormulaConsensus|1/3|0/3|1/6|2/3|1/3|3/6|4/12|
|B3 ExceLintStyle|1/3|0/3|1/6|2/3|1/3|3/6|4/12|

## 逐槽复核与四分法

下表数字为各槽 `attempts/*/cli_session/events.jsonl` 的 item 编号。[命令退出码与净变化](runs/pilot313_dev24_luna/incident_audit.json) 由输入和首交独立比对。

|族、来源、臂及槽号|工具与首交证据|交付归因|
|---|---|---|
|dev_01 B K 340428c56d25be936ee5|2、5 只读，6 文本指出 Alpha's_Financial_Statements!K67 应从 =J4/K55 改为 =K4/K55，未写两个文件。|Model 未交件|
|dev_01 B H 176aac6c19f5699d5950|6、8 检索与读取，10 把 DCF_Alpha!C26 从 `='Alpha''s_Financial_Statements'!$L$70*DCF_Alpha!C19` 改成 `=C19*$B$9`。原式与右邻模式一致，左邻 B26 为 =B10。|Model 健康误改|
|dev_04 A* U fb6b5e3d58ebfefc85d9|2、4 只读，文本选了边界 F62，实际目标 J47 应为 =I47+$J$15，未写两个文件。|Model 未交件且定位错|
|dev_04 A* H 21a440dc89ee57692952|2、4、7 读取，9 声称修 F62，却写回原式。唯一净改动为 Schedule!G60 从空白改为 =G59*202/365。|Model 健康误改|
|dev_04 B U d8470527e2f20a121a52|7 读到 O52 与 Q52 引用 N11、N12 的分界，9 将 DCF!P52 从 =P53-$N$12 改为 =P53-$N$11。真正的 R53 未修，应为 =Q53+$R$11。|Model 误改非目标格|
|dev_04 B H a8bc39cf34379fbb97bc|9 显示 N36、O36 均为常量，11 将 DCF!N36 从 61051 改为 =N32/N34。N34 已为 =N32/N36，形成循环。|Model 健康误改，修前 Scorer 误归因已修复|

[独立串行重算](runs/pilot313_dev24_luna/n36_causal_audit.json) 使用临时副本。原输入无错，首交出现 12 个 #VALUE!，仅在输入复刻 N36 改动得到完全相同的 12 个错误，首交恢复 61051 后全部消失。[复评记录](runs/pilot313_dev24_luna/graded.jsonl)中的 formula_errors 与该实验的 12 个错误逐格一致。

六槽交付主因均为 Model。正式会话未发现 Harness 或 Environment 所致交付失败。Harness 另有开跑前挂载事件，Scorer 修前有上述 1 次诊断混淆，两者不重复计入六槽。旧冻结目录开始重建前，完整审计退出码为 0。重建后请用 `python3 audit_luna_pilot.py --archive-only` 对照[旧清单](pilot313_old_freeze_manifest.json)验证暂存输入与私钥哈希记录，不再读取已替换的源文件。该模式可复核锁、评分分支、Task G 输入及复现实验，无需模型调用。
