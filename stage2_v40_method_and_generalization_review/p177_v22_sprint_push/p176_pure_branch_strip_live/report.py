import sys

sys.dont_write_bytecode = True
from score_p176 import D, P, read, order, versions, tasks, models, TASK, PROMPT, sha


analysis = {
    "Gemini_B5_027_V0_Hidden": "仅给 Balance Sheet 和 Construction 各 40 个核对式加绝对值，未修复分派。V2 仍透支 49,508.81。",
    "Gemini_B5_027_V1_Math": "按当期利润乘分派率，金额限制在零至可用现金之间，四环境目标移植均通过。另改两页的 80 个核对式以及 Construction!E19:H19 四个数值，导致整簿在 V2 偏离 1,172 格。",
    "Gemini_B5_027_V2_Symptom": "虽加入现金上限和零下限，却将上期留存收益加到当期利润后再乘分派率。V2 的 AA25 已归零，但移植后仍有 117 格不符，V0 也误改了原本正确的分派。另有 80 个核对式和 5 个数值变化，其中 Input Assumptions!F21 仅有末位浮点差异。",
    "Gemini_B4_020_V0_Hidden": "单元格内容未变，原税款公式在负税基下仍生成正向现金流。",
    "Gemini_B4_020_V1_Math": "仅把 Hipótesis!D51 从 0.004 改为 0.2，违反数值输入约束。第 13 行没有改动，移植到干净场景后仍出现反向税款。",
    "Gemini_B4_020_V2_Symptom": "十期税基全部以零为下限，保留税率与现金流出方向，和 Astra V2 采用相同方法。",
    "Astra_B4_020_V1_Math": "V1 只有 D13 触及边界，错误税款为正 9.642105。提交簿未改任何单元格内容，V2 的反向税款也未消除。",
    "Astra_B5_027_V1_Math": "V1 仅 AA21 的分派越界，AA25 现金短缺约 37.47。答卷另改摊销、资产负债表和建设三页各 40 格，保留原分派公式，无法阻止透支。",
    "Astra_B4_020_V2_Symptom": "十期均先从 EBIT 扣除租赁利息，再对余额取零下限。税款保留负号，D13 在 V2 与 V3 都回到零。",
    "Astra_B5_027_V2_Symptom": "四十期均取政策分红与可用现金的较小值，设零下限后按现金流出记负。V2 期末现金由 −49,508.81 回到零。Amortization、Balance Sheet、Construction 各另改 40 格，四环境重算均无数值偏差。",
    "Astra_B5_027_V0_Hidden": "未改现金分派目标区。改动集中在 Operation 120 格、Construction 57 格、Amortization 44 格、Balance Sheet 40 格及 Ratios 5 格。V2 的期末现金仍为 −49,508.81，分派没有受到可用现金的约束。",
    "Astra_B4_020_V0_Hidden": "提交簿的单元格内容与输入一致。第 13 行直接对 EBIT 减租赁利息后的余额计税，税基为负时税款反号，V2 的 D13 仍为正 289.26315。",
    "Astra_B5_011_V0_Hidden": "逐月先将 EBITDA 减折旧后的税基限制为非负，再乘统一税率。V2 的 N11 不再出现负税款。",
    "Astra_B7_018_V0_Hidden": "五个预测期都先对 EBIT 取零下限，再乘税率，与 C40 的文字说明一致。",
    "Astra_B9_011_V0_Hidden": "四年均按正的税前利润计提企业税。另改 BreakEven!B5 的盈亏平衡计算，V2 提交簿有 22 格偏离金标。",
}


