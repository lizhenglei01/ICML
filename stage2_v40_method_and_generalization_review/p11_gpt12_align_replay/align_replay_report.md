# P11-A 历史交件跨环境复现

**通过。** 04_01 单一底稿的 12 份历史交件，每份 5 个场景、每场景 5 项，共 300 项均满足原容差（绝对 1e-6、相对 1e-8）。非零差值 0 项，最大绝对差 0.0。12 份评分和整表判定均一致，原整表通过 2 份，重评通过 2 份。原始结果见 replay_summary.json（all_equal=true）和 replay_scores.csv，逐项明细仅留本地。

开启 T、TAB 试算各 20/20，关闭返回 denied，退出码 1。调度仅作目录检查。模型调用、真机答题、费用和本任务残留进程均为 0。历史工具记录来自原包。本结果满足该底稿的跨环境历史复现前提，不能证明引擎等价，也不增加新样本。

## 环境核对

两端均为 Linux x86_64。参考内核 6.18.64，本机 6.8.0-110-generic。参考 Python 3.12.16，本机 python3 和 python 均为 3.13.5。requirements.txt 中 openpyxl 3.1.5 一致，lxml 和 et_xmlfile 不同。下表列出全部包差异，None 表示无版本记录。

| 包 | 参考 | 本机 |
|---|---|---|
| lxml | 6.1.1 | 5.3.0 |
| et_xmlfile | 2.0.0 | 1.1.0 |
| numpy | 2.3.5 | 2.4.2 |
| PyYAML | 6.0.3 | 6.0.2 |
| scipy | 1.17.0 | 1.15.3 |
| xlsxwriter | 3.3.5 | 3.2.9 |
| tqdm | None | 4.67.1 |
| xlrd | 2.0.1 | None |

- 参考 LO Dev 26.8.0.0.alpha0，构建 2c87e51eeaa2b413ff4ae097b2705eea1995d8e5，库 SHA-256 为 `1a26a77a054c57e2fef3db9b22d16a328563fe0e37f8d2127d57bb1513a540e5`。
- 本机 LO 7.3.7.2，构建 30(Build:2)，LO_PROGRAM/libmergedlo.so 的 SHA-256 为 `6de52880f917295877da558316bc39eab1d315dccde2114754e4dec1224615cd`。
- 逐字段对照见 align_replay_summary.json 的 environment。启动器以本机 soffice 计算，语言和超时等取探针工作进程配置。未观测或不适用的字段单独标记。

## 运行与审计

原盘 exFAT 不支持符号链接。用 unshare -Urnm bash offline.sh 在本目录 volatile 的私有 tmpfs 中按序运行原始四条命令，未修改系统文件、原包或容差。私有挂载使用系统 libnssutil3.so 解决 Conda 版本冲突，并通过私有 系统配置目录 覆盖层预加载原版 libmergedlo.so 解决退出时崩溃。失败日志见 failed_stage.log、failed2、failed3 和 diag*.log。成功日志见 check2.log、stage.log、dispatch.log、replay.log。

run12 与 replay12 为导出结果。符号链接单独保存在 运行时归档，队列中的绝对路径指向已释放的临时挂载，仅供审计。只读验收使用 python3 -B 加 test_p11_align_replay.py 的绝对路径，核对包清单、调度日志、空白任务目录、探针、逐项结果及本任务进程。
