from probes import *
import hashlib
from preserve import presentation, difference
from openpyxl.formula.tokenizer import Tokenizer


def same(x, y):
    return (
        math.isclose(x, y, abs_tol=1e-8, rel_tol=1e-9)
        if v.number(x) and v.number(y)
        else x == y
    )


def read(raw):
    w = book(raw)
    return snap(w), layout(w)


def formula(a):
    if not a or a[0] != "f":
        return False
    f = a[1] if isinstance(a[1], str) else dict(a[1][1]).get("text", "")
    try:
        return any(t.subtype == "RANGE" for t in Tokenizer(f).items)
    except Exception:
        return False


class Judge:
    def __init__(self, lo, plan):
        self.lo = lo
        self.plan = plan
        self.ts = set(plan["targets"])
        self.cache = {}
        self.data = {}
        g = P / plan["gold"]
        assert H(g) == plan["sha"]
        raw = g.read_bytes()
        self.base, self.layout = read(raw)
        self.keys = sorted(k for k, z in self.base.items() if z[0] == "f")
        assert self.ts and self.ts.issubset(self.keys)
        self.env = plan["probes"]
        self.baseid = self.env.index({})
        keys = set().union(*self.env)
        assert all(self.base[k][0] == "n" and v.number(self.base[k][1]) for k in keys)
        self.absolute = [{k: e.get(k, self.base[k][1]) for k in keys} for e in self.env]
        assert len(set(tuple(sorted(e.items())) for e in self.absolute)) == len(
            self.env
        )
        self.ref = self.calc(raw, self.baseid)
        self.valid = [
            i
            for i, (x, e, *_) in enumerate(self.ref)
            if e == self.ref[self.baseid][1] and all(x.get(k) != None for k in self.ts)
        ]
        self.moving = sum(
            any(
                not same(self.ref[i][0][k], self.ref[self.baseid][0][k])
                for i in self.valid
            )
            for k in self.ts
        )

    def calc(self, raw, j):
        self.lo.load({"doc": raw})
        edits = [
            {k: x for k, x in e.items() if self.absolute[j][k] != x}
            for e in self.absolute
        ]
        out = self.lo.run([("doc", e) for e in edits], self.keys)
        assert all(
            len(x) == len(self.keys) and "write_rejected" not in e for x, e, *_ in out
        )
        return out

    def assess(self, src, raw, arm):
        assert arm in ("C", "K", "U0", "U1", "U2", "H")
        j = {"U0": 0, "U2": 2}.get(arm, self.baseid)
        allowed = set() if arm == "H" else self.ts

        def snapshot(raw):
            sha = hashlib.sha256(raw).hexdigest()
            if sha not in self.data:
                self.data[sha] = read(raw)
            return self.data[sha]

        x, l = snapshot(src)
        expected = self.base | {k: ("n", a) for k, a in self.env[j].items()}

        def first(a, b):
            return next(
                (
                    k
                    for k in sorted(a.keys() | b.keys())
                    if k not in allowed and a.get(k) != b.get(k)
                ),
                None,
            )

        k = first(x, expected)
        if k or l != self.layout:
            return dict(dynamic="review", reason="source", cell=k)
        try:
            y, m = snapshot(raw)
        except Exception:
            return dict(dynamic="fail", reason="invalid")
        if l != m:
            return dict(dynamic="fail", reason="layout")
        k = first(x, y)
        if k:
            return dict(dynamic="fail", reason="outside", cell=k)
        for k in sorted(allowed):
            if not formula(y.get(k)) and y.get(k) != self.base[k]:
                return dict(dynamic="fail", reason="formula", cell=k)
        if raw != src:
            k = difference(presentation(src), presentation(raw), allowed)
            if k:
                return dict(dynamic="fail", reason="presentation", cell=k)
        if j not in self.valid or len(self.valid) < 3 or not self.moving:
            return dict(dynamic="review", reason="gold")
        key = (hashlib.sha256(raw).hexdigest(), j)
        if key not in self.cache:
            out = self.calc(raw, j)
            for i in [j] + [a for a in self.valid if a != j]:
                x, e, *_ = self.ref[i]
                y, h, *_ = out[i]
                k = next(
                    (k for k in sorted(self.ts) + self.keys if not same(x[k], y[k])),
                    None,
                )
                if e != h or k:
                    self.cache[key] = dict(
                        dynamic="fail",
                        reason="current" if i == j else "private",
                        cell=k or "errors",
                        probe=i,
                    )
                    break
            else:
                self.cache[key] = dict(dynamic="pass", reason="equivalent")
        return self.cache[key]


def replay(lo, t, rs):
    judge = Judge(lo, load(HERE / "private" / (t + ".json")))
    result = []
    for r in rs:
        a = {"V0": "U0", "U": "U1", "V2": "U2"}.get(r["arm"], r["arm"])
        for s in ("input", "output", "gold"):
            assert H(P / r[s + "_path"]) == r[s + "_sha"]
        z = judge.assess(
            (P / r["input_path"]).read_bytes(), (P / r["output_path"]).read_bytes(), a
        )
        result.append(
            dict(
                task=t,
                arm=r["arm"],
                model=r["model"],
                sha=r["output_sha"],
                valid=len(judge.valid),
                moving=judge.moving,
                width=len(judge.ts),
                network=len(judge.keys),
                gold_errors=any(judge.ref[judge.baseid][1].values()),
                **z
            )
        )
    return result


if __name__ == "__main__":
    with v.Twin() as lo:
        if sys.argv[1] == "score":
            _, _, plan, arm, src, answer = sys.argv
            print(
                json.dumps(
                    Judge(lo, load(Path(plan))).assess(
                        Path(src).read_bytes(), Path(answer).read_bytes(), arm
                    )
                )
            )
        else:
            rs = [
                r
                for r in rows("p239*/slots.csv")
                if r["role"] == "main" and r["unified"] == "review"
            ]
            assert len(rs) == 355
            for i, t in enumerate(dict.fromkeys(r["task"] for r in rs)):
                p = HERE / "results" / (t + ".json")
                if i % 2 != int(sys.argv[1]) or p.exists():
                    continue
                try:
                    out = replay(lo, t, [r for r in rs if r["task"] == t])
                    dump(p, out)
                    print(t, [z["reason"] for z in out], flush=True)
                except Exception:
                    print(t, flush=True)
                    traceback.print_exc()
