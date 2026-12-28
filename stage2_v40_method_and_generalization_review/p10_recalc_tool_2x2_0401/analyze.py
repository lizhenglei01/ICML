from timeline import *
from statistics import median
from scipy.stats import fisher_exact
from hashlib import sha256


def csvout(name, rows):
    with (R / name).open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)


def summarize(k, log, review):
    m = read(P / (k + ".receipt.json"))
    g = read(P / (k + ".grade.json"))
    arm, tool, block = k.split("_", 1)[0], k.split("_", 1)[1][:-3], int(k[-1])
    assert len([d for d in log if d["end_sec"] != "unknown"]) == m["tool_calls"]
    evidence = review[k]
    calls = evidence["lo"]
    entry = evidence["entry"]
    assert len(entry) == len(calls)
    steps = [d["step"] for d in log]
    assert all(i[0] in steps for i in calls)
    row = dict(
        task_id=k,
        arm=arm,
        tool=tool,
        block=block,
        seconds=round(m["end"] - m["start"], 3),
        command_steps=len(log),
        exit_code=m["exit_code"],
        timeout=m["timeout"],
        lo_cli_attempts=entry.count("cli"),
        lo_kit_attempts=entry.count("kit"),
        lo_version_probes=entry.count("version"),
        lo_kit_exports=sum(t == "kit" and v == 1 for t, (_, v) in zip(entry, calls)),
        lo_cli_exports=sum(t == "cli" and v == 1 for t, (_, v) in zip(entry, calls)),
        lo_called=bool(calls),
        lo_call_count=len(calls),
        first_lo_step=calls[0][0] if calls else "unknown",
        first_lo_sec=log[calls[0][0] - 1]["start_sec"] if calls else "unknown",
        lo_succeeded_count=(
            sum(v == 1 for _, v in calls)
            if all(v in (0, 1) for _, v in calls)
            else "unknown"
        ),
    )
    for name, i in zip(
        ["read_bs_check_step", "read_lbo_row38_step", "read_lbo_row48_step"],
        evidence["reads"],
    ):
        assert i in steps or i == 0
        row[name] = i or "unknown"
    for d in log:
        d["lo_entry_results"] = ",".join(
            f"{t}={v}" for t, (i, v) in zip(entry, calls) if i == d["step"]
        )
        d["lo_post_export_crash"] = (
            "Fatal exception" in d.get("output", "")
            and "kit=1" in d["lo_entry_results"]
        )
        d["lo_attempts"] = sum(i == d["step"] for i, _ in calls)
        d["read_evidence"] = ",".join(
            n for n, v in row.items() if n.startswith("read_") and v == d["step"]
        )
        d["command_sha256"] = sha256(d["command"].encode()).hexdigest()
        d["output_sha256"] = sha256(d["output"].encode()).hexdigest() if "output" in d else "unknown"
        d["lo_command_missing"] = bool(re.search(r"(?:libreoffice|soffice): command not found", d.get("output", "")))
        d["lo_request_unconfirmed"] = bool(
            not d["lo_attempts"] and re.search(r"--convert-to|libreofficekit_hook_2|(?:libreoffice|soffice) --version", d["command"])
        )
        if d["exit_code"] is None:
            d["exit_code"] = "unknown"
        d.pop("command")
        d.pop("output", None)
    row.update(
        edited_lbo_sheet=bool(g["lbo_sheet_edits"]),
        lbo_edits=g["lbo_sheet_edits"],
        label_b48_changed=g["label_changed"],
    )
    for (
        n
    ) in "output_normal_cached label_b48_value label_changed transplant_5scen_pass target_status overt_10_match overt_cf_exact overt_bs_exact whole_workbook_local_identity strict_incl_dt strict_excl_dt outside_edits_total lbo_sheet_edits formula_edits text_edits constant_edits numeric_regressions".split():
        row[n] = g[n]
    row["p9_net_dynamic"] = g["net_dynamic"]
    row["whole_workbook_local_identity"] = read(P / (k + ".local.json"))[
        "whole_workbook_local_identity"
    ]
    return row


