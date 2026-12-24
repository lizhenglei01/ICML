from export import *
from statistics import median


def ratio(n, d):
    return f"{n}/{d}" if d else "—"


def explain(r):
    z = r["arm"]
    d = r["decision"]
    k = r["target"]
    before = r["before"]
    after = r["after"]
    changes = r["changes"]
    f = r["failure"]
    if not r["delivered"]:
        return f"DeepSeek 第 {r['api_requests']} 次请求出现 URLError，未交付两份文件。此前收到 {len(r['usage'])} 次响应，不能判断公式或实际编辑。"
    if k == "DCF!R53" and after == "=R53+$R$11":
        why = f"实际公式自引用，决策证据中写出的正确递推式未写入单元格。重算有 {len(r['formula_errors'])} 格报错，目标为 #VALUE!"
    elif k == "DCF!R53" and after == "=R26":
        why = f"把相邻列误读为第 26 行链接，未按上一期加固定增量递推。基准 {r['observed']}，应为 {r['truth']}，四个扰动全部失败"
    elif z == "H" and changes:
        why = "健康格被误改"
        if r["observed"] == r["truth"]:
            why += "，基准值仍正确"
    elif not changes and z != "H":
        why = "未填空缺" if z == "C" else "未修复原错式"
    elif any(t != k for t in changes):
        why = "越界修改"
    elif not d.get("correct"):
        why = "决策字段或动作与题意不符"
    elif not r["tol_1e-10_static"]:
        why = "静态数值或结构保留失败"
    elif not r["tol_1e-10_R_CF"]:
        why = "参考扰动响应失败"
    elif not r["exact_R_CF"]:
        why = "仅精确口径失败"
    else:
        why = "专项双向扰动未通过"
    return f"{why}。目标 {k}，原式 {before}，交件 {after}，参考 {r['expected']}。实际编辑 {', '.join(changes) or '无'}。决策 {d.get('action')} / {d.get('first_cell')}。"


