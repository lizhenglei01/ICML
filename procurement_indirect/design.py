"""Offline only. Reuse the pinned bill, never regenerate quotes or ownership."""

from fractions import Fraction
from collections import defaultdict
from copy import deepcopy
from pathlib import Path
import json, sqlite3
from contextlib import closing
from procurement_stage1.model import RULES, core_pair, dual, require, fingerprint
from procurement_stage1.forecast import observable
from procurement_stage2 import core as old
from research_archive import read, write, digest, git, verify_inventory

LABEL = "procurement_indirect_pair"
JOB = LABEL + "_20261216"
ROOT = Path("artifacts") / JOB
SOURCE = old.SOURCE
ARMS = ("base", "perturbed")
GRAPH = read(SOURCE / "graph.json")["qualification_program"]
PREDICT = {
    "normal": [90000, 89200],
    "drop06": [89200, 89200],
    "drop06_04": [91800, 91800],
}


def locks():
    meta = json.loads(
        git("show", "3289e62:experiments/" + old.LABEL + "/manifest.json")
    )
    pin = meta["private_archive"]["inventory_sha256"]
    verify_inventory(old.DEFAULT / meta["run_id"], pin)
    return dict(old.locks(), stage2_inventory=pin)


def source():
    d = read(SOURCE / "data.json")
    d["src"] = {k: tuple(v) for k, v in d["src"].items()}
    return d


def mean(xs):
    xs = list(xs)
    return sum(xs, Fraction(0)) / len(xs)


# Transparent replacements for selected graph operators. Always leave the original
# bidders, amount ledger and approval statuses intact when pruning category inputs.
MODES = {
    "first_batch": "order_quality / 每单仅用最先登记的批次",
    "equal_orders": "supplier_quality_score / 订单等权替代金额加权",
    "first_member": "category_quality / 各品类仅取编号最小的一户",
    "no_rank": "category_quality_rank / 按品类名称取前二",
    "all_categories": "top_categories / 不限制品类",
    "no_85": "qualified_suppliers / 不检查85分",
    "no_quality": "qualified_supplier_keys / 全部通过质量资格",
    "drop06": "suppliers_by_category / 品类聚合前排除缺证06",
    "drop06_04": "suppliers_by_category / 品类聚合前排除缺证06和超界04",
}


def quality(d, mode):
    src = d["src"]
    samples = defaultdict(list)
    for b in src["delivery_batches"]:
        samples[b["batch_order_id"]].append(b["inspection_score"])
    orders = defaultdict(list)
    for row in src["purchase_orders"]:
        pts = samples[row["order_id"]]
        orders[row["order_supplier_id"]].append(
            (
                mean(pts[:1] if mode == "first_batch" else pts),
                1 if mode == "equal_orders" else row["order_amount"],
            )
        )
    q = {
        s: sum(x * w for x, w in rows) / sum(w for _, w in rows)
        for s, rows in orders.items()
    }
    by = defaultdict(list)
    omit = {"drop06": {"06"}, "drop06_04": {"06", "04"}}.get(mode, set())
    for row in sorted(src["suppliers"], key=lambda x: x["supplier_id"]):
        s = row["supplier_id"]
        if s[-2:] not in omit:
            by[row["supplier_category"]].append(s)
    averages = {
        c: mean(q[s] for s in (keys[:1] if mode == "first_member" else keys))
        for c, keys in by.items()
    }
    rank = sorted(by, key=lambda c: (0 if mode == "no_rank" else -averages[c], c))
    ok = (
        set(q)
        if mode == "no_quality"
        else {
            s
            for c in rank[: len(by) if mode == "all_categories" else 2]
            for s in by[c]
            if mode == "no_85" or q[s] >= 85
        }
    )
    return (
        q,
        ok,
        [
            dict(
                category=c,
                score=str(averages[c]),
                mean=round(float(averages[c]), 6),
                rank=i,
            )
            for i, c in enumerate(rank, 1)
        ],
    )


