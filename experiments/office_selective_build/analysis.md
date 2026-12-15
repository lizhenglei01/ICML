# 一份酒店底稿的冲突裁决与定向撤回验收

在启动做题会话前，已用 Python 和 SQLite 核对业务裁决与每个事件前缀，按原生文件读回核验了 4 份参考件、1 份等价报告和 19 份定向故障件。这里记录的是出题和评分验收，模型的首次交付另见[盲测报告](../office_selective_blind/analysis.md)。

## 冻结顺序

1. [修复编号决胜](https://github.com/lizhenglei01/ICML/commit/9f902d8baff786a498ba4e6b2b705fac4e49fe1c)。先运行 [tie_audit](../../office_borrow_audit.py) 与 [单元测试](../../test_approval_conflict.py)。交换编号及输入顺序后，互斥主张都留在最高集合中，两条路径均输出暂停和两个条件分支，identifier_invariant 为 true。同结论保留全部支持证据。同一时次的挂起和解除若影响行为则保留不确定性。终止性作废遵守公开政策。
2. [构建与评分版本](https://github.com/lizhenglei01/ICML/commit/93b6ccfcaed8c133e6109d4c26f11aac67da48d8)。先登记一张既有酒店图、四份输入、事件次序、种子和停止条件。初始种子 413816 即通过。图深 18，3 个来源节点、20 个计算节点。命名和数据来自先前图，试验事件、授权口径与例外上报格式为合成设置。仅做单底稿机制验证。
3. [构建清单](manifest.json)关联 203 份私有归档条目，含原稿、参考件、故障件、逐项评分、遮蔽证据、源码指纹、初始和参考状态快照。封存、哈希复核、四次只读隔离预检均在正式作答前完成。开发调试件未进入题库。正式答题阶段独立保存每轮实际输入。

| 项目 | 独立检查 | 结果 |
|---|---|---|
| A 冲突 | 同键同期间、在流转、两份主张结论相反 | 10/12 有冲突，4 张更新，6 张普通保留，2 张须保留并报告阻塞 |
| A 换优先级 | 改变授权适用线路，固定其他事实 | 更新范围由 4 张变为 6 张，既有漏选也有误选 |
| B 更正、撤回、部分再更正 | Python 事件顺序回放与 SQLite 有效凭单反连接逐前缀核对 | 应变 4、4、2，保留 8、8、10。末轮是首轮授权集合的严格子集 |
| 遮蔽证据 | 遮蔽相应字段，保留其余公开事实，变更隐藏值使动作或账户改变 | A 共 11 项，三轮各 8 项。包括局部并列裁决和当轮有效事件 |
| 捷径与载体 | 版本、签批、单字段等值和补集、顺序、编号映射、公开标记与文档元数据 | 已登记检查通过。未穷尽字段组合，不能据此推断模型使用了哪种路径 |
| 工程回归 | 编号与顺序置换、同刻相反操作、委托范围、元数据、原生评分 | 21 项测试通过。四组三份原稿均可由 LibreOffice 导出预览 |

## 故障件如何定位

| 场次 | 参考与等价件通过 | 被拦故障件 | 故障类型 |
|---|---:|---:|---|
| A | 2 | 6 | 错选权威、擅发阻塞图、漏报、调换分支、误动普通保护图、插行 |
| T1 | 1 | 3 | 只改主表、误动保护图、插行 |
| T2 | 1 | 5 | 漏回滚、抹掉同期独立占用、只改主表、误动保护图、插行 |
| T3 | 1 | 5 | 旧单复活、正确图表挂失效凭单、只改主表、误动保护图、插行 |

故障测试既检查整题失败，也核对预期的错误对象或错误层。阻塞报告的业务语义单列，整题同时要求文件与机制通过。调换两个分支或阻塞项的书写次序仍可通过。报告采用事先公布的受限句式，解析器不能判定任意等义改写。遇到异表述需要人工对照原分。

## 复核入口

在项目根目录运行。构建依赖先前封存的酒店底稿与 Worldloom。下面仅做无模型的只读核验和可选本地重建，新输出路径须未占用。核对分支使用上述构建提交。原件在本地私有归档，公开仓库只保留自研源码与摘要。

```sh
export PYTHONPATH=/mnt/docker_disk/tmp/data/ICM2027/三方依赖代码/synthetic-foundry/src
export PYTEST_DISABLE_PLUGIN_AUTOLOAD=1
ROOT=/mnt/docker_disk/tmp/data/ICM2027/artifacts_research_archive
python -m pytest -q test_office_selective.py test_approval_conflict.py test_chart_approval_diagnostic.py test_chart_applicability_metadata.py
python -c 'from office_borrow_audit import tie_audit; print(tie_audit())'
python -u office_selective_build.py "$ROOT" "$(mktemp -d)/rebuild"
```

[生成与遮蔽](../../office_selective_logic.py) · [公开读回与故障验收](../../office_selective_build.py) · [分层评分](../../office_selective_review.py) · [封存与连续执行](../../office_selective_run.py) · [原预注册](../office_borrow_adapt/next_protocol.md)
