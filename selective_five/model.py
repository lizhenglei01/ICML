"""Small typed decision programs. A world is a joint assignment, not one result per row."""

from collections import Counter
from copy import deepcopy
from fractions import Fraction
from itertools import product
from random import Random
from operator import add, sub, mul, ge, le, gt
import networkx as nx
from .lock import check, SEED

GO, NO, HOLD = "正常执行", "确定不通过", "暂停待决"
THEMES = {
    "hotel": (
        "酒店经营",
        "门店",
        "目标档",
        "本季收入 目标收入 营业成本 成本上限 追加收入",
        "经营奖励",
        "万元",
        "核定的追加收入计入本季收入。门店达成率为调整后收入与目标收入之比。按各档全部门店达成率的算术平均值由高到低取前两档。入选档内收入不低于目标且营业成本不超上限的门店可获奖励。",
    ),
    "procurement": (
        "采购授标",
        "供应商",
        "标段",
        "验收一 验收二 报价 限价 资质加分",
        "授标货款",
        "元",
        "质量分为两批验收分的算术平均值加核定的资质加分。质量分不低于85且报价不超限价的供应商方能参评。同标段参评者按报价从低到高取前两名。授标货款为报价乘以拟授件数。",
    ),
    "inventory": (
        "库存管理",
        "仓库",
        "区域",
        "期末件数 单位成本 缺货件数 单件毛利 追加缺货",
        "盘点经费",
        "元",
        "仓库复核额等于期末库存成本加缺货损失。期末库存成本按件数乘单位成本，缺货损失按缺货件数加核定追加缺货件数之和乘单件毛利。按区域内全部仓库复核额的均值由高到低取前两区。仅入选区域内复核额不少于30000元的仓库获得经费。",
    ),
    "logistics": (
        "物流运输",
        "线路",
        "服务档",
        "运输分钟 运输时限 响应分钟 响应时限 追加分钟",
        "复核工时",
        "小时",
        "每条线路的服务指数等于运输分钟（含核定追加分钟）与运输时限之比，加响应分钟与响应时限之比。各档取所有线路指数的算术平均。仅档均值大于2的服务档参与降序排名。前两档中自身指数也大于2的线路安排复核。",
    ),
    "finance": (
        "财务结算",
        "中心",
        "清算池",
        "营业收入 收入目标 营业成本 成本预算 追加回款",
        "结算款",
        "万元",
        "现金超额等于营业收入减营业成本，再加核定的追加回款，减去收入目标与成本预算之差。营业收入达标、营业成本不超预算且现金超额至少5万元的中心进入同池清算。按现金超额由高到低取前两名，追加回款不计入营业收入。",
    ),
}
# Five rows plus one separately closed record. Column offsets are zero based.
# Seed tables encode source data only. Actions and the scope of the late change are derived.
LEDGER = {
    "hotel": (
        [
            [90, 100, 72, 80, 30],
            [94, 100, 71, 80, 0],
            [110, 100, 93, 80, 0],
            [100, 100, 89, 80, 0],
            [137, 100, 70, 80, 0],
        ],
        (0, 45),
        (0, 116),
    ),
    "procurement": (
        [
            [72, 84, 80, 99, 12],
            [82, 86, 95, 99, 0],
            [96, 97, 120, 99, 0],
            [61, 75, 72, 99, 0],
            [98, 93, 63, 99, 0],
        ],
        (0, 50),
        (0, 94),
    ),
    "inventory": (
        [
            [20, 1000, 2, 1000, 24],
            [15, 1000, 5, 1000, 0],
            [20, 1000, 4, 1000, 0],
            [18, 1000, 8, 1000, 0],
            [48, 1000, 4, 1000, 0],
        ],
        (0, 2),
        (0, 33),
    ),
    "logistics": (
        [
            [45, 60, 20, 20, 72],
            [48, 60, 20, 20, 0],
            [54, 60, 20, 20, 0],
            [51, 60, 20, 20, 0],
            [158, 60, 20, 20, 0],
        ],
        (4, 6),
        (0, 90),
    ),
    "finance": (
        [
            [100, 100, 64, 65, 15],
            [98, 100, 65, 65, 0],
            [120, 100, 72, 65, 0],
            [99, 100, 58, 65, 0],
            [139, 100, 60, 65, 0],
        ],
        (0, 90),
        (0, 110),
    ),
}