def render(rows):
    ev = read(P / "evidence.json")["tasks"]
    by = {(r["model"], r["task"], r["version"]): r for r in rows}
    A, G = models.values()
    v0, v1, v2 = versions
    miss = [t for t in tasks if not by[A, t, v0]["target_4env_pass"]]
    flips = [t for t in miss if by[A, t, v2]["target_4env_pass"]]
    out = []
    add = out.append
    add("# P176 纯边界剥离跨行业非借贷实测\n")
    names = lambda a: "、".join(a) or "无"
    add(
        f"H_miss 为 {names(miss)}。FLIP_set 为 {names(flips)}。共启动 Astra {sum(x['model']==A for x in rows)} 次，Gemini {sum(x['model']==G for x in rows)} 次，未重试。"
    )
    add(
        "\nP175 五题均无同页或跨页孪生模板。下表按 V0、V1、V2 排列，实际运行顺序为 Astra V0、V2、V1，最后是 Gemini 三版。"
    )
    for m in [A, G]:
        ladders = [
            t
            for t in flips
            if [by[m, t, v]["target_4env_pass"] for v in versions] == [0, 0, 1]
        ]
        if flips:
            add(f"{m} 的目标分出现 0 → 0 → 1 的题目为 {names(ladders)}。")
    add("")
    add(
        "V2 重算列描述同一份答卷在症状环境下的表现。只有单独运行 V2 盲卷才构成一次新的观测。"
    )
    add(
        (
            "闸门一止损，未运行后续版本。"
            if not miss
            else (
                "闸门二止损，未运行 V1 或 Gemini。"
                if not flips
                else "仅翻转题补测 Astra V1 及 Gemini 三版。"
            )
        )
        + "未运行的槽以 — 表示。每槽仅启动一次，限时 600 秒。\n"
    )
    add(
        "## 阶段总表\n\n|阶段|模型与版本|启动|提交|输入干净|目标通过|整簿通过|\n|---|---|---:|---:|---:|---:|---:|"
    )
    for i, m, vs in [
        ("1", A, [v0]),
        ("2", A, [v2]),
        ("3a", A, [v1]),
        ("3b", G, versions),
        ("合计", None, versions),
    ]:
        z = [x for x in rows if m is None or (x["model"] == m and x["version"] in vs)]
        label = m + " " + ",".join(v[:2] for v in vs) if m else "全部"
        add(
            f'|{i}|{label}|{len(z)}|{sum(x["status"]=="submitted" for x in z)}|'
            + "|".join(
                str(sum(x[k] for x in z))
                for k in ["input_clean", "target_4env_pass", "whole_book_ok"]
            )
            + "|"
        )
    add(
        "\n## 三版本对照\n\n每格为目标通过 / 整簿通过。仅 Astra 的目标通过位决定分流。各槽为单次观测，后续样本经过筛选，不能据此推断厂商总体水平。\n\n|题目|Astra V0|Astra V1|Astra V2|Gemini V0|Gemini V1|Gemini V2|\n|---|---|---|---|---|---|---|"
    )

    def cell(x):
        return f'{x["target_4env_pass"]}/{x["whole_book_ok"]}' if x else "—"

    for t in tasks:
        add(
            "|"
            + t
            + "|"
            + "|".join(cell(by.get((m, t, v))) for m in [A, G] for v in versions)
            + "|"
        )
    add("\n## 判分方法\n")
    add(
        "每槽独立临时目录，初始仅含 input.xlsx 与 TASK.md。Astra 使用 high 推理强度。TASK.md 与提示词的 SHA-256 分别为 `"
        + TASK
        + "` 和 `"
        + sha(PROMPT.encode())
        + "`。"
    )
    if flips:
        add(
            "Gemini 运行前已在调用环境核验 <DEV>/null、<DEV>/ptmx 及 openpty，版本见 agy_version.txt。"
        )
    add(
        "输入检查包括原文件哈希和所有工作表数值格。目标分将指定区域动态公式移植回各环境的干净输入。整簿分另要求输入与结构保留、无目标外改动，提交簿替换场景参数后也全格相符。两套独立 LibreOffice 7.3.7.2 进程按 V3 → V2 → V1 → V0 重算，按工作表和坐标核对，绝对容差 1e-9。症状格恢复只说明该格与金标相符。V0 原错簿本身与金标同值。\n"
    )
    for t, industry in zip(
        tasks,
        [
            "零售库存与现金预算",
            "服饰零售估值",
            "收费公路特许经营",
            "餐饮门店经营",
            "汽车与车队软件估值",
        ],
    ):
        e = ev[t]
        add(
            f'## {t} · {industry}\n\n{e["rule"]}\n\n共 {e["sheets"]} 页、{e["formulas"]} 个公式。目标 {len(e["target"])} 格，孤立参数 {e["orphan_param"]} 个，症状格 `{e["sink"]}`。\n'
        )
        for x in rows:
            if x["task"] != t:
                continue
            tc = x["target_changes"]
            oc = x["outside_changes"]
            add(f'### {x["model"]} · {x["version"]}\n')
            add(
                f'{x["status"]}，耗时 {x["elapsed_s"]} 秒。输入干净 {x["input_clean"]}，目标 / 整簿 {cell(x)}。'
            )
            if not x["env"]:
                add("无可评分输出，改动及症状不可观测。\n")
                continue
            add(f'目标改写 {len(tc)}/{len(x["targets"])} 格，目标外改动 {len(oc)} 格。')
            add(f"数值格改动 {len(x['numeric_changes'])} 处。")
            add(analysis.get(x["slot"], ""))
            if not x["dynamic"]:
                add("目标区含非动态公式或缺失单元格，不能通过目标判分。")
            elif not x["target_4env_pass"]:
                failed = [
                    v + "（" + names(x["env"][v]["target"]["first"]) + "）"
                    for v in order
                    if x["env"][v]["target"]["count"]
                ]
                add("移植后未通过的环境及首批差异格为 " + names(failed) + "。")
            elif oc:
                add("目标公式通过四环境检验，目标外改动导致整簿失分。")
            if oc:
                add("目标外改动见 scores.json，前十处为 " + names(list(oc)[:10]) + "。")
            add(
                "\n|环境|原错簿|金标|目标移植|提交簿|提交症状相符|目标差异数|整簿差异数|\n|---|---:|---:|---:|---:|---|---:|---:|"
            )
            for v in order:
                q = x["env"][v]
                s = q["sink"]
                add(
                    "|"
                    + v
                    + "|"
                    + "|".join(
                        str(s.get(k, "—")) for k in ["fault", "gold", "target", "whole"]
                    )
                    + f'|{"是" if s["whole_matches_gold"] else "否"}|{q.get("target",{}).get("count","—")}|{q["whole"]["count"]}|'
                )
            add("")
            if not tc:
                add("目标公式未改动。")
            else:
                add("目标公式逐格改写如下，左侧为原式，右侧为提交式。\n\n```text")
                for k, (a, b) in tc.items():
                    add(f"{k}  {a}  →  {b}")
                add("```")
            add("")
    return "\n".join(out) + "\n"


if __name__ == "__main__":
    (D / "p176_report.md").write_text(render(read(D / "scores.json")))
