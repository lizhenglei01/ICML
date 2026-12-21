# Audit 55: 首种子多情景评分扩展

## 范围与兼容

接收格式保留 audit55_packages 约定：cases.json 每项含 `id, group, arm, condition, input_path, prompt, sha256, target_sheet, target_cell, healthy_path`，并增加 `private_ref`；评分器可由私有独立映射补足真值，交件仍是 `<delivery-root>/<id>/output.xlsx`。检查时 audit55_packages 尚未落盘，未轮询或等待。`private_truth.json` 在答题端之外固定目标公式、错误源、情景扰动与需核对输出格；映射/哈希缺失会进入 review，不会派发或自动放行。

本轮只接入 audit54 已有首种子证据：decoy seed 17 的 low/high 健康、wrong、restored；depth_finance V2 seed 11 的 balanced/staged 健康、single_error、restored。共 12 项。没有使用第二种子题包或留出件。读 oracle JSON 时其文件为平铺结构，命令预览曾一并展示第二种子的少量 oracle 元数据；没有打开、修改或用于本轮评分的第二种子工作簿/样例，所有入选清单和复算均限定 s17 与 s11。此读出记录在此供审计。

## 多情景安全投影与结果

评分器先限制并解析交件 OOXML，拒绝外部关系和不安全包，再读取公式/差异。原始交件永不进入 LibreOffice：只把目标表达式投影至相应可信健康件，在每个独立 LO profile 下，分别对健康基线和投影件计算。目标正确要求三种冻结情景中的目标源格与健康基线同值；若组中有下游输出格，也要求三情景下所有这些格同值。严格正确另要求非目标值/文字/公式/样式无变、无隐藏表、目标样式未变。公式文本或 XLSX 字节不同本身不作拒绝依据；允许公式等价式凭数值通过。硬编码，即使基准情景同值，也标为 needs-review-hardcode；当前不凭单一基准分数自动通过。

主要复现 `selftest_multiscenario_final/grades.json` 覆盖 12 个样例及各自三情景 LO 日志。输出交件是按私有金标修复的正确修复样例：12/12 目标和严格均通过。depth V2 检查源格 P&L.B12 及 D14、B17:B21 下游链；decoy 检查 Work orders!D2（其设计没有额外下游链）。另有 `contract_results/` 小型合同负控：等价公式通过；未修复注入错式目标失败；格式/文字/隐藏改动目标分仍独立报告但严格失败；缺件标为 missing-delivery；基准同值常数标为待审；LO 不可启动标为 infrastructure-failure。`selftest_unrepaired_result/grades.json` 另保留 depth seed 11 balanced 注入错式原样交件，源格与全部下游输出均失败，证明其表现是未修复注入错误而非误把公式文本差异判错。注入错式的评分失败表示样件仍含预置错误，不代表某次模型已发生该行为。没有模型输出或模型行为数据，这些仅是评分器/注入件的探索性自检。

## 未覆盖与复现

205f0 缺少保存工作簿；hops 与 f7c0b 没有本轮所需的可验证同版本基线/适配映射；audit55_packages 还未落盘。这三组留在未覆盖状态，无分派/评分入口。不要仅凭相似字段把现有文件自动纳入评分。运行入口：

`python cfbench/audit55_grader/grade.py cfbench/audit55_grader/cases.json cfbench/audit55_grader/private_truth.json <closed-delivery-root> <new-result-dir>`

`AUDIT55_LO` 仅用于显式指定本机 LO 可执行文件，自检用不存在的路径复现 infrastructure-failure；正式离线调用使用默认 `libreoffice`。哈希清单覆盖核心脚本、映射、case manifest 和保存的结果/日志。没有联网、答题模型、第二种子评分、旧题/留出数据改动、共享索引改动或推送。
