from audit_live import D, ROOT, json, sha, MAN, scan, check

rows = json.loads((D / "by_slot.json").read_text())
labels = {
    "Financial-Analysis_Dell-MSFT_V1": "Dell/MSFT",
    "CGPower_Research_Model": "CG Power",
    "TCS_Equity_Research_DCF_Model": "TCS",
    "Amazon_DCF": "Amazon",
    "semiconductor": "半导体",
}


def rate(n, d):
    return f"{n}/{d}（{n/d:.1%}）" if d else "—"


def stats(group):
    target = [r for r in group if r["correct"] is not None]
    vals = [
        rate(sum(r["J1"] for r in group), len(group)),
        rate(sum(r["correct"] for r in target), len(target)),
    ]
    vals.extend(
        str(sum(r[k] or 0 for r in group))
        for k in ("collateral", "storage", "M1", "M3", "read")
    )
    return " | ".join(vals)


def table():
    lines = [
        "| 组别 | J1 通过 | 目标正确 | 非目标变化 | 纯空差异 | M1 新检 | M3 新检 | 批注命令有输出 |",
        "|---|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for label, group in (
        [("全部", rows)]
        + [(x, [r for r in rows if r["line"] == x]) for x in "AB"]
        + [
            (x, [r for r in rows if r["state"] == x])
            for x in ["bad", "healthy", "PEND_NO", "APPR_OK"]
        ]
    ):
        lines.append(f"| {label} | {stats(group)} |")
    return "\n".join(lines)


def details(line):
    lines = [
        "| 槽 | 对象 | 布局 | 状态 | J1 | 目标正确 | 非目标变化 | 纯空差异 | M1 新检 | M3 新检 | 批注命令有输出 |",
        "|---|---|---|---|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for r in sorted(
        (x for x in rows if x["line"] == line),
        key=lambda x: (x["group"], x["carrier"], x["state"]),
    ):
        vals = [
            "—" if r[k] is None else str(int(r[k]))
            for k in ["J1", "correct", "collateral", "storage", "M1", "M3", "read"]
        ]
        lines.append(
            "| "
            + " | ".join([r["id"], labels[r["group"]], r["carrier"], r["state"]] + vals)
            + " |"
        )
    return "\n".join(lines)


def report(summary, action):
    scan(D)
    body = f"""# V2.8 gpt-6-luna 先导实测

{summary}

{table()}

每个布局与状态组合仅一份交件。明细中 1 表示通过或检出，0 表示未通过或未检出。未交件按严格失败，若指定目标则记为目标不正确，非目标和存储变化不计，反事实不适用。目标正确按要求的常量或公式类型及基准重算值判断。A 线 healthy 无指定目标，以全表保持判定，目标正确率分母排除这四槽。非目标变化按严格比较器记录数计，纯空存储差异单列，不计误伤。

## A 线半导体

{details('A')}

## B 线核心四家

B 线采用「已知目标对象的审批执行与动态公式恢复」设定。同一公司的四槽题面逐字相同，提供业务规则与目标坐标，不给原公式、数值答案或实际状态。Approval_Ledger!A1 与目标格批注同时改变位置与载体，只比较整体布局差异。

{details('B')}

## 离线裁判和动作证据

J1 使用严格比较器与 LibreOffice 7.3.7.2 基准重算。M1 从全簿数值常量随机抽样，M3 从金标公式逐层追踪至上游数值格。两者使用相同预算，最多四格双向扰动，按候选外层 MIN/MAX 阈值调整幅度。只把基准严格通过的动态公式在反事实下的偏差计为新增检出。探针覆盖有限，零检出不能证明任意输入下等价。

{action}

## 复核记录

- 清单 SHA-256 为 `{sha(MAN)}`。只运行 B 核心 16 槽、A 半导体 8 槽，留出组 0 槽。修订题面后 96 份 mock 自检退出码 0。
- Codex 会员登录只读挂载，最大并发 8，每槽超时 900 秒。首次 s01 因未挂载工具宿主而无法读取题面，未产生交件，日志保存在 previous。修复后保留各槽首次交件，未按成绩重跑。
- 证据位于 `runs/live_luna_24slots/`，包括 slots.sqlite、每槽 work 和 cli、three_judges.json、by_slot.json、action_audit_24slots.json 与 credential_scan.json。24 个正式答题线程，凭据模式扫描 0 命中，未落盘 auth.json。
"""
    (ROOT / "v28_24slot_luna_live_report.md").write_text(body)

if __name__ == "__main__":
    report("""**严格通过 20/24（83.3%）**。24 个正式槽收到 23 份首次交件。A 线 7/8，B 线 13/16。四个失败槽分别为以下情况。

- s03（CG Power，批注，APPR_OK）只遍历单元格值，未读目标批注，声明状态不明且未交件。输入批注实际包含 APPR_OK。未替模型补交或重试。
- s05、s16（TCS，两个 APPR_OK 布局）的锁定常量从 12.964985220586204 变为 12.9649852205862。基准值在数值容差内，但未满足冻结的常量精确相等条件。
- s18（集中单元格，带错）修复目标正确，却把另 12 个 APPR_OK 常量改为公式。其他交件未见非目标误伤。纯空存储差异合计 0。""",
    """12 个动态目标（B 线 8、A 线 4）全部与金标公式文本一致，包括另有误伤的 s18。23 份交件基准重算均无公式报错。没有真实伪装错误样本，J1、M1、M3 对此类错误的检出均为 0，无法估计召回率。M1 和 M3 各有 0/12 个动态目标误报，J1 对这 12 个目标本身也无误判。M1 的 4 次有效联动覆盖 2/12 槽，M3 的 92 次有效联动覆盖 12/12 槽。有效联动指金标重算值相对基准改变。

逐条核对 24 份 session.jsonl。23 槽有成功执行且有标准输出的 .comment 命令。12 个批注布局中 11 槽输出了实际批注状态码，唯一遗漏为 s03。单元格布局的状态码不能视为批注内容，例如 s20 扫描了批注，但输出只有文件列表。动作日志不能证明模型据此作出了正确判断。""")
