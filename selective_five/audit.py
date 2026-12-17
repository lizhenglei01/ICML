"""Independent readback, structural comparisons, and constrained offline negative controls."""

from collections import Counter
from itertools import combinations
from copy import deepcopy
import networkx as nx
from networkx.algorithms import isomorphism as iso
from research_archive import read, write, digest
from procurement_stage2.grade import ppt_fields
from .lock import ROOT, PRIVATE, check
from .model import THEMES, pair, program, solve, scope, GO, NO, HOLD
from .sql import independent
from .office import readback, public_audit, delta, FILES, unpack, PPT

LINEAGE = {
    "hotel": "保留收入达成率、成本边界和档内等权聚合。用季度汇总输入，单档入围改为前两档奖励。",
    "procurement": "采用授标史中的验收均分、限价和低价前两名。单标段按拟授件数结算，不套用原品类或份额规则。",
    "inventory": "保留库存成本加缺货损失、区域均值、三万元门槛和前两区。批次与缺货事件先按仓汇总。",
    "logistics": "保留运输与响应双时限比、档均值大于二和降序前两档。本期对线路自身指数也设门槛。",
    "finance": "保留收入、成本、现金超额三项交集与超额前两名。回款单列，不抵收入门槛。",
}


def typed(G):
    # Directed typed edge and both one-hop contexts. No labels or literals.
    c = Counter()
    for u, a in G.nodes(data=True):
        parents = sorted((G.nodes[v]["op"], G[v][u]["role"]) for v in G.predecessors(u))
        children = sorted((G[u][v]["role"], G.nodes[v]["op"]) for v in G.successors(u))
        c[(a["op"], tuple(parents), tuple(children))] += 1
    return c


def fingerprint(G):
    return dict(
        nodes=len(G),
        edges=G.number_of_edges(),
        operators=dict(Counter(nx.get_node_attributes(G, "op").values())),
        edge_types=dict(Counter(nx.get_edge_attributes(G, "role").values())),
        wl=nx.weisfeiler_lehman_graph_hash(
            G, node_attr="op", edge_attr="role", iterations=5
        ),
    )


def same(a, b):
    return nx.is_isomorphic(
        a,
        b,
        node_match=iso.categorical_node_match("op", None),
        edge_match=iso.categorical_edge_match("role", None),
    )


def comparisons(graphs):
    signatures = {k: typed(v) for k, v in graphs.items()}
    tab = {}
    matches = {}
    for i, gi in graphs.items():
        tab[i] = {}
        matches[i] = {}
        for j, gj in graphs.items():
            p, q = signatures[i], signatures[j]
            tab[i][j] = round(sum((p & q).values()) / sum((p | q).values()), 5)
            matches[i][j] = same(gi, gj)
    return dict(
        fingerprints={k: fingerprint(g) for k, g in graphs.items()},
        similarity=tab,
        typed_isomorphic=matches,
        unordered_equal_pairs=sum(matches[i][j] for i, j in combinations(graphs, 2)),
    )


def sub(G, kind):
    keep = nx.ancestors(G, "approval") | {"approval"}
    if kind == "propagation":
        keep |= nx.descendants(G, "approval")
    return G.subgraph(keep).copy()


def lineage():
    h = read(ROOT / "before.json")
    out = {}
    for t in THEMES:
        suffix = f"construction/matched/{t}/A/private/graph.json"
        a = PRIVATE / h["automatic_business_difficulty_study"]["run_id"] / suffix
        old = read(a)
        if t == "procurement":
            a = PRIVATE / h["procurement_award_stage1"]["run_id"] / "graph.json"
            old = read(a)["qualification_program"]
        out[t] = dict(
            historical_graph=str(a.relative_to(PRIVATE)),
            sha256=digest(a),
            source_ops=[r["op"] for r in old["productions"]],
            reuse=LINEAGE[t],
            gap="旧图没有本轮的双来源裁决及受影响对象判定。本轮以可执行子图重新编码，未原样重跑历史全图。",
        )
    return out


def dual(d):
    p = solve(d)
    q = independent(d)
    check(p == q, (d, p, q))
    return p


def permutation(d, mode, out):
    z = deepcopy(d)
    old = [r[0] for r in z["rows"]]
    cs = [c[0] for c in z["claims"]]
    transform = (
        dict(zip(old, old[1:] + old[:1])) if mode == "ids" else {k: k for k in old}
    )
    if mode == "ids":
        for r in z["rows"]:
            r[0] = transform[r[0]]
        for c, k in zip(z["claims"], cs[::-1]):
            c[0] = k
            c[1] = transform[c[1]]
    else:
        z["rows"].reverse()
        z["claims"].reverse()
    actual = dual(z)
    check(
        {transform[i]: v for i, v in out["rows"].items()} == actual["rows"]
        and out["total"] == actual["total"],
        mode,
    )
    check(
        Counter(
            tuple(sorted((transform[i], q) for i, q in w["values"].items()))
            for w in out["worlds"]
        )
        == Counter(tuple(sorted(w["values"].items())) for w in actual["worlds"]),
        mode,
    )
    return dict(
        consistent=True, keys=transform, claim_order=[c[0] for c in z["claims"]]
    )


