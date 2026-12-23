import sys, os

if __name__ == "__main__" and sys.executable != "/usr/bin/python3":
    os.execv("/usr/bin/python3", ["/usr/bin/python3", *sys.argv])
from build_calibration_suite import Path, json, xl, re, math
from calc import book, office, val
from time import perf_counter as clock

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path("../v27_p0_preflight_and_comparator_fix").resolve()))
from strict_comparator import strict_compare

modes = {"exact": 0, "business": 1e-10}


def edges(f):
    return list(dict.fromkeys(re.findall(r"\b[A-Z]{1,3}[1-9]\d*\b", str(f))))


def probes(ref, candidate, dual):
    r, c = edges(ref), edges(candidate)
    if dual:
        missing = [a for a in r if a not in c]
        extra = [a for a in c if a not in r]
        order = []
        while missing or extra:
            for group in (missing, extra):
                if group:
                    order.append(group.pop(0))
        order.extend(a for a in r if a in c)
    else:
        order = r
    return [
        (order[i % len(order)], (1.03, 0.97, 1.07, 0.93)[i // len(order)])
        for i in range(4)
    ]


def judge(o, tol, cf=True):
    value = abs(o["base"] - o["ref"]) <= tol
    static = value and o["type_ok"] and not o["strict"]["changes"]
    return [value, static] + [
        static and (not cf or all(abs(p["ref"] - p["candidate"]) <= tol for p in o[g]))
        for g in ("R", "Dual")
    ]


def evaluate(d, r):
    start = clock()
    sh, t = r["sheet"], r["target"]
    with book(d, r["input"], sh) as (a, x), book(d, r["file"], sh) as (b, y):
        if r["dynamic"]:
            x(t).Formula = r["reference"]
            a.calculateAll()
        o = dict(r, ref=val(x(t)), base=val(y(t)), error=y(t).Error)
        assert abs(o["ref"] - r["business_base"]) < 1e-10
        base = clock() - start
        now = clock()
        cell = xl.load_workbook(r["file"])[sh][t]
        o["candidate"] = cell.value
        o["type_ok"] = cell.data_type == ("f" if r["dynamic"] else "n") and type(
            cell.value
        ) in ((str,) if r["dynamic"] else (int, float))
        o["strict"] = strict_compare(Path(r["input"]), Path(r["file"]), sh, t)
        static = base + clock() - now
        o["seconds"] = [base, static]
        for graph in ["R", "Dual"]:
            now = clock()
            o[graph] = []
            if r["dynamic"] and judge(dict(o, R=[], Dual=[]), 1e-10)[1]:
                for addr, m in probes(r["reference"], cell.value, graph == "Dual"):
                    u, v = x(addr), y(addr)
                    old = u.Formula, v.Formula
                    seed = val(u)
                    assert seed == val(v)
                    new = seed * m
                    u.Value = new
                    v.Value = new
                    a.calculateAll()
                    b.calculateAll()
                    o[graph].append(
                        dict(
                            addr=addr,
                            before=seed,
                            after=new,
                            ref=val(x(t)),
                            candidate=val(y(t)),
                        )
                    )
                    u.Formula, v.Formula = old
                    a.calculateAll()
                    b.calculateAll()
                    assert val(x(t)) == o["ref"] and val(y(t)) == o["base"], (
                        r,
                        addr,
                        val(x(t)),
                        val(y(t)),
                    )
            o["seconds"].append(static + clock() - now)
        o["pass"] = {k: judge(o, v) for k, v in modes.items()}
        return o


def main():
    rows = []
    with office() as d, open("trace.jsonl", "w") as log:
        for r in json.load(open("suite.json")):
            o = evaluate(d, r)
            rows.append(o)
            print(json.dumps(o, default=str), file=log, flush=True)
            print(
                r["master"],
                r["kind"],
                o["pass"],
                o["strict"]["change_count"],
                flush=True,
            )
    from report import report

    report(rows)


if __name__ == "__main__":
    main()
