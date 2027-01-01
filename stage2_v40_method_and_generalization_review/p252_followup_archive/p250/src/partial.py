from audit import *
import contextlib
@contextlib.contextmanager
def source(h):
 assert h in short
 with tempfile.TemporaryDirectory() as td:
  path=Path(td)/'source.xlsx';path.write_bytes(f.raw(M[h]));v.st.source=lambda _:path
  yield v.xs[h]
def check(h):
    z = f.read(D / "full" / (h + ".json"))
    if z["status"] != "PASS" or len(z["result"]["bad"]) < 2:
        return []
    r = z["result"]
    bad = r["bad"]
    with source(h) as x:
        _, clean, w, boxes, F = v.prepare(x)
    pairs = list(gd.books(clean, r))
    rows = []
    with v.Calc() as c:
        c.grid(clean, boxes)
        grids = [c.grid(g, boxes) for g, b in pairs]
        assert [gd.datahash(g) for g in grids] == [e["gold"] for e in z["checks"]]
        for i, (g, b) in enumerate(pairs[:3]):
            base = gd.snapshot(v.a.book(b), set(map(gd.pos, bad)))
            for kind, ks in [
                ("first_only", list(bad)[:1]),
                ("all_except_first", list(bad)[1:]),
            ]:
                candidate = v.a.patch(b, {k: F[k] for k in ks})
                assert gd.snapshot(v.a.book(candidate), set(map(gd.pos, bad))) == base
                got = gd.grade(
                    candidate,
                    base,
                    bad,
                    c,
                    grids,
                    r["driver"]["key"],
                    r["vectors"],
                    boxes,
                    {},
                )
                if got!="FAIL":print(h,i,kind,got,flush=True)
                rows.append(
                    dict(
                        sha256=h,
                        tier="U" + str(i),
                        case=kind,
                        fixed=len(ks),
                        targets=len(bad),
                        expected="FAIL",
                        actual=got,
                    )
                )
    return rows
if __name__=='__main__':
 dest=D/'partial';dest.mkdir(exist_ok=True)
 for file in sorted((D/'full').glob('*.json')):
  q=dest/file.name
  if not q.exists():
   out=check(file.stem)
   if out:put(q,out);print(file.stem[:7],len(out),flush=True)
