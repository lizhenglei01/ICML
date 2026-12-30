from fault_mutator import *
from visibility_solver import Book, space, difference, dep


def priority(w, F, G, c):
    dif = list(difference(F, G))
    a = [x for k, b, d in dif for x in b + d]
    if not a:
        a = [x for k in F for x in dep(k, F[k])]
    direct = any(x in w.inputs for x in a)
    ties = all(
        len(b) == len(d)
        and all(w.vals.get(x) == w.vals.get(y) for x, y in zip(b, d))
        or all(w.vals.get(x) == 0 for x in b + d)
        for k, b, d in dif
    )
    if all(not (b or d) for _, b, d in dif):
        ties = any(w.vals.get(x) == 0 for x in a) or any(
            re.search("[<>]", f) for f in F.values()
        )
    close = all(
        len(b) == len(d)
        and all(
            w.vals.get(y) and w.vals.get(x) and 0.8 <= w.vals[x] / w.vals[y] <= 1.2
            for x, y in zip(b, d)
        )
        for k, b, d in dif
    ) and any(b for _, b, d in dif)
    return (
        c != u.CUES[0],
        not ties,
        not direct,
        not close,
        len(set(a)),
        len(F),
        digest(G)[:8],
    )


def bank(w):
    by = collections.defaultdict(list)
    for j, (op, F, G) in enumerate(mutate(w)):
        if j > 14000:
            break
        c = cue(w, F)
        by[op].append((priority(w, F, G, c), op, F, G, c))
    out = []
    for op, rows in by.items():
        cnt = collections.Counter()
        for a in sorted(rows, key=lambda x: x[0]):
            _, _, F, G, c = a
            if cnt[next(iter(F))] >= 4:
                continue
            roots, focus = space(w, F, G)
            if not roots:
                continue
            out.append(a)
            cnt[next(iter(F))] += 1
            if sum(cnt.values()) >= 100:
                break
    return sorted(out, key=lambda a: a[0])


def prepare(t):
    s, i, p, ts, q = t
    w = Book(t)
    z = [] if w.bad else bank(w)
    (W / (i + ".plan")).write_text(json.dumps(z))
    print(
        i,
        w.bad,
        len(z),
        len(set(next(iter(a[2])) for a in z)),
        collections.Counter(a[1] for a in z),
        flush=True,
    )


if __name__ == "__main__":
    pool(prepare, list(tasks()), 5)
