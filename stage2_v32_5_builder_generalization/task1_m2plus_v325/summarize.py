from run_m2plus_v325 import A, B, ROOT, P, inputs, load
import csv

old = load(A / "selection_trace.json")["families"]
for x in load(B / "coldstart2_family_summary.json"):
    old[x["candidate_id"]] = dict(
        selected=None, seconds=x["elapsed_seconds"], eligible=x["candidate_count"]
    )
rows = []
for fid in inputs():
    for version, r in [("frozen", old[fid])] + [
        (s, load(P / s / (fid + ".json"))) for s in ("step1", "step2")
    ]:
        ok = bool(r["selected"])
        if ok:
            assert r["score"]["joint"]
            err = max(x[2] for checks in r["score"]["checks"].values() for x in checks)
            reason = "—"
        else:
            err = "—"
            reason = (
                {"C058": "基线 #DIV/0!", "C063": "无静态候选"}
                if version == "frozen"
                else {
                    "C058": "闭包或重建拒绝，H 有 10 处报警",
                    "C063": (
                        "无静态候选"
                        if version == "step1"
                        else "1 个端点，7 个 A* 序列拒绝"
                    ),
                }
            )[fid]
        rows.append(
            [
                fid,
                version,
                r["eligible"] if r["eligible"] is not None else "—",
                r["selected"].split("!")[-1] if ok else "—",
                "8" if ok else "0",
                "是" if ok else "否",
                str(err),
                f'{r["seconds"]:.2f}',
                reason,
            ]
        )
headers = ["族", "版本", "候选", "目标坐标", "槽数", "A*", "最大误差", "秒", "失败原因"]
with (ROOT / "comparison.csv").open("w") as fp:
    csv.writer(fp).writerows([headers] + rows)
table = "\n".join(
    "|" + "|".join(map(str, row)) + "|"
    for row in [headers, ["---"] * len(headers)] + rows
)
report = (
    """# M2+_v325 开发验证

种子 731，每族最多试 8 个、至多选 1 个。C058、C063 已在 dev6.json 转入扩展调优集，不能再算独立冷启动样本。三个版本均为 **4/6**，原开发四族均为 **4/4**。新版本解决了基线中止，未增加合格题。建议保留 Step 1，终端扩展仅作实验。

## 结果

冻结列取自既有 Track A、B 记录，两个新版本为本地独立运行。秒数含锁等待，期间有并发排队，旧冷启动为进程墙钟，不宜据此比较速度。仅展示表内坐标，完整目标和逐项轨迹留在隔离目录。未成题不计误差。

"""
    + table
    + """

## C058

冻结入口第 80–81 行在首次 Engine.run([b]) 遇到任一重算错误即抛 ValueError。此次转换退出码为 0，只有一格 #DIV/0!。新版按地址与错误类型保存完整基线，禁止新增或变型。静态筛选排除错误闭包，重建前再查平移序列、错误引用和下游的联合闭包。独立裁判由 H、U 重建依赖关系，检查目标、上游、下游及其依赖。A* 仅复制相关结构且不容许错误。转换失败仍拒绝。

两个新版本均有 9 个候选。预算内 3 个端点，3 个扩展闭包含基线错误，2 个 A* 序列未获验证。原 H 独立盲扫已有 10 处报警，即使重建成功也不能放行。未改写原题面或豁免报警。未产出槽，未验证该族双态数值等价。

## C063

原件副本 46,866 字节。204 个解析节点按首次拒因分为非算术或非 SUM 14、终端 74、无共识 45、非数值或零 45、缺双驱动 26。另 231 个解析失败均为不支持 ABS 函数，未将其当作数值叶子。

仅严格候选池为空时，Step 2 将终端自身作为验证输出，保留响应性、双驱动、唯一性和精确配对。74 个终端中 13 个不符算式、16 个无共识、1 个缺双驱动、1 个依赖不支持。余 43 个含 11 个端点。预算内 7 个内部点均未通过重建序列检查。另对全部 32 个内部点逐一注入指定故障并盲扫，均为纵向且左侧标签不统一，0 个得到唯一目标报警。结论限于当前规则和故障生成器，不能推断其他任务均不可行。

## 复核与边界

用 bash offline.sh run_m2plus_v325.py --step 1 和 --step 2 分别构题，再运行 bash offline.sh terminal_audit.py、python3 -B summarize.py、python3 -B test_m2plus_v325.py。每个 LO 批次沿用原互斥锁，无外层重复锁。无模型调用。公开文件仅含脱敏汇总。逐格信息、工作簿和题面仅限本机隔离使用。

自测对比规范化哈希、B-U 哈希和完整目标，核验双布局 K/U 同字节、U/H 同题面、XML 无定位差异、H 零报警及唯一故障。对逐字节相同的八槽组去重后重算，每组检查 H/U 各基线及两驱动各 ±1 共十种配对，最大绝对误差为 0。

冻结入口按指定 SHA-256 核验。封存核验只比对两份既有 222 项哈希清单、Track B 元数据快照与历史核验结果，并重哈希两份批准副本。严守封存边界，未重新读取或 stat 原件，无法独立断言快照之后的实时元数据未变。
"""
)
(ROOT / "m2plus_v325_report.md").write_text(report)