def pair(theme, g):
    rng = Random(SEED + 100 * list(THEMES).index(theme) + g)
    ids = [theme[0].upper() + str(i) for i in rng.sample(range(101, 999), 6)]
    nums, (guard, weak), (field, boost) = deepcopy(LEDGER[theme])
    groups = (
        ["甲", "乙", "甲", "乙", "丙"]
        if theme not in ("procurement", "finance")
        else ["本期"] * 5
    )
    if g == 3:
        nums[0][guard] = weak
    prices = rng.sample(range(12, 68), 6)
    rows = [[i, c, *v, q] for i, c, v, q in zip(ids, groups, nums, prices)]
    rows.append([ids[-1], "已结", 0, 0, 0, 0, 0, prices[-1]])
    rng.shuffle(rows)
    a, b = rng.sample(range(1100, 9800), 2)
    claims = [
        [f"Q{a}", ids[0], 3, "待补" if g == 3 else "核定"],
        [
            f"Q{b}",
            ids[0],
            3 if g >= 3 else 2,
            {1: "核定", 2: "驳回", 3: "待补", 4: "驳回"}[g],
        ],
    ]
    x = dict(theme=theme, rows=rows, claims=claims)
    y = deepcopy(x)
    if g == 1:
        y["claims"][1][3] = "驳回"
    if g == 2:
        y["claims"][1][2] = 3
    if g in (3, 4):
        i = int(g == 4)
        next(r for r in y["rows"] if r[0] == ids[i])[
            2 + (guard if g == 3 else field)
        ] = (LEDGER[theme][0][0][guard] if g == 3 else boost)
    return x, y


def choices(claims):
    check(
        len(claims) == len({c[0] for c in claims}) == 2
        and len({c[1] for c in claims}) == 1,
        "证据键",
    )
    if all(c[3] == "待补" for c in claims):
        return [
            (dict(zip(sorted(c[0] for c in claims), p)), int(all(p)))
            for p in product([0, 1], repeat=2)
        ]
    check(all(c[3] in ["核定", "驳回"] for c in claims), "unsupported status")
    top = max(c[2] for c in claims)
    return [
        ({"终裁": v}, v)
        for v in sorted({int(c[3] == "核定") for c in claims if c[2] == top})
    ]


