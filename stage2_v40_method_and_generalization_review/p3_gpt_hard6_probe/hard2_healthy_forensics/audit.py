import sys

sys.dont_write_bytecode = True
from pathlib import Path

D = Path(__file__).resolve().parent
P = D.parent / "hard2_paired_diagnosis"
sys.path.insert(0, str(P))
from pairlib import pairs, clear, book, sha, recalc, json, io, zipfile, et, re
from collections import defaultdict, Counter


def load(i, g):
    k = i + "_H"
    a = clear(g)
    b = (P / (k + "<WORKBOOK>")).read_bytes()
    z = json.loads((P / (k + ".score.json")).read_text())
    assert sha(a) == z["input_sha256"] and sha(b) == z["first_sha256"]
    return a, b, z, book(a), book(b)


import math, copy
from openpyxl.worksheet.cell_range import CellRange

rules = {
    "Ex 1 - LBO": """年份 P1 B17
并购倍数 C11 C60
入场业绩 C17 P17
计量单位 C19
退出倍数 Y18:AC18 C59
期初现金 X21
退出现金 AC21
期初投入 X23
收购注资 Y25:AC25
退出分成 W27:AC28
分期回报 W29:AC29 W32:AC44
敏感输入 B57:B65 C64:C65 U41 U43 C61:C62
敏感表一 AF17:AK22
敏感表二 AF26:AK31
敏感表三 AF35:AK40
敏感表四 AF44:AK49
滚存股权 F20 F32:F33
循环贷来源 F21:F22
股权购买 F25 C58
费用 F27 F35 E35
留存现金 F28 F36 E36
核对 E37:F39
报价 C32
股数 C33
净债引用 C35:C36
额度 C41 B45:C45
营运资本 P36:U37
基准利率 Q52:U52
税盾 Q56:U56
强制还本 Q57:U57
收购债务 Q59:U59
可用现金 Q60:U61 P89:U89
期初债务 Q63 Q73 Q83
循环贷限额 Q64:U64
未用费 Q68:U69
定贷下限 Q75:U75
实物付息债提前还款 Q84:U84
缺口 Q90:U90
覆盖率 Q95:U95""",
    "Ex 2 - Valuation Bridge": "期初股本 C3\n净债桥 C6",
    "Ex 3 - PF P&L": "年度 C1\n利润链接 C25:G25\n新增增长 I14 I20 I26\n复合增长 I13:I27",
    "Ex 4 - Organic Operating Model": "年度 C1\n历史收入 F14\n预测收入 G14:K14\n分部增速 D23:AF25\n成本链接 E27:F32",
    "Ex 5 - M&A": """年度 C2
批次标题 B36:B71 I36:I71 P36:P71 W36:W71
并购开关 B5:C5 C36:G40 C46:G50 C56:G60 C66:G70 C79:G79
收购数 C33:G33
批次合计 C42:AB42 C52:AB52 C62:AB62 C72:AB72
增速利润率 C43:AB43 C53:AB53 C63:AB63 C73:AB73
收购倍数 J75:X75
债务融资 C80:G80
股权融资 C81:AB81""",
    "Summary": "估值链接 H13\n情景展示 G18:H18",
    "Assumptions": """增长调整 D3:H3 D21:H21 K7:L8
异常项输入 K10:L16
费用均值 D15:H15
其他收益 D16:H16
年份 D11:H11 D20:H20 M28:Q28 M33:Q33
情景编号 L29:L36""",
    "Income Statement": """异常项 J29:N34
收入结构 K45:N49
情景选择 J52:N55
历史税率 D57:I57
预测税率 J57:N57""",
    "Balance Sheet": """现金下限 J14:N14
债务拆分 J31:N31 J39:N39
注资 J52:N52
留存收益 J53:N53
回购 J54
平衡容差 C61:N61
周转天数 D67:I67""",
    "Cash Flow Statement": """回购费用 B26:H26
优先股调整 B27:H27
存量债务 E28:H30
股本变动 D35:H35
融资小计 D37:H37""",
    "PP&E, Debt, NWC": """偿债条件 E31:H31 E40:H40 E49:H49
期初分类 C32 C41
期末计息 D34:H34 D43:H43 D52:H52
利差 D42 D51 J46:K48
营运资本 C84:M84""",
    "Line Item Metrics": "历史空值 C13:H13\n除零 C29:M29",
    "WACC": """税率 C21
期权 G36 G38
转股 G48 G54
单位 C49
权重 H57:H59
加权成本 C65 G65""",
    "DCF": """税率 C16:G16
敏感轴 N16 K19 K25:K29 L24:P24
估值矩阵 L17:P21
涨幅矩阵 L25:P29
少数权益 C29
稀释股数 C31
终值保护 G21 C24:C34""",
    "Sources & Uses": """少数权益 M9:N9 E13
稀释股数 E10
资金检查 M11:N11
税率 I15
融资费与杠杆 I14 E15:E16 E19:E21
交易费 D17:E17
资金平衡 D28:F32""",
    "LBO Analysis": """其他收益 E9:I11
经营利润 E18:I18
税率 E19
可偿债现金 E24:I24 E30:I30
优先债上限 E28:I28
最低偿债 E33:I33
追加出资 E36:I36 E38:I38
期初现金 E37
期初计息 E42:I42
优先权益 E48:I48
退出回报 B53:J57""",
    "Returns": """退出债务 K5
退出现金 K6:K7 J7
偿债口径 D6:H6
留存现金 D9:H9 D14:H14
回报倍数 C13""",
}


