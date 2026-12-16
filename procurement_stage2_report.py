"""Seal the completed batch and publish short Chinese reports separately from the frozen hotel packages."""

from pathlib import Path
from datetime import datetime
from tempfile import TemporaryDirectory
import sys, shutil
import publish_office_pack as desk
from research_archive import Archive, verify_inventory
from procurement_stage2.core import *
from procurement_stage2.run import check

DEST = Path.home() / "桌面/Office_采购授标第二阶段_20261216"


def archive():
    lock = check()
    data = read(ROOT / "post/procurement_results.json")
    require(len(data["rows"]) == 12 and data["consistency"], "missing trials or asset drift")
    require(not (DEFAULT / JOB).exists(), "already sealed")
    rows = data["rows"]
    schedule = read(ROOT / "dispatch.json")
    require([x["id"] for x in schedule] == [x["id"] for x in rows], "dispatch order")
    moments = []
    for r in rows:
        rc = r["receipt"]
        moments.extend(
            [(datetime.fromisoformat(rc["started"]), 1), (datetime.fromisoformat(rc["ended"]), -1)]
        )
    active = peak = 0
    for ts, delta in sorted(moments):
        active += delta
        peak = max(peak, active)
    duration = (max(moments)[0] - min(moments)[0]).total_seconds()
    checks = dict(
        peak_processes=peak,
        duration_seconds=duration,
        submitted=data["all"]["submitted"],
        distinct_threads=data["counts"]["unique_threads"],
        frozen_inputs=lock["frozen_assets"],
        post_inputs=locks(),
        order=[x["id"] for x in schedule],
        sessions=[
            dict(
                id=r["id"],
                started=r["receipt"]["started"],
                ended=r["receipt"]["ended"],
                client_verified=r["receipt"]["client_verified"],
            )
            for r in rows
        ],
        regression=lock["score_regression"],
        quality=lock["quality_bypass"],
        server_effort_echo="unverifiable",
        protocol_sha256=digest(ROOT / "protocol.json"),
    )
    require(checks["frozen_inputs"] == checks["post_inputs"], "asset drift")
    checks["sample_review"]=read(ROOT/"scope_review.json")
    write(ROOT / "post/verification.json", checks)
    shutil.copyfile(ROOT / "protocol.json", ROOT / "post/protocol.json")
    a = Archive(LABEL, JOB, private_root=DEFAULT)
    for p in sorted(ROOT.rglob("*")):
        rel = p.relative_to(ROOT)
        if not p.is_file() or p.is_symlink() or "submission" in rel.parts:
            continue
        a.add(p, rel, "first_delivery" if "first_delivery" in rel.parts else rel.parts[0])
    for t in (ROOT / "trials").iterdir():
        for p in (t / "submission").rglob("*.py"):
            if p.is_file() and not p.is_symlink():
                a.add(
                    p, Path("trial_code") / t.name / p.relative_to(t / "submission"), "executed_workspace"
                )
    a.seal(
        "采购资格与授标结算四组低推理请求盲测",
        "independent_procurement",
        dict(
            base=BASE,
            model=MODEL,
            client_requested_effort="low",
            server_effort_echo="unverifiable",
            sessions=12,
            submitted=checks["submitted"],
            protocol_sha256=checks["protocol_sha256"],
            peak=peak,
            elapsed_seconds=duration,
            stage1_sha256=lock["frozen_assets"]["stage1_inventory"],
            source_locks_equal=True,
            tracks=data["all"]["tracks"],
            confirmed_sessions=data["all"]["evaluable"],
        ),
    )
    pin = read(a.public / "manifest.json")["private_archive"]["inventory_sha256"]
    verify_inventory(a.private, pin)
    print(a.private, len(a.files), pin)


def tab(data):
    out = ["| 组别 | 业务裁决 | 跨文件同步 | 结构与重算 | 修改日志 |", "|---|---:|---:|---:|---:|"]
    for name, x in [*data["groups"].items(), ("合计", data["all"])]:
        rates = [str(x["tracks"][k]["passed"]) + "/" + str(x["tracks"][k]["denominator"]) for k in TRACKS]
        out.append("| " + " | ".join([name, *rates]) + " |")
    return "\n".join(out)


