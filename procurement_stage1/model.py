"""An offline extension to the frozen 2025-Q4 procurement program. All money is integer CNY."""

import hashlib
import json
import sqlite3
from contextlib import closing
from graphlib import TopologicalSorter
from random import Random
from pathlib import Path
from multifile_reconstruction.reasoning_graph_mvp.logic_first import (
    program_graph as pg,
    program_reference as sql,
    unified_program as sample_module,
)

BASE = "8c01d4d300cc1615b58b73b80262bb81d4a280c6"
SEED = 20261216
RUN = "procurement_award_stage1_20261216"
SOURCE = "automatic_business_unified_20261127"
LAYOUT = {"P_A": (False, False), "P_B": (False, True), "P_C": (True, False), "P_D": (True, True)}
LIMIT = 500000
CUT = "2025-12-30"
RULES = {
    "default": "未采用金额分级，全部按分部常规口径",
    "strict": "将含等号的门槛误作严格大于",
    "orders": "漏计本季已入账订单",
    "returns": "忽略已入账退货的负数冲减",
    "cutoff": "计入截止日以后的已入账流水",
    "posted": "把未入账流水计入累计额",
    "authority": "达线后仍采信分部核准，保留协议上限",
    "cap": "达线后忽略年度协议上限",
    "draft": "草拟件误作正式件",
    "void": "废止件误作正式件",
    "conflict": "同权区间冲突时擅取最低编号",
    "missing": "无有权正式核准时视作有效",
}


def require(ok, msg):
    if not ok:
        raise ValueError(msg)


def save(p, obj):
    p = Path(p)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(obj, ensure_ascii=False, indent=2, allow_nan=False) + "\n")


def fingerprint(obj):
    return hashlib.sha256(json.dumps(obj, ensure_ascii=False, sort_keys=True).encode()).hexdigest()


def fixture(g):
    rng = Random(SEED)
    src = sample_module.sample(g, rng)
    for row in src["delivery_batches"]:
        row["inspection_score"] = 85 + row["inspection_score"] % 16
    orig = pg.evaluate(g, src)
    ids = sorted(x["supplier_id"] for x in src["suppliers"])
    q = sorted(orig["qualified_supplier_keys"])
    require(len(q) == 4 and len(ids) == 6, "unexpected upstream fixture")
    Random(SEED).shuffle(q)  # Independent of ledger sampling and display order.
    order = q + sorted(set(ids) - set(q))
    amounts = {x["order_supplier_id"]: int(x["order_amount_sum"]) for x in orig["supplier_amount_sum"]}
    bids, ledger, cert = [], [], []
    for i, s in enumerate(order):
        request = "SQ-" + str(rng.randrange(1000, 9999))
        quote = [820, 880, 930, 970, 910, 840][i]
        bids.append([s, request, quote, [810, 920, 960, 940, 945, 930][i]])
        target = [520000, 500000, 490000, 470000, 435000, 395000][i]
        for dt, state, value in [
            ("2025-09-30", "已入账", target - amounts[s] + 15000),
            ("2025-12-23", "已入账", -15000),
            ("2025-12-28", "待入账", 35000 if i == 3 else 2700),
            ("2025-12-31", "已入账", 22000 if i == 2 else 5600),
        ]:
            ledger.append([s, dt, state, value])

        def add(unit, lo, hi, state="正式"):
            cert.append(["HZ-" + str(rng.randrange(10000, 99999)), request, unit, state, lo, hi])

        if i in (0, 1):
            add("集采委", 780, 950)
            add("分部", 750, 850)
        elif i in (2, 3):
            add("分部", 850, 990)
            if i == 2:
                add("集采委", 780, 915)
        elif i == 4:
            add("分部", 850, 950)
            add("分部", 780, 900)
        add("集采委" if i < 2 else "分部", 800, 980, "草拟" if i % 2 else "废止")
    require(len({c[0] for c in cert}) == len(cert) and len({b[1] for b in bids}) == 6, "duplicate key")
    return dict(src=src, bids=sorted(bids), ledger=sorted(ledger), cert=sorted(cert))


