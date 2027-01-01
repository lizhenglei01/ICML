from execute import *
from audit_domain import context
import math
from collections import Counter

E = D.parent / "v11_5_post_live_fix"
ledger = []
audits = []
tests = []
pilots = []
cases = []
ptests = []


def dumps(x):
    return json.dumps(x, ensure_ascii=False)


def test(z, rows):
    assert len(set(z["pids"])) >= 2
    for n, c in enumerate(z["checks"][:3]):
        assert len(c["tests"]) == 9
        for k, actual in c["tests"].items():
            expected = "PASS" if k in ["repair", "equivalent"] else "FAIL"
            rows.append(
                dict(
                    sha256=z["sha"],
                    tier=f"U{n}",
                    case=k,
                    expected=expected,
                    actual=actual,
                    match=int(actual == expected),
                )
            )
            assert expected == actual


def audit(z, name):
    h = z["sha"]
    m = dict(
        status=z["status"],
        operator="",
        targets=0,
        syntax_clean="",
        flagged="",
        U0="",
        U1="",
        U2="",
        full="",
        inputs=0,
    )
    if z["status"] != "PASS":
        return m
    r = z["result"]
    bad = r["bad"]
    n = len(bad)
    vectors = r.get("vectors", [{r["driver"]["key"]: x} for x in r["points"]])
    counts = [
        sum(
            not math.isclose(x, y, abs_tol=1e-8, rel_tol=1e-9)
            for x, y in c["targets"].values()
        )
        for c in z["checks"]
    ]
    flags = [k for k, x in bad.items() if gd.syntax_leak(x)]
    m.update(
        operator=r["op"],
        targets=n,
        syntax_clean=int(not flags),
        flagged=len(flags),
        U0=counts[0],
        U1=counts[1],
        U2=counts[2],
        full=int(counts[:3] == [0, n, n]),
        inputs=len(vectors[0]),
    )
    for k in bad:
        ev = dict(
            sha256=h, version=name, target=k, fault=bad[k], syntax_leak=int(k in flags)
        )
        for tier, c in zip(["U0", "U1", "U2", "private"], z["checks"]):
            ev[tier + "_gold"], ev[tier + "_bad"] = c["targets"][k]
        cases.append(ev)
    if h in pilot:
        pilots.append(
            dict(
                sha256=h, version=name, **m, formulas=dumps(bad), vectors=dumps(vectors)
            )
        )
    if name == "v11.6":
        assert (
            m["full"]
            and not flags
            and z["checks"][0]["gold"] == z["checks"][0]["fault"]
        )
        test(z, tests)
        with source(h) as x:
            _, clean, w, _, F = v.prepare(x)
        assert f.sha(clean) == b["clean"]
        drivers = {p["key"]: p for p in z["drivers"]}
        for k in vectors[0]:
            p = drivers[k]
            s, addr = gd.pos(k)
            assert w[s][addr].value == p["original"] and k not in gd.safety(w[s])
            audits.append(
                dict(
                    sha256=h,
                    operator=r["op"],
                    input=k,
                    semantics=p["label"],
                    original=p["original"],
                    step=p["step"],
                    validation=p["dv"],
                    U0=vectors[0][k],
                    U1=vectors[1][k],
                    U2=vectors[2][k],
                    private=vectors[3][k],
                    synchronized=int(bool(r.get("synchronized"))),
                    context_review=context(w, p),
                    gold=dumps({j: F[j] for j in bad}),
                    fault=dumps(bad),
                )
            )
        for i, (_, fault) in enumerate(gd.books(clean, r)):
            assert f.sha(fault) == z["checks"][i]["file"]
            if i == 3:
                continue
            q = D / "isolated" / h / f"U{i}"
            q.mkdir(parents=True, exist_ok=True)
            (q / "input.xlsx").write_bytes(fault)
            (q / "prompt.txt").write_text(gd.prompt)
            assert {x.name for x in q.iterdir()} == {"input.xlsx", "prompt.txt"}
    return m


for h in v.xs:
    old, new = [f.read(folder / "full" / (h + ".json")) for folder in (E, D)]
    b = f.read(D / "basis" / (h + ".json"))
    assert (
        h == old["sha"] == new["sha"]
        and new["new_calls"] == 0
        and len(set(b["pids"])) == 2
    )
    if h in pilot:
        z = f.read(D / "pilot" / (h + ".json"))
        assert all(z[k] == new[k] for k in ["result", "checks", "status"])
        test(z, ptests)
    row = dict(
        sha256=h,
        cohort="dev46" if h in O else "cross60",
        source=L.get(h, {}).get("source", "P230-dev"),
        stable=int(b["stable"]),
        new_calls=0,
    )
    for name, z in [("v11.5", old), ("v11.6", new)]:
        row.update({name + "_" + k: t for k, t in audit(z, name).items()})
    row.update(
        synchronized=int(bool(new.get("result", {}).get("synchronized"))),
        partial_candidates=len(new.get("partial", [])),
        rejects=dumps(new.get("reject", [])),
    )
    ledger.append(row)
assert len(ledger) == 106 and len(ptests) == 135
for name, items in [
    ("ledger", ledger),
    ("business_audit", audits),
    ("tests", tests),
    ("pilot_tests", ptests),
    ("pilot_comparison", pilots),
    ("cell_comparison", cases),
]:
    write(name, items)
stats = []
for group in ["dev46", "cross60", "ALL"]:
    for name in ["v11.5", "v11.6"]:
        sub = [x for x in ledger if group == "ALL" or x["cohort"] == group]
        ok = [x for x in sub if x[name + "_status"] == "PASS"]
        multi = [x for x in ok if x[name + "_targets"] > 1]

        def total(k, rows=ok):
            return sum(r[name + "_" + k] for r in rows)

        stats.append(
            dict(
                group=group,
                version=name,
                base=len(sub),
                passed=len(ok),
                syntax_clean=total("syntax_clean"),
                full=total("full"),
                multi=len(multi),
                multi_full=total("full", multi),
                cells=total("targets"),
                flagged=total("flagged"),
                U1=total("U1"),
                U2=total("U2"),
                operators=dumps(Counter(x[name + "_operator"] for x in ok)),
            )
        )
write("summary", stats)
print(*stats, sep="\n")
print(Counter(x["v11.6_status"] for x in ledger), len(tests), len(audits))