def publish():
    root = DEFAULT / JOB
    pin = read(Path("experiments") / LABEL / "manifest.json")["private_archive"]["inventory_sha256"]
    verify_inventory(root, pin)
    data = read(root / "post/procurement_results.json")
    info = read(root / "post/verification.json")
    notes = read(root / "review.json")
    diag = read(root / "post/log_diagnostic.json")
    commit = git("log", "-1", "--format=%H", "--", "experiments/" + LABEL + "/manifest.json")
    require(commit and len(commit) == 40, "commit")
    reports = {}
    reports[
        "01_四轨结果.md"
    ] = f"""# 采购授标第二阶段 · 单一底稿

GPT-6.2-sol 共派发 12 个独立会话，收到 {info['submitted']} 份首交。客户端请求 low，服务端实际档位无法核实。三批交叉，每批四组各一题，进程并发峰值 {info['peak_processes']}。首发至最后会话结束用时 {info['duration_seconds']/60:.1f} 分钟。

{tab(data)}

P_A 的特殊制度在正文、正式核准在幻灯片页面。P_B 只把核准放备注。P_C 用 Word 脚注和 Excel 批注承载特殊制度，核准仍在页面。P_D 两项都在附属位置。

业务看 Excel 逐户裁决与实算总额。同步看 Word 回执和图表三处能否与本次台账对上，数值全错但一致也可通过同步。结构看只读区、断网重算和渲染。日志核对六字段与每个文件的首次写入先后。四轨分开报告。

唯一同步扣分在 P_C_3。Word 回执列了 03 和 06，又列了“suppliers-04 超界（无上报编号）”。制度只要求缺证和争议上报，冻结评分精确核对这两类。题面未明说能否附列超界说明，记为范围争议，保留原分。图表缓存、内嵌工作簿和配套表均正确。

日志轨为冻结原分。另查六字段齐全且 before 如实记作空值的日志，逐格比对原稿与实交，允许已核对的空值后共 {diag['diagnostic']}/{len(diag['rows'])} 份合规，详见 log_diagnostic.json。诊断不改原分。

执行证据能确认 8 份脚本计算并核对完整质量链，另外 4 份证据不足。384/512 种核准组合即使绕过质量筛选，金额也不变。本轮不能凭交付正确证明完整走过 18 层。重复会话来自同一底稿，不能估计其他采购项目的错误频率。
"""
    stats = data["all"]
    methods = []
    for m, n in [("graph", "依赖图"), ("position", "仅位置"), ("random", "随机")]:
        r = stats["risk"][m]
        methods.append(
            "| "
            + " | ".join(
                [
                    n,
                    *(
                        [f"{r[k]:.3f}" for k in ("risk_hit", "precision", "recall")]
                        if r
                        else ["不可评价"] * 3
                    ),
                ]
            )
            + " |"
        )
    reports[
        "02_事前预测验收.md"
    ] = f"""# 风险预测与后果预测

## 哪些遗漏有可核查证据

可评价 {stats['evaluable']} 个会话，另有 {stats['not_evaluable']} 个会话没有可确认遗漏。后者不进风险分母。原排序至少命中一处的会话数为 {int(stats['graph_hits'])}。

| 方法 | 命中率 | 精确率 | 召回率 |
|---|---:|---:|---:|
{chr(10).join(methods)}

21 个候选节点包含 12 条规则与 9 份正式件。四组依次取 8、8、1、8 个，截止位并列采用均匀随机打破的精确期望。精确率按命中节点数除以预测数，召回率除以确认遗漏数。按可评价会话等权平均。没有证据不能按零命中处理。

## 错误交件是否符合预测

本批没有业务错误交件，后果预测没有可检验样本。P_C_3 在事件 18 的自检中预期 01 与 02 授标，金额合计 94,600 元。计算程序实际使用含等号的门槛，事件 20 打印了正确的 90,000 元名单，事件 23 修正旧断言。不能用过程中相似的金额认定漏读某份核准。

有独立执行证据且签名精确匹配 {stats['consequences'].get('mechanism_hit',0)} 份，仅终稿匹配 {stats['consequences'].get('signature_only',0)} 份，签名库未命中 {stats['consequences'].get('no_match',0)} 份。业务通过的会话不计入后果验收。

必须同时匹配逐户状态、名次、件数、金额、异常号集合与总额。72 种签名中 67 种对应多个机制或组合。实际行为以独立执行记录核定，不能从合计或相似错账倒推漏读。见采购结果 JSON 的 consequence 字段。
"""
    detail = []
    for r in data["rows"]:
        k = r["id"]
        if not r["submitted"]:
            detail.append(f"| {k} | 运行异常 | — | — | — |")
            continue
        flags = "".join("✓" if r["tracks"][x] else "×" for x in TRACKS)
        note = notes[k]
        detail.append(
            "| "
            + " | ".join(
                [
                    k,
                    flags,
                    str(r["score"]["observed"]["total"]),
                    ",".join(map(str, note["echo_lines"])) or "—",
                    ",".join(map(str, note["execution_lines"])) or "—",
                ]
            )
            + " |"
        )
    reports["03_逐会话证据.md"] = (
        """# 首交逐条索引

四符号依次表示业务、同步、结构、日志。行号对应各自 events.jsonl 的命令完成行。

| 会话 | 四轨 | 总额元 | 回显行 | 计算或落盘行 |
|---|---|---:|---|---|
"""
        + "\n".join(detail)
        + "\n\n"
        + "\n".join(f"- {k}  {v['basis'][:90]}" for k, v in sorted(notes.items()))
        + "\n"
    )
    reports[
        "04_归档与边界.md"
    ] = f"""# 冻结证据索引

- GitHub 提交 {commit}
- 采购底稿提交 {BASE}
- 采购第一阶段清单 {info['frozen_inputs']['stage1_inventory']}
- 盲测协议 {info['protocol_sha256']}
- 本轮清单 {pin}
- 私有原件 {root}

酒店四份归档及采购源图和第一阶段清单已分别在启动前、批次之间和结束后核对。完整前后哈希见 verification.json。原稿和预测未改。原始首交、命令返回、写入时序、离线转换和分轨评分按会话独立保管。

本目录的 protocol.json 为冻结协议。procurement_results.json 保存逐户得分与预测核验。four_stage_traces.json 保留四阶段索引及审核记录，正则命中只供定位。inventory.json 为原始封存清单。所有 JSON 逐字节核验。GitHub 仅公开代码、汇总与封存索引。

核验工具能确认日志与各文件首次写入顺序，无法单凭文件系统事件确认每个单元格的逐次先后。缺乏明确回显或可核执行条件一律保留证据不足。
"""
    with TemporaryDirectory() as tmp:
        b = Path(tmp) / "reports"
        b.mkdir()
        for n, s in reports.items():
            (b / n).write_text(s)
        orig = desk.DEST
        try:
            desk.DEST = Path(tmp) / "verified"
            desk.publish(
                b,
                run_archive=root,
                required=[
                    "procurement_results.json",
                    "four_stage_traces.json",
                    "verification.json",
                    "protocol.json",
                    "log_diagnostic.json",
                ],
                inventory_sha256=pin,
            )
            stage = desk.DEST
            shutil.copyfile(root / "inventory.json", stage / "inventory.json")
            files = desk.inventory(stage, new=True)
            require(files["inventory.json"] == pin, "index")
            desk.DEST = DEST
            desk.replace_package(stage, files)
            require(desk.inventory(DEST, new=True) == files, "desktop")
            print(DEST, {n: len(s) for n, s in reports.items()})
        finally:
            desk.DEST = orig


if __name__ == "__main__":
    {"archive": archive, "publish": publish}[sys.argv[1]]()
