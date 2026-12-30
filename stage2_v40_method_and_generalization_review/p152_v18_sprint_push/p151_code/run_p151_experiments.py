import sys

sys.dont_write_bytecode = True
from plan import *
from visibility_solver import *


def getplan(i):
    return json.loads((W / (i + ".plan")).read_text())


def sample(tt):
    result = collections.defaultdict(list)
    for s in u.SOURCES:
        choices = {}
        for a, i, p, ts, q in tt:
            if a == s:
                choices.setdefault(sha(p.read_bytes()), (i, getplan(i)))
        seen = set()
        count = collections.Counter()
        books = collections.Counter()
        for j in range(30):

            def find():
                for h, (i, rows) in choices.items():
                    for z in rows:
                        pr, op, F, G, c = z
                        if (h, tuple(F)) not in seen:
                            yield (count[op], books[i], pr, digest([i, G])), i, h, z

            _, i, h, z = min(find(), key=lambda r: r[0])
            seen.add((h, tuple(z[2])))
            count[z[1]] += 1
            books[i] += 1
            result[i].append(z)
        print(s, count, books, flush=True)
    # Exclude blocks repeated across distinct historical gold versions of the same source.
    origins = {t[1]: g[3] for t, g in zip(tt, src.groups())}

    def block(i, z):
        return origins[i], digest(sorted(z[2]))

    used = set()
    repeat = []
    for i in sorted(result):
        for j, z in enumerate(result[i]):
            if block(i, z) in used:
                repeat.append((i, j, z[1]))
            used.add(block(i, z))
    for i, j, op in repeat:
        z = next(a for a in getplan(i) if a[1] == op and block(i, a) not in used)
        used.add(block(i, z))
        result[i][j] = z
    return result


def trial(w, lo, op, F, G, c, methods):
    assert all(isinstance(v, str) and v.startswith("=") for v in G.values())
    w.lo = lo
    record = dict(
        op=op, F=F, G=G, cue=c, clean=not any(watermark(f) for f in G.values())
    )
    # Reopen both files for each method. Iterative sheets retain solver state
    # even after UNO restores the original values of all edited input cells.
    for m in methods:
        start = time.perf_counter()
        if not w.bad:
            raw = (
                w.t[4].read_bytes()
                if op == "ORIG_TARGET"
                else sc.patch_xlsx(w.raw, G, True)
            )
            lo.load({"F": w.raw, "G": raw})
            lo.request(dict(open=list(lo.files.values())))
        setup = time.perf_counter() - start
        record[m] = solve_visibility(w, list(F), F, G, 30, m)
        record[m]["startup"] = setup
    assert len({record[m].get("base") for m in methods}) == 1
    return record


def compare(args):
    t, rows = args
    s, i, p, ts, q = t
    w = Book(t)
    path = W / (i + ".compare")
    if path.exists():
        return
    with Twin() as lo:
        z = [trial(w, lo, op, F, G, c, METHODS) for _, op, F, G, c in rows]
        if q:
            op, F, G = next(mutate(w, "ORIG_TARGET"))
            z.append(trial(w, lo, op, F, G, cue(w, F), METHODS[-1:]))
    path.write_text(json.dumps(z))
    print(
        i,
        len(z),
        [r[METHODS[-1]]["reason"] or r[METHODS[-1]]["tier"] for r in z],
        flush=True,
    )


def compare_all(tt):
    chosen = sample(tt)
    pool(compare, [(t, chosen[t[1]]) for t in tt if t[4]], 5)


def schedule(rows):
    # Structural shortlist only. No environmental evaluation is performed here.
    def order(z):
        (peer, no_tie, indirect, far, n, width, h), op, *_ = z
        return (
            int(no_tie) + int(far),
            indirect,
            peer,
            op != "BRANCH_STRIP",
            n,
            width,
            h,
        )

    rows = sorted(rows, key=order)
    seen = set()
    out = []

    def add(z):
        h = digest(z[3])
        if h not in seen:
            seen.add(h)
            out.append(z)

    for z in rows[:5]:
        add(z)
    for op in OPS:
        for z in rows:
            if z[1] == op:
                add(z)
                break
    for z in rows:
        if z[4] == u.CUES[0]:
            add(z)
        if len(out) >= 12:
            break
    for z in rows:
        if len(out) >= 14:
            break
        add(z)
    return out


def scan(t):
    s, i, p, ts, q = t
    path = W / (i + ".scan")
    rows = schedule(getplan(i))
    z = json.loads(path.read_text()) if path.exists() else []
    if path.exists() and len(z) == len(rows):
        return
    assert all(a["G"] == b[3] and a["F"] == b[2] for a, b in zip(z, rows))
    w = Book(t)
    if rows:
        with Twin() as lo:
            for _, op, F, G, c in rows[len(z) :]:
                a = trial(w, lo, op, F, G, c, METHODS[-1:])
                z.append(a)
    path.write_text(json.dumps(z))


def scan_all(tt, n=5):
    unique = {}
    for t in tt:
        unique.setdefault(sha(t[2].read_bytes()), t)
    pool(scan, list(unique.values()), n)
    for t in tt:
        j = unique[sha(t[2].read_bytes())][1]
        if t[1] != j:
            assert getplan(t[1]) == getplan(j)
            (W / (t[1] + ".scan")).write_bytes((W / (j + ".scan")).read_bytes())


def main():
    import shutil
    from publish import publish

    assert __debug__
    sc.assert_lo_version()
    tt = list(tasks())
    if W.exists():
        shutil.rmtree(W)
    W.mkdir()
    pool(base, tt)
    pool(prepare, tt, 5)
    compare_all(tt)
    scan_all(tt[59:] + tt[:59], 6)
    publish(tt)
    shutil.rmtree(W)


if __name__ == "__main__":
    main()
