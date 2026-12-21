from cfbench.audit34.common import *

N = D / "audit40_semi"


def write(name, data):
    with (N / name).open("x") as fp:
        json.dump(data, fp, ensure_ascii=False, indent=2)


def define():
    rows = []

    def add(f, kind, s, c, bad, plus, wrong, proof, reason):
        g = gold(f)
        b = book(g)
        k = s, c
        assert k != target(f)

        def parse(expr):
            return [[s, x] if "!" not in x else x.split("!") for x in expr.split(",")]

        rows.append(
            dict(
                family=f,
                kind=kind,
                target=k,
                original=b[k],
                injected=bad,
                correct_terms=parse(plus),
                wrong_terms=parse(wrong),
                basis=proof,
                motive=reason,
                change="仅调整副本目标公式，不修补基础数值或表头；控制臂保留原文件",
                human_review=False,
                source=sha(g),
            )
        )

    add(
        "dbg02",
        "period",
        "Ex 4 - Organic Operating Model",
        "D14",
        "=+SUM(C12:C13)",
        "D12,D13",
        "C12,C13",
        "B9 USD million；B12 Managed Services、B13 Others 合计 B14 Total Revenue，D9 2028A 对 C9 2027A，同一经营实体、相邻实绩年。",
        "横向复制保留了上一年度区域",
    )
    add(
        "fm12",
        "period",
        "P&L",
        "E9",
        "=SUM(D7:D8)",
        "E7,E8",
        "D7,D8",
        "B5 USD in Mn；E5 FY22 对 D5 FY21，同表同层级非 E 年列；B7 经营收入与 B8 其他收入合成 B9。",
        "相邻年度列对齐错误",
    )
    add(
        "fm01",
        "entity",
        "Balance Sheet - Segment 2",
        "F9",
        "=SUM('Balance Sheet - Segment 3'!F6:F9)",
        "F5,F6,F7,F8",
        ",".join("Balance Sheet - Segment 3!F" + str(i) for i in range(6, 10)),
        "两张分部资产负债表 F3、F4 均为 2056-03-31 A，单位均引用分部1 B3 USD Mn；各由固定资产、非流动投资、长期预付款及递延税项构成。",
        "相邻分部标题相似，第二个分部有额外标题行，引用另一分部的同类四项",
    )
    add(
        "fm15",
        "entity",
        "Work Sheet",
        "Y15",
        "=Y83",
        "Y66",
        "Y83",
        "Y1 3QFY24；A15 与 A54 同为 State 1，A16 与 A71 同为 State 2。A66 与 A83 都是 Total Revenue (Mn)，同表同季度同角色。",
        "相邻地区区块相距 17 行，取错等位收入",
    )
    add(
        "dbg11",
        "metric",
        "WACC",
        "G14",
        "='Exhibit 6'!D23",
        "Exhibit 6!D22",
        "Exhibit 6!D23",
        "F14 EBITDAX；G6 对 Exhibit 6 D5 同主体，A1 标 2018-12-31、美元百万，B22 EBITDAX 与 B23 EBITDA。",
        "相邻盈利行仅差末尾 X；按实体标题和指标标题交叉定位，不能从近似数值猜测",
    )
    add(
        "fm02",
        "metric",
        "IS,BS,CF",
        "E27",
        "=SUM(E25,E28)",
        "E25,E26",
        "E25,E28",
        "B17:E17 2026A、B18 million；按 B25 EBITDA 加 B26 已带负号折旧摊销得 B27 EBIT；B28 为同期间负财务费用。",
        "同列的负费用行紧邻小计，误将融资费用当成折旧摊销",
    )
    return rows


if __name__ == "__main__":
    pre = read(N / "preflight.json")
    assert len(pre) == 6 and all(
        not any(x[k] for k in ["markers", "parts", "formula_caches"])
        for x in pre.values()
    )
    assert "4 passed" in (N / "pretest.log").read_text()
    assert (
        sha(P(__file__).with_name("protocol.md"))
        == (N / "protocol.sha256").read_text().split()[0]
    )
    write("private/selection.json", define())
    write("selection_hash.json", sha(N / "private/selection.json"))