def groups(z, x, y):
    d = defaultdict(list)
    for s in x:
        m = {}
        for line in rules.get(s.title, "").splitlines():
            name, *rg = line.split()
            for area in rg:
                for rc in CellRange(area).cells:
                    m.setdefault(rc, name)
        for k in z["edits"]["content"]:
            if not k.startswith(s.title + "!"):
                continue
            c = s[k.split("!")[1]]
            v = y[s.title][c.coordinate]
            name = m.get((c.row, c.column), "说明")
            d[s.title, name].append(c.coordinate)
    return d


def vals(blob):
    return {
        s.title + "!" + c.coordinate: c.value
        for s in book(blob, True)
        for c in s._cells.values()
        if c.value is not None
    }


def delta(x, y):
    def same(a, b):
        return (
            math.isclose(a, b, rel_tol=1e-9, abs_tol=1e-9)
            if isinstance(a, (float, int)) and isinstance(b, (float, int))
            else a == b
        )

    return sorted(k for k in x.keys() | y.keys() if not same(x.get(k), y.get(k)))


def saved(x):
    images = [(im, im.ref.getvalue()) for s in x for im in s._images]
    o = io.BytesIO()
    x.save(o)
    for im, b in images:
        im.ref = io.BytesIO(b)
    return o.getvalue()


from concurrent.futures import ThreadPoolExecutor


def metrics(i):
    if i == "04_01":
        return {
            "LBO Analysis": [c + str(r) for r in [29, 34, 38, 48, 49] for c in "EFGHI"]
            + ["B57", "J57"],
            "Balance Sheet": [
                c + str(r) for c in "JKLMN" for r in [14, 27, 31, 39, 59, 61]
            ],
            "Returns": ["C12", "C13", "K6"],
            "DCF": ["C32"],
            "Sources & Uses": ["D32", "J32"],
        }
    return {
        "Ex 1 - LBO": [
            c + str(r)
            for c in ["X", "Y", "Z", "AA", "AB", "AC"]
            for r in [20, 21, 22, 26, 27, 28, 29]
        ]
        + ["F21", "F22", "F28", "F39", "U89"],
        "Ex 10 - Balance Sheet": ["C17", "C31", "D17", "D31"],
        "Ex 2 - Valuation Bridge": ["C8"],
    }


def run(i, g):
    a, b, z, x, y = load(i, g)
    groups0 = groups(z, x, y)

    def variant(s, cs):
        old = {c: x[s][c].value for c in cs}
        for c in cs:
            x[s][c].value = y[s][c].value
        out = saved(x)
        for c in cs:
            x[s][c].value = old[c]
        return out

    blobs = [g, a, saved(x), b] + [variant(s, cs) for (s, n), cs in groups0.items()]
    with ThreadPoolExecutor(4) as pool:
        outputs = sum(
            pool.map(recalc, [blobs[j : j + 10] for j in range(0, len(blobs), 10)]), []
        )
    base = vals(outputs[0])
    assert all(not delta(base, vals(o)) for o in outputs[1:3])
    full = vals(outputs[3])
    tot = delta(base, full)
    assert tot == z["value_differences_vs_gold"]

    def focus(v):
        return {
            s + "!" + c: v.get(s + "!" + c) for s, cs in metrics(i).items() for c in cs
        }

    def calc(v, keys):
        dif = delta(base, v)
        both = set(dif) & set(tot)
        num = [
            k
            for k in dif
            if all(type(t) in [int, float] for t in (base.get(k), v.get(k)))
        ]
        return dict(
            count=len(dif),
            numeric=len(num),
            direct=len(set(keys) & set(dif)),
            overlap=len(both),
            matched=len(both - set(delta(v, full))),
            ratio=len(dif) / len(tot),
            overlap_ratio=len(both) / len(tot),
            metrics=focus(v),
            changes={k: [base.get(k), v.get(k)] for k in dif},
        )

    res = dict(
        gold_sha=sha(g),
        input_sha=sha(a),
        first_sha=sha(b),
        sheets=len(x.sheetnames),
        control_diffs=[0, 0],
        gold=focus(base),
        full=calc(full, z["edits"]["content"]),
        clusters=[],
    )
    for j, ((s, n), cs) in enumerate(groups0.items()):
        keys = [s + "!" + c for c in cs]
        v = vals(outputs[4 + j])
        h = dict(
            id=i[:2] + "-" + str(j + 1).zfill(2),
            sheet=s,
            name=n,
            cells=cs,
            **calc(v, keys)
        )
        h["values"] = {k: [base.get(k), v.get(k), full.get(k)] for k in keys}
        res["clusters"].append(h)
        print(
            h["id"], s, n, len(cs), h["count"], h["numeric"], h["overlap"], flush=True
        )
    (D / (i + ".tmp")).write_text(json.dumps(res, ensure_ascii=False, default=str))


if __name__ == "__main__":
    for i, (_, _, g) in pairs().items():
        run(i, g)