def graph(g, data):
    edges = {p["output"]: p["inputs"] for p in g["productions"]}
    roles = {}

    def node(key, parents, action):
        edges[key] = parents
        roles[key] = action

    for k in RULES:
        node(k, [], "rule")
    for c, r, unit, status, lo, hi in data["cert"]:
        node(c, [], "approval_fact")
    ids = [row[0] for row in data["bids"]]
    for s, r, _, _ in data["bids"]:
        node(
            "net/" + s,
            ["supplier_amount_sum", "ledger", "orders", "returns", "posted", "cutoff"],
            "累计额，不含本标",
        )
        node("tier/" + s, ["net/" + s, "strict", "default", "authority"], "金额门槛切换审批权限")
        node(
            "bounds/" + s,
            ["tier/" + s, "draft", "void", "conflict", "missing", "bids", "cap"]
            + [c[0] for c in data["cert"] if c[1] == r],
            "按申请号匹配核准、处理缺件与冲突、取限价交集",
        )
        node("eligible/" + s, ["bounds/" + s, "qualified_supplier_keys"], "有效报价及质量资格")
    node(
        "award_queue",
        ["eligible/" + s for s in ids] + ["supplier_quality_score", "bids"],
        "跨供应商顺位重排",
    )
    for s in ids:
        node("settle/" + s, ["award_queue", "bids"], "按顺位分配与成交单价结算")
    node("total", ["settle/" + s for s in ids], "全标结算")
    node("exceptions", ["bounds/" + s for s in ids], "全量申请异常上报")
    return dict(
        source=SOURCE,
        qualification_program=g,
        original_minimum_derivation_depth=18,
        seed=SEED,
        parents=edges,
        operations=roles,
        topological_order=list(TopologicalSorter(edges).static_order()),
        parameters=dict(
            cutoff=CUT + " 23:59:59 Asia/Shanghai",
            threshold_inclusive_cny=LIMIT,
            quantity_by_rank=[60, 40],
            lot="CG-25-Q4",
            feedback_from_awards=False,
        ),
    )


def core_pair(g, data):
    src = data["src"]
    a, b = pg.evaluate(g, src), sql.reference(g, src)
    require(a == b, "qualification program / SQLite mismatch")
    return a, b


def solve(d, base, mode="normal"):
    scores = {
        x["order_supplier_id"]: x["supplier_weighted_quality_score"] for x in base["supplier_quality_score"]
    }
    rows, queue = {}, []
    for s, req, price, cap in d["bids"]:
        net = sum(
            x["order_amount"]
            for x in d["src"]["purchase_orders"]
            if x["order_supplier_id"] == s and mode != "orders"
        )
        net += sum(
            v
            for key, t, state, v in d["ledger"]
            if key == s
            and (t <= CUT or mode == "cutoff")
            and (state == "已入账" or mode == "posted")
            and (v >= 0 or mode != "returns")
        )
        high = (net > LIMIT if mode == "strict" else net >= LIMIT) and mode != "default"
        who = "集采委" if high and mode != "authority" else "分部"
        active = sorted(
            (c, lo, hi)
            for c, r, u, st, lo, hi in d["cert"]
            if r == req and u == who and (st == "正式" or st == {"draft": "草拟", "void": "废止"}.get(mode))
        )
        if mode == "conflict":
            active = active[:1]
        codes = []
        if not active and mode != "missing":
            status, codes = "缺证", [req]
        elif len({(lo, hi) for _, lo, hi in active}) > 1:
            status, codes = "争议", [x[0] for x in active]
        elif not (not active or active[0][1] <= price <= active[0][2]) or (
            high and mode != "cap" and price > cap
        ):
            status = "超界"
        elif s not in base["qualified_supplier_keys"]:
            status = "质量不符"
        else:
            status = "候补"
            queue.append((price, -scores[s], s))
        rows[s] = dict(
            net=net,
            issuer=who,
            quality=str(scores[s]),
            qualified=s in base["qualified_supplier_keys"],
            eligible=status == "候补",
            status=status,
            report=codes,
            rank=None,
            units=0,
            amount=0,
        )
    for rank, (price, _, s) in enumerate(sorted(queue), 1):
        units = {1: 60, 2: 40}.get(rank, 0)
        rows[s].update(rank=rank, units=units, amount=price * units, status="授标" if units else "候补")
    return dict(rows=rows, total=sum(x["amount"] for x in rows.values()))