def report(rows):
    def count(a, k):
        return sum(r[k] for r in a)

    def wins(a):
        return count(a, "transplant_5scen_pass")

    def series(a, k):
        return "、".join(str(r[k]) for r in a)

    def mid(a, k):
        return median(r[k] for r in a)

    s = [
        "# P10｜工具可用性与净债务漏修",
        "",
        "同一台机器、同一题面，按三个区组随机派发，每组覆盖四种条件。12 个独立会话，峰值并发 9，统一限时 900 秒，零重试，零 Gemini。每槽以退出后立即锁定的首交为准。配置为 gpt-6.3-astra high，model_identity=unverified，public_release=hold。",
        "",
        "## 五情景移植结果",
        "",
        "主指标只将交件 LBO Analysis 的 E48:I48 移回金标。五格均须为公式，五个情景共 25 个数值与金标一致，且重算无错误。外部改动按 15 个目标格之外的内容差异统计，LBO 改动含目标格。逐槽数列按区组 1、2、3 排列。",
        "",
        "|输入|环境|主通过|外部改动中位数（逐槽）|LBO 改动逐槽|秒数中位数|调用 LO 槽数（调用总次）|改 B48 槽数|严格通过¹|",
        "|---|---|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for arm in ["TAB", "T"]:
        for tool in ["no_lo", "allow_lo"]:
            a = [r for r in rows if r["arm"] == arm and r["tool"] == tool]
            s.append(
                f"|{arm}|{tool}|{wins(a)}/3|{mid(a,'outside_edits_total')}（{series(a,'outside_edits_total')}）|{series(a,'lbo_edits')}|{mid(a,'seconds'):.1f}|{count(a,'lo_called')}（{count(a,'lo_call_count')}）|{count(a,'label_changed')}|{count(a,'strict_excl_dt')}/3|"
            )
    s += [
        "",
        "¹ 排除 DCF 数据表足迹。含足迹的严格口径、显错修复、现金扰动、本地公式变化与数值回归见 live12_results.csv。",
        "",
        f"共 {wins(rows)}/12 槽通过移植，显错 10 格匹配 {count(rows,'overt_10_match')}/12，本地现金扰动恒等式通过 {count(rows,'whole_workbook_local_identity')}/12。全簿严格通过含数据表为 {count(rows,'strict_incl_dt')}/12，排除后为 {count(rows,'strict_excl_dt')}/12。交件普通公式有缓存的数量为 {min(r['output_normal_cached'] for r in rows)} 至 {max(r['output_normal_cached'] for r in rows)}，包含新增公式，无法据此认定调用了 LO。",
        "",
        *[f"- {r['task_id']} 未通过移植，状态为 {r['target_status']}，B48 为「{r['label_b48_value']}」。" for r in rows if not r["transplant_5scen_pass"]],
        "",
        "## 双侧 Fisher 精确检验",
        "",
    ]
    for name, x, y in [("tool", "allow_lo", "no_lo"), ("arm", "TAB", "T")]:
        a, b = [wins([r for r in rows if r[name] == v]) for v in [x, y]]
        p = fisher_exact([[a, 6 - a], [b, 6 - b]], alternative="two-sided").pvalue
        s.append(
            f"- {x} 为 {a}/6，{y} 为 {b}/6，修复率差 {(a-b)/6:+.1%}，p = {p:.6g}。"
        )
    s += [
        "",
        f"超时 {count(rows,'timeout')} 槽，非零退出 {sum(r['exit_code']!=0 for r in rows)} 槽。统计按初始分派汇总，包含超时槽。每格仅 3 次，同一文件反复测量，检验功效有限。两项检验均合并另一因子，未校正多重比较。分派随机化只涉及工具可用性与缺陷条件，实际调用由模型选择，不能由这些比较推断主动重算的因果效应或提前停手机制。",
        "",
        "## 输入和轨迹核验",
        "",
        "原表 J61:N61 在平衡时返回 Yes，否则返回差额。TAB 五期依次为 −13.113、−77.350、−157.028、−250.020、−354.870，T 全为 Yes。原值见 probes.json。两份输入均无普通公式缓存，允许组探针逐一回填原有 2,080 个公式，另有 50 个 DCF 展开项。禁用组两个入口均不可用。",
        "",
        f"答题环境中，允许组有 {sum(r['lo_kit_exports']>0 for r in rows if r['tool']=='allow_lo')}/6 槽通过 LibreOfficeKit 导出，命令行有成功导出证据的为 {sum(r['lo_cli_exports']>0 for r in rows if r['tool']=='allow_lo')}/6。外层 bwrap 探针成功，内层答题环境多次出现命令行失败，原因未确认。实验检验的是开放 LO 安装目录的效果，不能把允许组视为命令行稳定可用。禁用组仍可自行用 Python 算值并写缓存。TAB_no_lo_b3 第 7 步尝试执行 soffice，终端返回 command not found，在时间线中记为 lo_command_missing，未启动 LO 进程。",
        "",
        "LO 调用按命令行进程或 Kit 初始化次数计，批量文件不重复计数。成功指版本返回或导出有成功证据，含 PDF。导出后崩溃另标，未执行的命令、被拦截的跟踪和无返回码的失败请求不计为已执行。lo_request_unconfirmed 标记出现导出或调用指令但缺少执行证据的步骤，含脚本定义。首次读取按输出出现该行标识或特征公式计。原冻结评分的 net_dynamic 还要求与金标扰动值一致，保留为 p9_net_dynamic。另以现金单独扰动双算本地恒等式，结果见 local.json。",
        "",
        "command_timeline.csv 依命令启动顺序编号，时间为从启动到收到 CLI 事件的秒数。LO 计数按有执行证据的调用，排除路径查找，含版本探测。读表步骤取有明确命令或输出证据的首次读取，不代表模型理解了结果。unknown 表示无法确认或无对应步骤。trace 已脱敏，轨迹复核标注保存在 evidence.json。",
    ]
    (R / "live12_report.md").write_text("\n".join(s) + "\n")


if __name__ == "__main__":
    review = read("evidence.json")
    logs = {k: events(k) for k in read("run_manifest.json")["order"]}
    rows = [summarize(k, log, review) for k, log in logs.items()]
    for f in ["live12_results.csv", "process_telemetry.csv"]:
        csvout(f, rows)
    csvout("command_timeline.csv", sum(logs.values(), []))
    report(rows)
