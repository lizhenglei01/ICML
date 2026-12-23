from graph import *
from build_four_state import build
from build_astar import rebuild
import random


def discover_and_build(workbook_path, config, seed):
    if config != {"local_development_authorized": True}:
        raise ValueError("authorization")
    b = Path(workbook_path).read_bytes()
    start = time.monotonic()
    e = Engine()
    r = dict(
        version="dd77537+v30B",
        seed=seed,
        source_hash=digest(b),
        attempts=[],
        lo=e.log,
        manual_minutes=0,
        blind_review="pending",
        generated=0,
    )
    products = {}
    try:
        w = read(b)
        r.update(sheets=len(w.sheetnames), populated=len(cells(w)))
        r.update(formulas=sum(c.data_type == "f" for c in cells(w)))
        r["text_anchors"] = preserve_text(w, b)
        h = pack(w)
        v, v2 = e.run([b, b], True)
        if v != v2:
            raise ValueError("unstable")
        base = e.run([h])[0]
        r["drift"] = {
            k: [v.get(k), base.get(k)]
            for k in sorted(v.keys() | base.keys())
            if not close(v.get(k), base.get(k))
        }
        if r["drift"] or v.keys() != base.keys():
            raise ValueError("normalization drift")
        g = Graph(w)
        reject = dict(g.bad)
        pool = []
        for k in g.nodes:
            try:
                pool.append(g.candidate(k, base))
            except Exception as ex:
                reject[k] = str(ex)
        r.update(
            formulas=len(g.nodes) + len(g.bad),
            parsed=len(g.nodes),
            rejections=reject,
            counts=dict(collections.Counter(reject.values())),
            static=len(pool),
        )
        random.Random(seed).shuffle(pool)
        r.update(
            order=[m["target"] for m in pool], first_draw=1 / len(pool) if pool else 0
        )
        for m in pool[:8]:
            k = m["target"]
            attempt = {"cell": k}
            r["attempts"].append(attempt)
            try:
                ref = [base] + e.run([patch(h, p) for p in m["probes"]])
                for p, vv in zip(m["probes"], ref[1:]):
                    if not close(g.solve(k, p, {}), vv[k]) or close(base[k], vv[k]):
                        raise ValueError("inactive or mismatched driver")
                if not any(
                    any(not close(base.get(t), z.get(t)) for t in m["downstream"])
                    for z in ref[1:]
                ):
                    raise ValueError("no active downstream")
                products["B"] = (m, build(h, m, ref, e))
            except Exception as ex:
                attempt["reject"] = str(ex)
                continue
            r.update(
                generated=1,
                target=k,
                scope=m["scope"],
                depth_proxy_leaves=len(m["leaves"]),
                descendants=len(m["downstream"]),
            )
            try:
                r["astar"], products["Astar"] = rebuild(h, m, ref, e)
            except Exception as ex:
                r["astar"] = dict(eligible=False, reason=str(ex))
            break
        if not products:
            r["reject"] = "no survivor within eight draws"
    except Exception as ex:
        r["reject"] = repr(ex)
    r.update(seconds=time.monotonic() - start, lo_calls=len(e.log))
    return r, products