# Independent extension. No Python eligibility, ranges, ordering or allocations are passed in.
QUERY = """
WITH cash AS (
 SELECT b.s,b.req,b.p,b.cap,q.score,q.ok,
 (CASE WHEN :m='orders' THEN 0 ELSE (SELECT sum(amt) FROM orders WHERE s=b.s) END) +
 coalesce((SELECT sum(v) FROM ledger WHERE s=b.s AND (t<=:cut OR :m='cutoff')
 AND (state='已入账' OR :m='posted') AND (v>=0 OR :m!='returns')),0) net
 FROM bids b JOIN quality q USING(s)),
tier AS (SELECT *, (net>=:lim+(:m='strict') AND :m!='default') high FROM cash),
scope AS (SELECT *,CASE WHEN high AND :m!='authority' THEN '集采委' ELSE '分部' END issuer FROM tier),
valid AS (SELECT *,row_number() OVER(PARTITION BY req,unit ORDER BY code) seq FROM cert
 WHERE st='正式' OR (st='草拟' AND :m='draft') OR (st='废止' AND :m='void')),
bounds AS (SELECT a.*,count(code) n,group_concat(code) ids,count(distinct lo||':'||hi) variants,
 min(lo) floor,max(hi) ceiling FROM scope a LEFT JOIN valid v
 ON a.req=v.req AND a.issuer=v.unit AND (:m!='conflict' OR seq=1) GROUP BY a.s),
judge AS (SELECT *,CASE WHEN n=0 AND :m!='missing' THEN '缺证'
 WHEN variants>1 THEN '争议' WHEN p<floor OR p>ceiling OR (high AND :m!='cap' AND p>cap) THEN '超界'
 WHEN ok=0 THEN '质量不符' ELSE '候补' END outcome FROM bounds),
places AS (SELECT s,row_number() OVER(ORDER BY p,score COLLATE rational DESC,s) pos FROM judge WHERE outcome='候补'),
allocation AS (SELECT *, CASE pos WHEN 1 THEN 60 WHEN 2 THEN 40 ELSE 0 END qty
 FROM judge LEFT JOIN places USING(s))
SELECT s,net,issuer,score,ok,outcome='候补',CASE WHEN qty>0 THEN '授标' ELSE outcome END,
 CASE outcome WHEN '缺证' THEN req WHEN '争议' THEN ids ELSE '' END, pos,qty,p*qty,
 sum(p*qty) OVER() FROM allocation ORDER BY s
"""


def independent(d, base, mode="normal"):
    with closing(sqlite3.connect(":memory:")) as db:
        db.create_collation("rational", sql.rational_order)
        for table, fields, records in [
            ("bids", "s,req,p,cap", d["bids"]),
            ("ledger", "s,t,state,v", d["ledger"]),
            ("cert", "code,req,unit,st,lo,hi", d["cert"]),
            (
                "orders",
                "s,amt",
                [(o["order_supplier_id"], o["order_amount"]) for o in base["purchase_orders"]],
            ),
            (
                "quality",
                "s,score,ok",
                [
                    (
                        r["order_supplier_id"],
                        str(r["supplier_weighted_quality_score"]),
                        r["order_supplier_id"] in base["qualified_supplier_keys"],
                    )
                    for r in base["supplier_quality_score"]
                ],
            ),
        ]:
            db.execute(f"CREATE TABLE {table}({fields})")
            db.executemany(
                f"INSERT INTO {table} VALUES ({','.join('?' for _ in fields.split(','))})", records
            )
        out = {}
        for s, n, u, q, ok, elig, st, ids, r, k, v, total in db.execute(
            QUERY, dict(m=mode, lim=LIMIT, cut=CUT)
        ):
            out[s] = dict(
                net=n,
                issuer=u,
                quality=q,
                qualified=bool(ok),
                eligible=bool(elig),
                status=st,
                report=sorted(ids.split(",")) if ids else [],
                rank=r,
                units=k,
                amount=v,
            )
        return dict(rows=out, total=total)


def dual(d, bases, mode="normal"):
    a = solve(d, bases[0], mode)
    b = independent(d, bases[1], mode)
    require(a == b, (mode, a, b))
    return a
