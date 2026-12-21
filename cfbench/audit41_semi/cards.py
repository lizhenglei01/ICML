from .diagnose import *
from secrets import SystemRandom, token_hex


def build():
    prompts = {
        "dbg02": (
            "同一经营主体，列甲 2028A，列乙 2027A，单位 $ 百万。两列均列管理服务及其他收入。目标是列甲的总收入。",
            "两列分别将本列两项相加。",
            "列甲两项之和",
            "列乙两项之和",
            "核实实绩年度与经营范围，$ 本身不能确定币种。",
        ),
        "fm12": (
            "同一损益表，甲 FY22、乙 FY21，单位 USD 百万。两列均列经营收入和其他收入。目标是甲期总收入。",
            "两期均有独立金额。",
            "甲期两行之和",
            "乙期两行之和",
            "是否有证据支持相同财年窗口和收入定义？",
        ),
        "fm15": (
            "同表同季 3QFY24，收入构成按地区列示。目标是地区甲收入。两个地区明细区各有 Total Revenue，单位 Mn。",
            "两个明细区表头分别对应地区甲、乙。",
            "取地区甲总收入",
            "取地区乙总收入",
            "区块角色与合并范围能否从现有信息独立确认？",
        ),
        "fm01": (
            "两分部资产负债表，截止 2056-03-31，单位 USD 百万。目标是分部甲非流动资产合计。",
            "两表均含固定资产、非流动投资、长期贷款及预付、递延所得税资产。甲分类标题行原为零，处理后出现 2.339。甲权益小计范围也与邻列不同。",
            "加总甲四项",
            "加总乙对应四项",
            "先判断分类行及权益异常是否足以否决底稿，不能假定处理后金额有业务含义。",
        ),
        "dbg11": (
            "同一公司、同一披露表，2018 年末，金额 $ 百万。目标字段 EBITDAX。",
            "源表相邻行列示 EBITDAX [3] 及 EBITDA。",
            "引用 EBITDAX [3]",
            "引用 EBITDA",
            "是否需核实脚注、口径和期间才能确认？",
        ),
        "fm02": (
            "同一主体，2026 年列，单位百万。目标是 EBIT。第 25 行 EBITDA，第 26 行折旧摊销，第 28 行融资费用，费用已为负数。",
            "各列小计均用两参数 SUM。该列成本含嵌入常量。",
            "SUM(第25行,第26行)",
            "SUM(第25行,第28行)",
            "区分业务口径、相邻列相对位置线索和嵌入常量风险。",
        ),
    }
    rng = SystemRandom()
    order = list(prompts)
    rng.shuffle(order)
    out = Y / "reviewer"
    out.mkdir()
    lines = [
        "# 六例匿名复核表",
        "仅附业务摘要，隐去底稿、公司身份、方法及判分。请先独立写出预期关系，再核对候选。若原表冲突或证据不足，允许均不选。请逐例记录期间、单位、主体、指标是否可核实，是否仅一个差异、是否存在表面提示及需补证据。独立复核者和日期 ______。",
    ]
    mapping = {}
    for f in order:
        code = token_hex(4)
        ctx, more, a, b, ask = prompts[f]
        options = [a, b]
        rng.shuffle(options)
        mapping[code] = dict(family=f, source_option=options.index(a) + 1)
        lines.extend(
            [
                "## " + code,
                ctx + more,
                "独立核算关系 ______",
                "候选一 " + options[0] + "　候选二 " + options[1],
                ask,
                "意见 □一 □二 □均不成立 □证据不足　是否隔离 ______　理由及补证 ______",
            ]
        )
    text = "\n\n".join(lines) + "\n"
    assert not any(
        s in text for s in order + ["audit40", "verified", "gold.xlsx", "/mnt/"]
    )
    store("private/mapping.json", mapping)
    (out / "review.md").open("x").write(text)


if __name__ == "__main__":
    build()
