# M2+ 离线构题

复制整个 `m2plus_portable/`，进入该目录执行下列命令。只读取清单指定的工作簿，无需开发仓库、API 密钥或模型服务。只处理有权使用的文件，建议在已断网的隔离环境中运行。程序不创建网络沙箱。

## 环境

Linux，Python 3.10+（启用断言，不能用 -O），openpyxl 3.1.5，lxml 5.3.0，LibreOffice Calc，支持 fcntl.flock 的可写目录。实测 Python 3.13.5 与 LibreOffice 7.3.7.2。为复现冻结结果请使用相同版本。程序记录实际版本，允许其他 LO 版本运行，跨版本不保证字节一致。预先安装依赖，离线可从本地 wheel 目录安装。

```bash
python3 -m pip install --no-index --find-links ./wheels -r requirements.txt
soffice --version
```

## 清单与运行

把以下格式的 UTF-8 JSON 保存为 manifest.json。相对路径从清单所在目录解析，也可使用绝对路径。依次列入全部 18 份文件，无需按 16+2 分批。family_id 为唯一匿名代号，1 至 64 位，首字符为英文字母或数字，其余还允许下划线与短横线。

```json
[
  {"family_id":"EN01","path":"books/01.xlsx"},
  {"family_id":"EN02","path":"books/02.xlsx"}
]
```

```bash
python3 -B run_m2plus_portable.py --manifest manifest.json --out-dir output326 --seed 731 --budget 8 --prep-mode v326
```

默认即上述种子、预算和模式。预算限制每本尝试的候选数，每本最多产出一套。切换预处理时使用新输出目录。

```bash
python3 -B run_m2plus_portable.py --manifest manifest.json --out-dir output328 --prep-mode v328_prep --soffice /usr/bin/soffice --lo-lock .lo.lock
```

默认通过 PATH 查找 soffice，锁位于输出目录的 .lo.lock。多个批次需要串行使用 LO 时指定同一个锁。每批按清单顺序执行，单本异常后继续。退出码 0 表示批次已完成，逐本结果看 status。清单整体格式错误、环境缺失或输出冲突会导致非零退出。

## 冻结口径和数据边界

- v326 沿用历史外部输入规范化、候选排序和注错、默认 step 2（严格池为空才回退到终端候选）、A* 重建与独立裁判。v328_prep 先剥离可配对的工作表 HTTP、HTTPS、mailto 链接并规范化空字符串。危险外链仍拒绝。两版保留解包后 50,000,000 字节上限和重复包成员检查。
- 规范化清理作者、批注作者、页眉页脚及图片图表等。清单可另加 `"redactions":{"原文":"Entity01"}`，按长串优先、不区分大小写替换表名、文本、公式、批注正文和定义名称的引用文本。默认空映射与历史外部入口一致。为保持公式语义，程序不会猜测实体。**匿名目录名不保证工作簿正文匿名**。请在本地审查原始内容、映射及产出后再共享。清单、工作簿和槽位对应关系均按敏感数据保管。
- B 与 Astar 各有 C 缺失、K 已知位置、U 盲查、H 无错四态。LO 对 H/U 各测基线及两驱动各两次扰动，比较两布局共 10 个情景，要求最大误差为 0。逐次核对完整错误位置与类型，B 只允许与基线完全相同且不触及保护范围的错误，Astar 不允许错误。裁判另做结构、盲检、稳定性、响应及见证检查。

## 输出

- `anonymous_inputs/<id>/input.xlsx` 与 `prompt.txt` 为匿名交付对。id 取内容与提示联合摘要的前 24 位。相同内容可能跨家庭复用。只采用 complete_sets 为 1 的家庭。
- `summary.json` 包含配置、版本、model_calls、按清单顺序排列的 families 和三列 totals。items 记录布局、状态、匿名 ID 及两个文件的 SHA-256。canonical_sha256 为规范化工作簿摘要。汇总不导出源路径、表名、单元格、错误坐标或原始堆栈。
- `funnel.csv` 每本一行。status 为 success、unsupported 或 failed。stage、failure、reason 记录阶段、异常类或拒绝类别与安全原因。可能包含原文的异常仅报告函数和行号。eligible、attempts 为候选和尝试数，baseline_errors 为基线错误数。H_alarms、U_hits 为 B 的盲检计数，JSON 另含 Astar 对应值。scenarios、max_error、all_gates 为情景数、最大误差及门禁结果。未到达的指标留空。
- raw_inputs 计提交的槽位记录数。valid_slots 只计通过联合门禁、文件非空且两个摘要吻合的不同布局与状态组合。complete_sets 要求同一家庭恰好 8 条、8 个独立 ID 且覆盖所有组合。部分套件的有效槽仍单独计数。

## 合成冒烟

```bash
python3 -B test_m2plus_portable.py
```

测试复制整个包到新建的 /tmp/isolated_m2plus_smoke_*，清除 PYTHONPATH，生成含文件外链的失败样本及双表动态财务样本，分别实跑两种模式。断言退出码 0、首本失败、次本三列 8/1/8、10 情景误差 0、双布局 H 零报警与 U 唯一命中，并重验文件摘要。另测网页链接的模式差异。测试结束自动删除临时目录。可用以下命令保留自建样本和输出。

```bash
python3 -B make_synthetic_workbook.py demo
python3 -B run_m2plus_portable.py --manifest demo/manifest.json --out-dir demo-out
```
