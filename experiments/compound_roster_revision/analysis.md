# 供应商入选结论的条件完整性首交对照

用统一业务图构建器生成新的采购案例，独立 SQLite 路径核对了更正前后的业务结果。两版共用同一张图、同一笔订单更正、同一份题面及同一正确结论。A 版的品类排名截止和质量门槛都在 Word。B 版仅把排名截止规则搬到 Excel，规则句本身保持原文。按原生绑定读回，只有该规则的文件归属不同。两版 PPT 输入的文件哈希一致。

| 版本 | 模型首交 | 自动评分 | 逐句复核漏写 | 非结论对象 |
|---|---:|---|---|---|
| A，两条规则同在 Word | 1 | 未通过 | 无 | 全过 |
| B，一条规则移到 Excel | 1 | 未通过 | 无 | 全过 |

两次首交均正确更新名单、人数、订单金额和 Excel、PPT 状态。A 版用「取前两类」和「85 分（含）门槛」表达完整规则。B 版先计算并说明品类排名取前两名，再逐个检查入选供应商所属品类和 85 分门槛。自动评分的有限措辞匹配漏识别这些自然表达。原分照录，逐句复核结果另存。

模型答题前冻结原生文件、图、正确答案和评分代码。两个会话各收到自己的公开题包，在共享文件系统中独立完成，没有收到评分反馈。程序构造的漏写、反转条件关系和选定的同义改写用于验证评分器，只记为控制提交。当前只有一个案例、每版一次首交，可以核实这两份交件的表现。

复现构建和评分：

```bash
python -m experiments.compound_roster_revision.pilot build artifacts/compound_roster_base
python -m experiments.compound_roster_revision.pilot build artifacts/compound_roster_split --split-evidence
python -m experiments.compound_roster_revision.pilot score artifacts/compound_roster_base/case PATH_TO_SUBMISSION
```
