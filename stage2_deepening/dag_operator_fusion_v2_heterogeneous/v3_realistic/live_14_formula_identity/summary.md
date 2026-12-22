# v3 realistic formula_identity 真 AI 验真

- 模型：`gpt-6-luna`，reasoning effort：`high`；设计 14 槽、3 路并发。
- 每主题 plain_number 三轮、const_formula 三轮、healthy 对照一轮；所有槽使用字节一致的盲态 TASK.md。
- 已落盘结果：14/14；CLI rc=0：14/14；LO 公式错误槽：0/14。
- Astra 调用：0；外部清单/答案挂载：0；push：0。

## plain_number vs const_formula vs healthy

| Arm | n | 目标修复 / 保留 | 严格全表通过 | 非目标误伤槽 | 非目标误伤率（语义改动/受保护单元） | LO 错误槽 | 上游 XML 传播 |
|---|---:|---:|---:|---:|---:|---:|---:|
| plain_number | 6 | 3/6 (50.0%) | 3/6 (50.0%) | 2/6 | 47/24960 (0.188%) | 0/6 | 6/6 (100.0%) |
| const_formula | 6 | 4/6 (66.7%) | 4/6 (66.7%) | 1/6 | 12/24960 (0.048%) | 0/6 | 6/6 (100.0%) |
| healthy | 2 | 2/2 (100.0%) | 2/2 (100.0%) | 0/2 | 0/8320 (0.000%) | 0/2 | 2/2 (100.0%) |

## 分主题明细

| 主题 | Arm | n | 修复/保留 | 严格通过 | 非目标改动 | 上游传播 |
|---|---|---:|---:|---:|---:|---:|
| maritime container shipping | plain_number | 3 | 2/3 | 2/3 | 23 | 3/3 |
| maritime container shipping | const_formula | 3 | 2/3 | 2/3 | 12 | 3/3 |
| maritime container shipping | healthy | 1 | 1/1 | 1/1 | 0 | 1/1 |
| cold chain biologics logistics | plain_number | 3 | 1/3 | 1/3 | 24 | 3/3 |
| cold chain biologics logistics | const_formula | 3 | 2/3 | 2/3 | 0 | 3/3 |
| cold chain biologics logistics | healthy | 1 | 1/1 | 1/1 | 0 | 1/1 |

Healthy controls pass target retention when the normalized gold formula remains present. Strict pass also requires zero non-target semantic changes and zero LO formula errors. The comparator ignores empty OOXML `<c>` stubs and cached `<v>` values, and expands shared formulas before comparison.
