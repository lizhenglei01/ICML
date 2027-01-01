"""Replay a retained package, or score an answer using the engine with dev selection lookup."""

from execute import *
import grade_dynamic as gd


def check(h, tier=None, answer=None):
    assert h in v.xs
    z = f.read(D / "full" / (h + ".json"))
    assert z["status"] == "PASS"
    r = z["result"]
    with source(h) as x:
        _, clean, w, boxes, F = v.prepare(v.xs[h])
        pairs = list(gd.books(clean, r))
        for n, (_, fault) in enumerate(pairs[:3]):
            p = D / "isolated" / h / ("U" + str(n))
            assert (p / "input.xlsx").read_bytes() == fault and (
                p / "prompt.txt"
            ).read_text() == gd.prompt
        pids = []
        with v.Calc(record=pids) as c:
            c.grid(clean, boxes)
            if answer is None:
                checks = gd.verify(c, clean, w, boxes, F, r, pids)
                assert checks == z["checks"] and len(set(pids)) == 2
                return "PASS"
            assert tier in ("U0", "U1", "U2")
            fault = pairs[int(tier[-1])][1]
            return gd.grade(
                Path(answer).read_bytes(),
                gd.snapshot(v.a.book(fault), set(map(gd.pos, r["bad"]))),
                r["bad"],
                c,
                [c.grid(g, boxes) for g, b in pairs],
                r["driver"]["key"],
                r["vectors"],
                boxes,
                {},
            )


if __name__ == "__main__":
    print(check(*sys.argv[1:]))
