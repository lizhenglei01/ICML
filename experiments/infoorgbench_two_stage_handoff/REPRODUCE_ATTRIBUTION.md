# 记录归属任务复现

## 旧包

在仓库根目录执行以下命令。压缩包自带历史首次交件和独立 XML 复核。现有环境需要 `openpyxl==3.1.5`。

```bash
python -m zipfile -e experiments/infoorgbench_two_stage_handoff/infoorgbench-two-stage.zip artifacts/attribution_replay
cd artifacts/attribution_replay
python replay.py | tee replay-console.txt
cd ../..
```

## 正常建题入口

复用统一构图和 Worldloom 渲染。生成模型走仓库已有 Codex 路由，独立写每份交接，再独立从原文摘取纪要。默认模式要求联系来件决定、业务上下文和承办对象三条记录。独立核对会话只看混排版 Word 读回的文字。完整材料中必须找对依据与对象。拿掉批准来件的关联记录后，另一会话应能指出至少两个有公开依据的候选对象。程序还会核对批准更正与图中事实是否一致，并用 SQLite 从读回的 Office 数据复算。核对请求、回复和拒绝原因随构建记录归档。

```bash
export PYTHONPATH="$PWD/三方依赖代码/synthetic-foundry/src${PYTHONPATH:+:$PYTHONPATH}"
python -m multifile_reconstruction.reasoning_graph_mvp.logic_first.scenario_bench \
  --program-level 2 --attribution-pair --topic '酒店预订退款' \
  --goal '季度核对每笔预订的应退金额与取消费用，结合多项合成政策发布需要审核的预订名单。将退款来件和预订分别建模，按来源记录归入预订后才计算。' \
  --seed 91011 --effort low --attempts 3 --out artifacts/refund_attribution_example
```

`case/A/public` 和 `case/B/public` 是可分别交给模型的输入。只有纪要 Word 的分组方式不同。原文、公开依据的验证、事件、GT、评分规则和参考交付保存在各层的私有目录与提案记录中。`--reuse` 可在已有完整请求和回复缓存时复放构建。

原注册实验继续按冻结的两个交接字段配对。直接复放其建题缓存时，在原命令中加 `--attribution-evidence fields --reuse`。

用 `--attribution-evidence independent` 可以先分别写承办对象的独立交接会，再在新的模型调用中为每场会单独写摘要。每份原文有 18 至 26 轮对话，摘要有 9 至 12 条记录并附原发言行号。业务事件和归属真值由图预先确定。材料验收要求从混排文本正确回查。独立核对者可引用同一场会的另一条有依据的记录。评分器接受这组引文与原标注引文。移走支持批准来件的这两条中间记录后，仍需有多个候选。混排、Office 渲染和其他评分项沿用原流程。

用 `--attribution-evidence shared-scene` 可以让模型先从既定事件和关联对象生成两个会议共有的工作情况与凭证。程序将各自的简报交给单场写作模型，随后独立摘要，保留审批状态和数值原句。共同背景提案与验证结果在私有 `scene_plan` 记录中。完整混排材料必须能复核所有来件，其中批准来件须依靠指定的中间记录完成归属。只抽掉这条记录之后，独立核对者必须给出至少两个有依据的候选。该模式从正常主题入口可以调用，也可在冻结业务图上单独验证材料生成。

用 `--attribution-evidence arrangements` 可以让每场交接保留一套决定和后续安排。业务图确定对象、数值和审批。规划模型为每场安排一项主要待办、负责岗位和截止日期，定稿后各场独立写作及摘要。程序检查前两场的纪要确实提到同一类凭证，要求盲核查同时找对来件和待办的归属，并继续做抽掉关键记录的对照。Excel 逐对象核对四个新增字段，交换两行的业务结果和证据仍会扣分，即使总计相同。

要做线索位置对照，在正常建题命令中加 `--attribution-evidence contrast`。同一业务案例生成 `case/A`（线索分开放、分组）、`case/B`（线索分开放、混排）和 `case/clear/A`、`case/clear/B`（把现有区分线索也写到决定旁边）。程序先用公开材料做归属核对，再核对拿掉关键记录后两个对象都还可能。四版共享同一业务答案和评分要求，仅纪要文件的写法或排列变化，测试时分别交给四个会话。

## 注册实验

以下命令从仓库根目录执行。模型运行需本机 Codex 登录和通过隔离预检的 Bubblewrap 环境。三案全部验收后才启动六份独立首交。

```bash
python attribution_eval.py build --study artifacts/source_attribution_new
python attribution_eval.py preflight --study artifacts/source_attribution_new
python attribution_eval.py run --study artifacts/source_attribution_new
python attribution_eval.py archive --study artifacts/source_attribution_new \
  --replay-log artifacts/attribution_replay/replay-console.txt
```

逐项原始成绩在 `first_submissions/<题号>__<版本>/native_evaluation.json`。表中分别核对业务字段和引用。只交换正确业务行或只交换正确的引用均会被抓到。公开报告及私有档案哈希见[实验归档](../source_attribution_ab/manifest.json)。
