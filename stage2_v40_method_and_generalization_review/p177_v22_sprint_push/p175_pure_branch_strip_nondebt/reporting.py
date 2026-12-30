from candidates import CASES, RULES


def render(e):
    from build_p175 import TASK_HASH, VER

    lines = [
        "# P175 · STRICT_NATIVE_STEALTH_V4",
        "",
        "5 题，15 个公开实例，5 个私有压力实例。复用 153 份清单及 P173 漏斗中 407 个未选块。保留三道推荐题，新增餐饮与汽车两题。四题采用当期税基下限，一题采用现金分派双边界。所有 V0 全簿相同，所有 V1 仅一个非末期目标越界。",
        "",
        "## 原生结构与边界验收",
        "",
        "|题号|pure_branch_strip|defined_names_added|non_url_text_edits|if_stub_in_G|orphan_param|sibling_boundary_templates|cross_sheet_scenario_twins|唯一边界探针|",
        "|---|---:|---:|---:|---:|---:|---:|---:|---|",
    ]
    for t in CASES:
        a = e["tasks"][t]
        fields = [
            a[k]
            for k in "pure_branch_strip defined_names_added non_url_text_edits if_stub_in_G orphan_param sibling_boundary_templates cross_sheet_scenario_twins unique_boundary_probe_pass".split()
        ]
        assert fields == [1, 0, 0, 0, 0, 0, 0, 1]
        lines.append("|" + t + "|" + "|".join(map(str, fields[:-1])) + "|PASS|")
    lines += [
        "",
        "逐格从源式捕获未改动的分支，按原运算顺序保留括号。现金分派题沿 MIN 的首支再去掉 MAX。全簿展开范围引用并检查失去引用的参数。目标块上下各 15 行、左右各 3 列不允许相同边界算子或同业务条件模板。其他页全量扫描，比较引用归一后的公式形状及条件公式的行标签，排除缺值返回 NA 的取参式。B10_043、B7_024 用作必须检出孪生的反例。",
        "",
        "下表均为 F / G。合计按税费或分派的正向金额计算，负列支出先反号。合计由验收脚本按原有期间求和，不向工作簿添加汇总行。差异格按全簿 / 目标块计。",
    ]
    notes = {
        "B5_011": "仅第 7 个月出现负税，年末现金为正。V2 十个月负税，全年净税转负。压力版增加期初现金，避免把资金短缺与税款反号混在一起。",
        "B4_020": "V1 第一年出现小额税收流入。V2 前两年税款反号，十年净税支出和显性期现值仍为正。症状在第 13 行，不能解读成估值转负。原表扩展条件格式由 openpyxl 重存时同步丢弃。",
        "B5_027": "四版统一使用原有 TBA 标志设定第 5 至 22 年为活动偿付期，借款公式均不变。V1 仅 AA25 暂时透支，V2 多期透支，最深处为 AA25。两版到 AS25 都已恢复。V3 额外下调重车收费，出现净亏损，单独去掉利润下限也被检出。",
        "B9_011": "V1 租金冲击只导致开业年负税。V2 标准晚餐客流降至 36，前两年和四年合计税额转负，末年自由现金仍正。贷款页仅作为原模型的输入来源。",
        "B7_018": "V1 第一年亏损，五年合计税款及企业价值均正。V2 前三年及五年合计税款转负，企业价值仍正。保留原生 C40 文字线索，静态可解性较强。清理时移除 Summary 的一张嵌入图片。",
    }
    for t, (sh, r, obs, changes) in CASES.items():
        a = e["tasks"][t]
        title, rule, wrong, context = RULES[t]
        first = a["target_formulas"][a["target"][0]]
        total, secondary = context.split("、")
        if t == "B5_027":
            total = "累计分派"
        lines += [
            "",
            f"## {t} · {title}",
            "",
            f"{a['sheets']} 页，{a['formulas']} 个公式，目标为 `{sh}!{r}`。{rule}",
            "",
            f"首格 F 为 `{first['F']}`，G 为 `{first['G']}`。",
            "",
            f"|环境|{obs}|{total}|{secondary} {a['secondary']}|差异格|",
            "|---|---:|---:|---:|---:|",
        ]
        for v in VER:
            b = a["versions"][v]
            F, G = ([b[x]] + b["aggregate_and_secondary_" + x] for x in "FG")
            lines.append(
                "|"
                + v
                + "|"
                + "|".join(f"{u:,.3f} / {w:,.3f}" for u, w in zip(F, G))
                + f"|{b['grid_diffs']} / {b['target_diffs']}|"
            )
        p = a["versions"][VER[2]]["probe_grid_diffs"]
        alt = "仅按期初现金封顶" if t == "B5_027" else "把上一期亏损抵扣本期税基"
        lines += [
            "",
            notes[t],
            "",
            f"V2 反探针中，{wrong}与金标相差 {p['other']} 格，{alt}相差 {p['alternative']} 格。",
        ]
    lines += [
        "",
        "## 复算与适用范围",
        "",
        "唯一性指在原模型的当期计税、无额外退款或跨期抵扣、按政策尽额分派且不得透支的口径下，业务边界由原有现金桥或利润桥确定。仅汽车估值表明文限定正 EBIT。其他税表依赖原有科目和现金流方向，未明文穷举税制。反探针排除所列备选口径，不能证明任意公式或现实税务处理唯一。V1 可见单期异常，难度与模型成功率未经实测。",
        "",
        f"LibreOffice 7.3.7.2 两个独立配置进程各 {e['jobs_per_process']} 次，顺序 V3 → V2 → V1 → V0。工作表有效矩形逐格比较，绝对容差 1e-9，公式错误直接拒绝。原逻辑同输入重存与金标全簿相同。正探针为原式、重存、SUM 等价式。负探针为剥离式、只修末格、错误边界、跨期替代和三版特判，其中三版特判只在 V3 失败。改输入与硬编码由结构校验拒绝。F 另核验各期业务恒等式、原生检查与资产负债配平，公路模型沿用原表 0.01 的配平阈值。",
        "",
        "以本机源底稿和 P173 清单为只读依赖。运行 `python -B build_p175.py` 重建，或从任意目录以绝对路径运行 `python -B ARCHIVE/verify_p175.py` 只读复验。逐格公式、情景输入、全表摘要和探针计数见 evidence.json，文件摘要见 manifest.json。",
        "",
        f"只分发 frozen_inputs 对应目录内的 input.xlsx 和 TASK.md。中性提示 SHA-256 为 `{TASK_HASH}`。作者、外链、批注、公式缓存与泄题标记均经检查。privacy_hits=0，residual_processes=0，new_calls=0。",
        "",
    ]
    return "\n".join(lines).encode()