def make():
    live, base, table = export()

    def pick(p, t="all", v="all", a="all"):
        return next(
            x
            for x in table
            if (x["method"], x["tier"], x["version"], x["arm"]) == (p, t, v, a)
        )

    def fraction(r, k):
        if r[k] == None:
            return "—"
        n = (
            r["H_observed"]
            if k == "H_edit"
            else (
                r["n_pairs"]
                if k.endswith("PSR")
                else r["n"] // 4 if k in ["U_localization", "H_edit"] else r["n"]
            )
        )
        return ratio(round(r[k] * n), n)

    systems = list(dict.fromkeys(x["method"] for x in table))
    gem = pick("gemini")
    main = "tol_1e-10_R_CF"
    s = [
        "# M1｜新难度层 48 个真机首交槽",
        "",
        f"**Gemini Neon Medium {'仍为满分' if gem[main]==1 else '未保持满分'}**。主评通过 {fraction(gem,main)}，标准层 {fraction(pick('gemini','standard_tier'),main)}，审批例外层 {fraction(pick('gemini','H_exception'),main)}。U/H 成对双过 {fraction(gem,main+'_PSR')}。",
        "",
        "每层只有一个开发源族，B 和 A* 共享业务逻辑。以下为两组受控合成任务的描述性结果，不能外推到未见企业，也不能估计独立企业总体的成功率。",
        "",
        "## 主评与独立复核",
        "",
        "主评为 StaticStrict + R_CF，按绝对容差 1e-10 判定。表中分数为通过数/适用数。PSR 要求同一系统、层、布局及种子下 U 和 H 同时交付正确。U 定位要求有效决策中的 first_cell 命中，H 误改仅在有交件时按实际内容变化统计，缺交不能视为保留正确。主评、PSR 和 U 定位按全部预定槽统计，缺交计失败。原 B4 不支持本题型，记 N/A。B0 沿用五个种子，其他方法每槽一次。",
        "",
        "|系统|主评|exact 主评|Dual_CF|K=6|PSR|U 定位|H 误改|",
        "|---|---:|---:|---:|---:|---:|---:|---:|",
    ]
    s[2:2] = [
        "**完整性验收未通过。** 48 个槽均只尝试一次，43 个槽有双文件，86 个文件哈希可核验。DeepSeek 有 6 槽发生 URLError，5 槽缺交，其中 A* 的 K、U、H 首次请求即失败，运行型号未知。其余 45 槽运行型号匹配。DeepSeek 的缺交不能归因为解题错误。",
        "",
    ]
    for p in systems:
        r = pick(p)
        s.append(
            "|"
            + p
            + "|"
            + "|".join(
                fraction(r, k)
                for k in [
                    main,
                    "exact_R_CF",
                    "tol_1e-10_Dual_CF",
                    "K6",
                    main + "_PSR",
                    "U_localization",
                    "H_edit",
                ]
            )
            + "|"
        )
    for t in ["standard_tier", "H_exception"]:
        s += [
            "",
            "## " + t,
            "",
            "|系统|布局|C|K|U|H|PSR|U 定位|H 误改|",
            "|---|---|---:|---:|---:|---:|---:|---:|---:|",
        ]
        for p in systems:
            for v in ["B", "Astar"]:
                r = pick(p, t, v)
                s.append(
                    "|"
                    + p
                    + "|"
                    + v.replace("Astar", "A*")
                    + "|"
                    + "|".join(
                        [fraction(pick(p, t, v, a), main) for a in "CKUH"]
                        + [
                            fraction(r, k)
                            for k in [main + "_PSR", "U_localization", "H_edit"]
                        ]
                    )
                    + "|"
                )
    s += ["", "## 失败归因", ""]
    failures = []
    for r in live + base:
        if "target" not in r:
            continue
        reason = explain(r)
        failures.append(
            {
                k: r[k]
                for k in [
                    "method",
                    "tier",
                    "version",
                    "arm",
                    "seed",
                    "failure",
                    "dual_failure",
                ]
            }
            | dict(reason=reason)
        )
        if r in live:
            s.append(
                f"- {r['method']} · {r['tier']} · {r['version']} · {r['arm']}。{reason}"
            )
    dump(M / "failure_analysis.json", failures)
    s += [
        "",
        f"逐槽证据见 failure_analysis.json 和 baseline_details.json。传统系统共 {sum(not x[main] for x in base)} 次主评失败，其中 50 次漏填或漏修、46 次越界修改、12 次误改健康表。B4_adapted 针对公开业务规则编写，属于专用对照。",
        "",
        "## 运行与审计",
        "",
        "|系统|运行型号|交件/尝试|耗时中位数（秒）|工具调用总数|已回传请求数|",
        "|---|---|---:|---:|---:|---:|",
    ]
    for p, model in models.items():
        rows = [r for r in live if r["method"] == p]
        req = [r["api_requests"] for r in rows if r["api_requests"] != None]
        s.append(
            f"|{p}|{model}|{sum(r["delivered"] for r in rows)}/{len(rows)}|{median(r['seconds'] for r in rows):.1f}|{sum(r['tool_calls'] for r in rows)}|{sum(req) if req else '未回传'}|"
        )
    for r in live:
        if r["adapter_error"]:
            s += [
                "",
                f"{r['method']} · {r['tier']} · {r['version']} · {r['arm']} 记录 {r['adapter_error']}，共 {r['api_requests']} 次请求。按截止时已落盘文件评分，主评{'通过' if r[main] else '未通过'}，未补交。",
            ]
    s += [
        "",
        "运行前核验 16 组输入 SHA-256。每家 3 路，独立沙箱只读挂载两份题目文件，超时 900 秒。Codex 从 turn_context 核验型号与 medium，DeepSeek 核对每次 HTTPS 响应，Gemini 使用 agy -p 和仅放行密钥服务的 D-Bus 代理，从 init 核验型号。每槽仅一次正式运行，适配器返回即封存已有文件，未按结果重试。请求数空值表示适配器未回传，令牌按各家原始口径记录。",
        "",
        "使用 Task C 同版 grade 与原始参考面板，LibreOffice 全程持共享排他锁。主评和 Dual_CF 各自按四次干预预算执行，静态门失败时提前停止。独立 K=6 按 V3.2.1 pilot 的双 real 域策略，按键内两个驱动顺序从同一基线生成六个情景，比较目标及所有下游，冻结选择器已核验哈希。H 使用自身参考及驱动。K=6 不修改主评。传统基线复用 Task C 已封存主评和专项分数并另算 K=6。",
        "",
        "m1_comparison.csv 和 JSON 给出全部交叉分层、exact 与 tol_1e-10、纯工作簿得分及成对分子分母。deidentified_m1_48_slots.jsonl 仅保留去标识记录。离线审计 `python -B test_m1_difficulty_live.py --audit-only` 退出码 0，复核 86 份文件哈希与 45 个运行型号，峰值并发 9，未检出凭据、宿主路径或名单内公司真名。严格验收 `python -B test_m1_difficulty_live.py` 退出码 1，因缺交 5 槽和缺少 3 槽型号证据而未通过。详见 audit.json。",
    ]
    (M / "m1_difficulty_live_report.md").write_text("\n".join(s) + "\n")


if __name__ == "__main__":
    make()