def mechanisms(d):
    bases = core_pair(GRAPH, d)
    truth = dual(d, bases)
    ret = {"normal": truth}
    for mode in ["normal", *MODES]:
        q, ok, cat = quality(d, mode)
        if mode == "normal":
            require(
                all(
                    str(q[k]) == v["quality"] and (k in ok) == v["qualified"]
                    for k, v in truth["rows"].items()
                ),
                "quality check",
            )
            require(
                [(r["category"], r["score"], r["rank"]) for r in cat]
                == [
                    (x["supplier_category"], str(x["category_avg_quality"]), x["rank"])
                    for x in bases[0]["category_quality_rank"]
                ],
                "rank check",
            )
            continue
        if mode.startswith("drop"):
            # Independent SQL ranking on SQL-path scores, using exact rational comparisons.
            with closing(sqlite3.connect(":memory:")) as con:

                class Avg:
                    def __init__(self):
                        self.values = []

                    def step(self, v):
                        self.values.append(Fraction(v))

                    def finalize(self):
                        return str(sum(self.values) / len(self.values))

                con.create_aggregate("qavg", 1, Avg)
                con.create_collation(
                    "rat",
                    lambda a, b: int(Fraction(a) > Fraction(b))
                    - int(Fraction(a) < Fraction(b)),
                )
                con.execute("CREATE TABLE t(s,c,q)")
                con.executemany(
                    "INSERT INTO t VALUES(?,?,?)",
                    [
                        (
                            v["order_supplier_id"],
                            v["supplier_category"],
                            str(v["supplier_weighted_quality_score"]),
                        )
                        for v in bases[1]["scored_supplier_categories"]
                    ],
                )
                other = {
                    r[0]
                    for r in con.execute(
                        """WITH a AS (SELECT * FROM t WHERE s!='suppliers-06' AND (s!='suppliers-04' OR ?='drop06')),
                   top AS (SELECT c FROM a GROUP BY c ORDER BY qavg(q) COLLATE rat DESC,c LIMIT 2)
                   SELECT s FROM a JOIN top USING(c) WHERE q COLLATE rat>='85'""",
                        (mode,),
                    )
                }
                require(other == ok, "counterfactual SQL pruning")
        scenarios = [
            dict(
                b,
                qualified_supplier_keys=frozenset(ok),
                supplier_quality_score=tuple(
                    dict(v, supplier_weighted_quality_score=q[v["order_supplier_id"]])
                    for v in b["supplier_quality_score"]
                ),
            )
            for b in bases
        ]
        ret[mode] = dual(d, scenarios)
    for mode in RULES:
        ret[mode] = dual(d, bases, mode)
    for c in d["cert"]:
        if c[3] == "正式":
            ret[c[0]] = dual(
                dict(d, cert=[x for x in d["cert"] if x[0] != c[0]]), bases
            )
    return ret


def audit(d):
    all_states = mechanisms(d)
    ref = all_states["normal"]
    checks = {}
    for m, y in all_states.items():
        if m == "normal":
            continue
        checks[m] = dict(
            intervention=MODES.get(m, RULES.get(m, "移除本核准记录")),
            total=y["total"],
            same_total=ref["total"] == y["total"],
            same_delivery=observable(ref) == observable(y),
            same_awards=all(
                v["units"] == y["rows"][k]["units"] for k, v in ref["rows"].items()
            ),
            changed={
                k: {
                    f: [a, y["rows"][k][f]]
                    for f, a in v.items()
                    if a != y["rows"][k][f]
                }
                for k, v in ref["rows"].items()
                if v != y["rows"][k]
            },
        )
    return dict(
        truth=ref,
        category=quality(d, "normal")[2],
        interventions=checks,
        counts={
            f: sum(r[f] for r in checks.values())
            for f in ("same_total", "same_delivery", "same_awards")
        },
        n=len(checks),
    )


def step1():
    before = locks()
    d = source()
    original = audit(d)
    require(original["truth"] == read(SOURCE / "expected.json"), "archived GT")
    common = deepcopy(d)
    (one,) = [row for row in common["cert"] if row[0] == "HZ-84964"]
    (other,) = [row for row in common["cert"] if row[0] == "HZ-33614"]
    require(
        one[1:4] == other[1:4] and one[-2:] == [780, 900] and other[-2:] == [850, 950],
        "approval",
    )
    one[-2:] = other[-2:]
    result = audit(common)
    for key in (
        "no_quality",
        "all_categories",
        "default",
        "cap",
        "missing",
        "drop06",
        "drop06_04",
    ):
        require(not result["interventions"][key]["same_delivery"], key)
    report = dict(
        source_locks=before,
        model_calls=0,
        original=original,
        base=result,
        common_data_sha256=fingerprint(common),
        selected_layout="P_A",
        change="HZ-84964 [780,900] → [850,950]",
        limitation="可识别的是指定旁路在这份数据上的后果。中间节点有等价替代，不能据此证明每层必要。same_delivery 只计提交要求的逐户字段与总额。",
    )
    write(ROOT / "gate/shortcut.json", report)
    write(ROOT / "private/common.json", common)
    print(
        [
            (
                k,
                r["counts"],
                r["n"],
                [i for i, v in r["interventions"].items() if v["same_delivery"]],
            )
            for k, r in [("old", original), ("common", result)]
        ]
    )


if __name__ == "__main__":
    step1()
