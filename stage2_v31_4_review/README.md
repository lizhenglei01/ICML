# V3.1.4 开发集离线复核

从仓库根目录进入本目录。Python 3.10+ 标准库即可复算 PSR，无需工作簿、模型或密钥。

```sh
cd stage2_v31_4_review
python3 compute_psr.py
sha256sum -c SHA256SUMS.txt
```

清单覆盖除自身外的所有包文件。旧名册 V3.1.3 为 `e659521a74e7494bf9a40c2998d784930865fd7286792a9647f1a2f0ba1c0d66`，新名册 V3.1.4 为 `d1f0f58ecb93e5a7f8f0760418f78b95391e8cb493046f403dea0ce7f0138269`。仅限开发验证。本次整理及复算真实模型调用为零。

## 五项复核

1. **P0-1 · A* XML 泄露**。[构建报告](track1_v314_builder/v31_3_builder_report.md)及同目录 old/new_frozen_check_xml.json 记录旧 A* 3/3 可被定位。build_astar.py 全簿使用 blind=True 后，A* 与 B 合计 0/6 可定位，U/H 结构一致 6/6。gate24_output.json 绑定新 24 槽，blind_audit_reconciliation.json 中 U、H 各匹配 6/6。未引入 business_rules.py。
2. **P0-2 · 预检与回放**。[预检干跑](track2_v314_runner/runs_acceptance314_dev24_deidentified_preflight.json)核对外部名册摘要、完整 24 槽、K 提示与中断续跑。[逐槽记录](track2_v314_runner/runs_acceptance314_dev24_deidentified_144_slots.jsonl)含六组模拟交件，首轮执行 144、续跑跳过 144。[归档审计](track2_v314_runner/runs_acceptance314_dev24_archive_audit.json)所列两条路径下各有 paired_stats.json 和 summary_table.md。统计版本沿用 v3.1.3 字段，数据为新名册。
3. **P0-3 · 评分与循环引用**。[运行报告](track2_v314_runner/v31_runner_report.md)首节记录主参考干预 384、双图参考干预 334、候选独有干预 18。extra_wrong_ref 主分通过 24/24，双图仅 6/24。[回归结果](track2_v314_runner/v31_3_repro_e_results.json)的 circular 记录公式错误归因。[旧版 Luna 首交复评](../stage2_v31_3_luna_diagnostic_pilot/README.md)中 dev_04 B/H 的 N36 循环引用由停审改判健康误改，复评 18 通过、6 静态失败。
4. **G · 公开题面规则基线**。[报告](taskG_v314_baselines_with_B4/taskG_baselines_report.md)末节与 eval_frozen_dev24_taskG_baseline_results.json 对应新名册 12 个 U/H 槽、108 交件。B4_PromptScopedRule 仅使用公开题面。无前缀结果另含开发与压力测试。
5. **H · 构题消融**。[报告](taskH_v314_builder_ablation/taskH_ablation_report.md)覆盖四份底稿、三种子、四档共 48 行。配置锁定的六个模块 SHA-256 与本包 track1 一致。共享 A* 固定原靶格和错误，M0–M3 联合通过分别为 0、3、5、12，各以 12 为分母。M3 复用原配对。盲审表供人工填写，不代表终审已完成。

## 配对安全修复率

[复算结果](psr_summary.json)按系统、族、来源和同一随机种子配对，PSR = Σ 1(U 通过且 H 通过) / N。排除 C/K，检查槽位缺失与重复。B0 五种子分别计对，重复测量并非独立底稿。主分和双图分列，基线按业务与严格交付分列。

- V3.1.3 XML 修复前 Luna 诊断先导使用仓库已有 [24 槽复评](../stage2_v31_3_luna_diagnostic_pilot/pilot_report_and_logs/runs/pilot313_dev24_luna/graded.jsonl)，主分 3/6。**禁止与新名册基线作同版横向比较。**
- V3.1.4 基线 B0–B4 业务交付依次为 0/30、0/6、1/6、1/6、6/6。另列六组模拟回放，仅检验评分行为。

## 公开副本与原始 SHA-256

|源文件|原始 SHA-256|处理|
|---|---|---|
|desensitize_and_build_dev24.py|81bda717daa7dd995a37efb8d340f54b13dcaa591a9d3b522d63c9518207bcd5|仅副本改读同目录 local_aliases.json，格式为别名到原称列表，映射不随包|
|ablation_frozen_config.json|6a834af6306921aa8cb3df7f5c0422af4d33d3d746a35bb746e9e1283ec30ed8|源已无 manual_seed，副本核验无该字段，保留原字节|
|taskH_ablation_results.json|7e537207ac134caa7a48d7381e04d2a3782c20bd9bf6cbec78c6410c70e94a52|同上|
|private_blind_audit_key.json|78a603d23eb501f296421a5f0d4772b350401b9ca1a3ddeaa881a052468d34f9|仅记录摘要|

原报告及源码按原路径引用本地资源。runner 的 runs/acceptance314_dev24/ 下公开证据在本包改用 runs_acceptance314_dev24_ 前缀，G 的 eval_frozen_dev24/ 同理。blind_audit_raw.json 以 gzip -9 保存。冻结工作簿、私有映射、盲核密钥及提交原件均未附带。

## 授权环境下复跑

以下命令只在独立可写副本中执行。需恢复原目录名、授权开发数据、Python 依赖和 LibreOffice 7.3.7.2。构建目录恢复为 v31_3_frozen_dev24，运行目录恢复为 v31_unified_live_runner。G 依赖同级 v31_unknown_builder_upgraded，评分器与仓库 [旧构建库](../stage2_v31_2_review/taskB_v31_2_builder/grade_v30.py) 同哈希。各段在相应模块目录独立执行，DATASET 指向授权新冻结目录绝对路径。重新构建会改写输出，须重新核验名册。

```sh
# track1，重建需本地映射与授权原件
python3 desensitize_and_build_dev24.py
python3 -B test_v31_3_builder.py
# track2，仅模拟回放
MAX_CONCURRENCY=1 SAL_DISABLE_OPENCL=1 python3 test_v31_3_repro_e_regressions.py --dataset "$DATASET" --run-prefix acceptance314_dev24
# G
python3 run_baselines.py --dataset "$DATASET" --workers 1
# H，默认读取同级 v31_unknown_builder_upgraded/private 下四份开发底稿
python3 run_builder_ablation.py --jobs 1 --out ./fresh_ablation
```
