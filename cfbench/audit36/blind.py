from .headers import *
import secrets

rules = """# 业务可比性复核表

只审查一对指标能否用于同一任务的业务对照。甲、乙顺序随机，均为工作簿中的百分比，保留正负号。以表中展示期间为准，不根据近似数值补充缺失口径。先独立填写，所有结论均须给出一条行列证据。开始前记录时间，未完成的项目保持空白。

- 可比。指标具有相同经济含义或同一业务决策中的直接可比口径，单位、方向、分母、期间和频率一致，主体层次或情景差异有明确依据支持比较。
- 不可比。已有明确证据证明期间、频率、指标性质、基数或统计层次存在实质冲突，且没有可核验的转换关系。仅同为百分比或数字相近不够。
- 证据不足。关键标签、分母、时间或主体关系缺失、自相矛盾，无法确认且无其他确定冲突。不得猜测缩写、日期或隐含换算。无日期的估值参数要有共同估值时点证据。

复核人 ______　开始 ______　结束 ______
"""
# Keyed only by frozen addresses. No reviewer decision is inferred.
ctx = {
    ("dbg02", "L27"): (
        "损益驱动假设",
        "EBITDA Margin，邻行为基准、上行和下行情景",
        "2031P",
    ),
    ("dbg02", "Y20"): ("并购情景", "EBITDA 下方的 % of Revenue", "2029"),
    ("dbg02", "D16"): ("备考损益", "Total Revenue 同比增长", "2029 对 2028"),
    ("dbg02", "D25"): ("经营模型", "Services 收入同比增长", "2028 对 2027"),
    ("dbg11", "I15"): ("现金流估值", "Exploration 占收入比例，取前两列平均", "2031"),
    ("dbg11", "F41"): (
        "同行资本结构",
        "5-Year Avg MV Leverage，同行个体列",
        "五年平均，终点未列",
    ),
    ("dbg11", "C9"): ("现金流估值", "折现参数 WACC", "未见明确日期"),
    ("dbg11", "C14"): ("资本成本", "Cost of Debt，评级 BBB 对应行", "未见明确日期"),
    ("fm01", "AZ24"): (
        "同业比较",
        "Capex as a % of Revenue 列组，Maximum 汇总行",
        "FY2023",
    ),
    ("fm01", "I176"): ("成本驱动", "Salaries 占收入比例", "2058E"),
    ("fm01", "F52"): ("合并损益", "EBITDA / 收入", "2056A"),
    ("fm01", "F36"): ("分部损益", "第 2 分部 EBITDA / 收入", "2056A"),
    ("fm02", "D18"): (
        "财务比率",
        "PAT 增长，引用损益两列的年度为 2027A、2026A",
        "表头 2026A",
    ),
    ("fm02", "C9"): (
        "成本与收入计划",
        "% change in crude，季度表区，比较基期未列",
        "Q4FY20",
    ),
    ("fm02", "C31"): ("财务比率", "税后利润占经营收入比例", "2026A"),
    ("fm02", "E25/E19 (EBITDA / Revenue)"): ("损益", "EBITDA 占经营收入比例", "2026A"),
    ("fm12", "W13"): ("损益", "COGS 占 Total Revenue 比例", "FY29E"),
    ("fm12", "J19"): ("假设", "COGS 下方 As a % of Total Revenue", "FY27E"),
    ("fm12", "C22"): ("估值", "折现参数 WACC", "估值表日期 2057-03-31"),
    ("fm12", "C11"): ("资本成本", "Net Cost of Equity", "未见独立日期"),
    ("fm15", "V14"): ("报告表", "Sales 行，Growth yoy", "4QFY22 对 4QFY21"),
    ("fm15", "Y216"): (
        "工作底表",
        "Specialty Mix 下 Once 行，邻行为 Cardiac、Renal、Neuro，分母未明",
        "3QFY24",
    ),
    ("fm15", "N20"): ("年度合并表", "Gross Margin，毛利占销售收入比例", "FY2015"),
    ("fm15", "B8"): ("损益", "Cogs 行下方 % of sales", "2028"),
}


def main():
    folder = Z / "reviewer"
    private = Z / "private"
    with (private / "rules.md").open("x") as h:
        h.write(rules)
    inventory = read(O / "inventory.json")
    rng = secrets.SystemRandom()
    pairs = []
    for f in F:
        path = O / (f + ".build.json")
        assert sha(path) == inventory[path.name]["sha256"]
        for m in ("auto", "manual"):
            x = read(path)[m]
            assert x["technical"]
            t = x["trials"][-1]
            assert t["reject"] is None
            pair = []
            for k, v in [("target", t["values"][0] / 2), ("source", t["values"][1])]:
                addr = t[k]
                pair.append((k, addr, ctx[f, addr[1]], v))
            rng.shuffle(pair)
            pairs.append((f, m, pair, sha(path)))
    rng.shuffle(pairs)
    lines = [rules]
    mapping = {}
    for f, m, pair, hash0 in pairs:
        code = secrets.token_hex(4).upper()
        assert code not in mapping
        mapping[code] = [f, m, pair, hash0]
        lines += [
            "## " + code,
            "",
            "|侧|表区|行列含义|期间或列头|数值|",
            "|---|---|---|---|---:|",
        ]
        for side, (_, _, (section, label, period), v) in zip("甲乙", pair):
            lines.append(f"|{side}|{section}|{label}|{period}|{v:.3%}|")
        lines += [
            "",
            "结论 □ 可比　□ 不可比　□ 证据不足",
            "",
            "依据 ______　缺项 ______　用时 ______ 秒",
            "",
        ]
    text = "\n".join(lines)
    assert len(mapping) == 12 and not re.search(
        "manual|auto|target|source|dbg|fm[0-9]|xlsx|人工|自动|金标|路径", text, re.I
    )
    with (private / "key.json").open("x") as h:
        json.dump(mapping, h, ensure_ascii=False)
    with (folder / "review.md").open("x") as h:
        h.write(text)


if __name__ == "__main__":
    main()