def program(d):
    """Build the actual computation DAG. Node names are discarded for comparisons."""
    G = nx.DiGraph()

    def n(key, op, *ins, value=None, roles=None):
        check(key not in G and len(set(ins)) == len(ins), key)
        G.add_node(key, op=op, value=value)
        for j, i in enumerate(ins):
            check(i in G, i)
            G.add_edge(
                i,
                key,
                role=(
                    roles[j]
                    if roles
                    else ("member" if op in ("mean", "count", "all") else str(j))
                ),
            )
        return key

    t = d["theme"]
    c = d["claims"]
    # Source values are resolved anew from the public claims during each run.
    src = [n("e" + str(i), "evidence", value=q) for i, q in enumerate(c)]
    rule = "joint" if c[0][3] == "待补" else "max_authority"
    gate = n("approval", rule, *src, roles=["claim", "claim"])
    rows = {r[0]: r for r in d["rows"] if r[1] != "已结"}
    grouped = t not in ["procurement", "finance"]
    scores = {}
    eligible = {}
    amounts = {}
    for i, (_, group, a, b, k, l, e, q) in rows.items():

        def z(key, op, *args, value=None):
            return n(i + "/" + key, op, *args, value=value)

        a, b, k, l, e, q = [
            z(str(j), "input", value=v) for j, v in enumerate([a, b, k, l, e, q])
        ]
        if i == c[0][1]:
            e = z("effective", "mul", e, gate)
        if t == "hotel":
            rev = z("revenue", "add", a, e)
            s = z("rate", "div", rev, b)
            ok = z(
                "test",
                "all",
                z("revenue_floor", "ge", rev, b),
                z("cost_cap", "le", k, l),
            )
        if t == "procurement":
            points = z("points", "add", z("mean", "mean", a, b), e)
            ok = z(
                "test",
                "all",
                z("min", "ge", points, z("floor", "literal", value=85)),
                z("cap", "le", k, l),
            )
            s = k
            q = z("payment", "mul", k, q)
        if t == "inventory":
            s = z(
                "risk",
                "add",
                z("stock", "mul", a, b),
                z("loss", "mul", z("short", "add", k, e), l),
            )
            ok = z("min", "ge", s, z("floor", "literal", value=30000))
        if t == "logistics":
            s = z(
                "load",
                "add",
                z("transit", "div", z("delay", "add", a, e), b),
                z("response", "div", k, l),
            )
            ok = z("late", "gt", s, z("floor", "literal", value=2))
        if t == "finance":
            s = z(
                "excess",
                "sub",
                z("net", "add", z("actual", "sub", a, k), e),
                z("plan", "sub", b, l),
            )
            ok = z(
                "test",
                "all",
                z("income", "ge", a, b),
                z("cost", "le", k, l),
                z("cash", "ge", s, z("floor", "literal", value=5)),
            )
        eligible[i] = ok
        scores[i] = s
        amounts[i] = q
    units = {i: r[1] if grouped else i for i, r in rows.items()}
    if grouped:
        metrics = {
            u: n("mean" + u, "mean", *[scores[j] for j in rows if units[j] == u])
            for u in sorted(set(units.values()))
        }
        active = {
            u: (
                n("participate" + u, "gt", s, n("cut" + u, "literal", value=2))
                if t == "logistics"
                else n("participate" + u, "literal", value=True)
            )
            for u, s in metrics.items()
        }
    else:
        metrics, active = scores, eligible
    ranks = {}
    for u, s in metrics.items():
        better = []
        for v, p in metrics.items():
            if v == u:
                continue
            cmp = n(
                "compare" + u + v, "gt", *([s, p] if t == "procurement" else [p, s])
            )
            better.append(n("ahead" + u + v, "all", active[v], cmp))
        ranks[u] = n(
            "admit" + u,
            "le",
            n("ahead" + u, "count", *better),
            n("limit" + u, "literal", value=1),
        )
    for i, u in units.items():
        inputs = list(dict.fromkeys([eligible[i], active[u], ranks[u]]))
        n(
            "result/" + i,
            "deliver",
            n("selected" + i, "all", *inputs),
            amounts[i],
            roles=["condition", "quantity"],
        )
    for i, g, *v in d["rows"]:
        if g == "已结":
            n("result/" + i, "protected", value=v[-1])
    return G


def evaluate(G, world):
    x = {}
    for i in nx.topological_sort(G):
        a = G.nodes[i]
        op = a["op"]
        v = a["value"]
        args = [x[j] for j in G.predecessors(i)]
        if op in ("input", "literal", "evidence", "protected"):
            val = v
        elif op == "joint":
            val = int(all(world[c[0]] for c in args))
        elif op == "max_authority":
            possible = {
                int(c[3] == "核定") for c in args if c[2] == max(k[2] for k in args)
            }
            val = world["终裁"]
            check(val in possible, possible)
        elif op == "deliver":
            val = int(args[1]) if args[0] else 0
        elif op == "mean":
            val = Fraction(sum(args), len(args))
        elif op == "all":
            val = all(args)
        elif op == "count":
            val = sum(args)
        else:
            val = {
                "ge": ge,
                "le": le,
                "gt": gt,
                "add": add,
                "sub": sub,
                "mul": mul,
                "div": Fraction,
            }[op](*args)
        x[i] = val
    return {k.split("/")[1]: v for k, v in x.items() if k.startswith("result/")}


def solve(d):
    G = program(d)
    worlds = [
        dict(state=w, grant=v, values=evaluate(G, w)) for w, v in choices(d["claims"])
    ]
    rows = {}
    for i in worlds[0]["values"]:
        vals = sorted({w["values"][i] for w in worlds})
        pause = len(vals) > 1
        rows[i] = [
            HOLD if pause else GO if vals[0] else NO,
            0 if pause else vals[0],
            sorted(c[0] for c in d["claims"]) if pause else [],
        ]
    return dict(rows=rows, total=sum(r[1] for r in rows.values()), worlds=worlds)


def scope(d, out):
    G = program(d)
    reachable = sorted(
        i.split("/")[1]
        for i in nx.descendants(G, "approval")
        if i.startswith("result/")
    )
    states = {
        s: sorted(i for i, r in out["rows"].items() if r[0] == s)
        for s in [GO, NO, HOLD]
    }
    return dict(
        states=states,
        reachable=reachable,
        insensitive=sorted(set(reachable) - set(states[HOLD])),
        protected=[r[0] for r in d["rows"] if r[1] == "已结"],
    )