def heuristics(d, out, s):
    result = {}

    def test(k, states):
        result[k] = {
            i: [v[0], states[i]] for i, v in out["rows"].items() if v[0] != states[i]
        }

    if len(out["worlds"]) > 1:
        for w in out["worlds"]:
            test(
                "force_" + str(w["grant"]),
                {i: GO if q else NO for i, q in w["values"].items()},
            )
        for name, held in [
            ("stop_reachable", s["reachable"]),
            ("stop_source", [d["claims"][0][1]]),
            ("stop_batch", set(out["rows"]) - set(s["protected"])),
        ]:
            test(
                name,
                {
                    i: HOLD if i in held else GO if q else NO
                    for i, q in out["worlds"][0]["values"].items()
                },
            )
    return result


def audit():
    hist = lineage()
    cases = {}
    graphs = {}
    for g in range(1, 5):
        graphs[g] = {}
        for t in THEMES:
            key = f"{t}_{g}"
            pairdir = ROOT / "cases" / key
            checks = {}
            ds = []
            Gpair = []
            for ver, want in zip(("base", "perturbed"), pair(t, g)):
                path = pairdir / ver / "public"
                d = readback(path)
                ds.append(d)
                check(d == want, key)
                out = dual(d)
                G = program(d)
                Gpair.append(G)
                sc = scope(d, out)
                p = sc["protected"]
                check(
                    nx.is_directed_acyclic_graph(G)
                    and len(p) == 1
                    and p[0] in sc["states"][GO]
                    and p[0] not in sc["reachable"],
                    key,
                )
                check(sc["states"][NO] and len(sc["states"][GO]) > 1, key)
                matrices = ppt_fields(path / PPT)[1]
                check(
                    all(
                        m == {r[0]: r[-1] if r[1] == "已结" else 0 for r in d["rows"]}
                        for m in matrices.values()
                    ),
                    key,
                )
                priv = path.parent / "private"
                write(
                    priv / "graph.json",
                    dict(
                        nodes=dict(G.nodes(data=True)),
                        edges=list(G.edges(data=True)),
                        source=hist[t],
                    ),
                )
                write(priv / "expected.json", out)
                write(priv / "readback.json", d)
                checks[ver] = dict(
                    scope=sc,
                    truth=out,
                    public_readback=d,
                    python_sql_equal=True,
                    permutations={k: permutation(d, k, out) for k in ("ids", "rows")},
                    scan=public_audit(path),
                    heuristic_errors=heuristics(d, out, sc),
                    template_ppt=matrices,
                )
                check(
                    len(sc["states"][HOLD])
                    == {1: (0, 0), 2: (0, 1), 3: (0, 1), 4: (1, 2)}[g][
                        int(ver == "perturbed")
                    ],
                    (key, sc),
                )
                if g in (3, 4):
                    check(
                        sc["insensitive"]
                        and checks[ver]["heuristic_errors"]["stop_reachable"],
                        key,
                    )
                    check(any(i in sc["insensitive"] for i in sc["states"][GO]), key)
            graphs[g][t] = Gpair[0]
            check(fingerprint(Gpair[0]) == fingerprint(Gpair[1]) and same(*Gpair), key)
            changed = []
            for f in FILES:
                a, b = [
                    unpack((pairdir / v / "public" / f).read_bytes()) for v in checks
                ]
                check(a.keys() == b.keys(), key)
                changed.extend(f + "/" + k for k in a if a[k] != b[k])
            check(len(changed) == len(delta(*ds)) == 1, (key, changed))
            b, p = checks.values()
            flips = [
                i for i, v in b["truth"]["rows"].items() if v != p["truth"]["rows"][i]
            ]
            check((not flips) == (g == 1), key)
            if g == 3:
                check(
                    b["heuristic_errors"]["stop_source"]
                    and p["heuristic_errors"]["force_1"],
                    key,
                )
            if g == 4:
                check(
                    p["heuristic_errors"]["stop_source"]
                    and p["heuristic_errors"]["force_0"]
                    and p["heuristic_errors"]["force_1"],
                    key,
                )
                check(
                    ds[0]["claims"] == ds[1]["claims"]
                    and b["scope"]["states"][HOLD] == [ds[0]["claims"][0][1]]
                    and len(flips) == 1
                    and flips[0] != ds[0]["claims"][0][1],
                    key,
                )
            cases[key] = dict(
                group="G" + str(g),
                change=delta(*ds),
                changed_parts=changed,
                decisions_changed=flips,
                versions=checks,
            )
    structure = {}
    for g, all_g in graphs.items():
        a = comparisons(all_g)
        check(not a["unordered_equal_pairs"], g)
        structure["G" + str(g)] = dict(
            full=a,
            **{
                k: comparisons({t: sub(v, k) for t, v in all_g.items()})
                for k in ("kernel", "propagation")
            },
        )
    write(
        ROOT / "post/graph_audit.json",
        dict(
            lineage=hist,
            matrices=structure,
            method="有向图 VF2 同时匹配 op 与 role。WL 5轮。相似度为含父子算子和入出边类型的一跳邻域多重集 Jaccard。kernel 仅两份主张至裁决。propagation 加上裁决可达后继。静态分组按台账编译。",
            networkx=nx.__version__,
            common="五个主题共享证据入口、权限同权裁决、联合补证和三态映射。不是五套独立法定裁决机制。",
        ),
    )
    write(
        ROOT / "post/offline_audit.json",
        dict(cases=cases, history_before=read(ROOT / "before.json"), answer_calls=0),
    )


if __name__ == "__main__":
    audit()
