"""Whole-block structural mutation. Budgets apply independently per original source."""

from fault_mutator import OPS, watermark, shifted, canonical, cue, QUOTED
from foundation import *
from visibility_solver_v2 import dep, difference, space, Book
from openpyxl.formula.tokenizer import Tokenizer


def priority(w, F, G, c):
    dif = list(difference(F, G, w))
    a = [x for k, b, d in dif for x in b + d]
    if not a:
        a = [x for k in F for x in dep(k, F[k], w)]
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


QUOTA = dict(zip(OPS, [3, 3, 8, 8, 8, 8]))
HIGH = "HIGH_SEMANTIC_STEALTH"
LOW = "SYNTAX_OBVIOUS"


def omissions(f):
    """Delete whole terms/factors inside each argument; skip unary signs and powers."""
    try:
        ts = Tokenizer(f).items
    except Exception:
        return
    if "".join(x.value for x in ts) != f[1:]:
        return
    stack = [(1, [])]
    start = 1
    for t in ts:
        end = start + len(t.value)
        if t.subtype == "OPEN":
            stack.append((end, []))
        elif t.subtype == "CLOSE" or t.type == "SEP":
            if not stack:
                return
            yield from chunks(f, *stack.pop(), start)
            if t.type == "SEP":
                stack.append((end, []))
        elif t.type == "OPERATOR-INFIX" and stack:
            stack[-1][1].append(start)
        start = end
    if len(stack) == 1:
        yield from chunks(f, *stack[0], start)


def chunks(f, left, ops, right):
    # Peel precedence levels. A term on the right of '/' may be removed,
    # but do not turn a/b into b or drop an exponent by itself.
    for level in ("<> =&", "+-", "*/"):
        split = [i for i in ops if f[i] in level]
        if not split:
            continue
        for j, (a, b) in enumerate(zip([left - 1] + split, split + [right])):
            a += 1
            if a >= b:
                continue
            if level in ("+-", "*/") and REF.search(f[a:b]):
                if j:
                    yield f[: a - 1] + f[b:]
                elif f[b] != "/":
                    yield f[:a] + f[b + (f[b] != "-") :]
            yield from chunks(f, a, [i for i in ops if a <= i < b], b)
        break


def variants(k, f, w):
    sn = sheet(k)
    f = re.sub(r"^=\s*\+?", "=", f)
    masked = QUOTED.sub(lambda m: "_" * len(m[0]), f)
    for m in re.finditer(
        r"\b(IF|MIN|MAX|SUMIF|COUNTIF|SUM|AVERAGE|COUNT|ROUNDUP|ROUNDDOWN|ROUND|INT)\(",
        masked,
    ):
        fn = m[1]
        args, end = u.splitargs(f, m.end())
        if not args:
            continue

        def replace(x):
            return f[: m.start()] + x + f[end:]

        if fn in ("IF", "MIN", "MAX"):
            for x in args[1:] if fn == "IF" else args:
                if not x or ":" in x and "(" not in x or '"' in x and x.startswith('"'):
                    continue
                if m.start() != 1 or end != len(f):
                    if not re.fullmatch(u.Q + u.R + r"|\d+(?:\.\d+)?", x):
                        x = "(" + x + ")"
                yield OPS[5], replace(x)
            if fn in ("MIN", "MAX") and len(args) > 1:
                yield OPS[2], replace(
                    ("MAX" if fn == "MIN" else "MIN") + "(" + ",".join(args) + ")"
                )
        if fn in ("COUNTIF", "SUMIF") and len(args) in (2, 3):
            yield OPS[5], replace(
                ("COUNT" if fn == "COUNTIF" else "SUM")
                + "("
                + args[2 if len(args) == 3 else 0]
                + ")"
            )
        if fn in ("ROUND", "ROUNDUP", "ROUNDDOWN", "INT"):
            for other in ("ROUND", "ROUNDUP", "ROUNDDOWN", "INT"):
                if fn != other and (other != "INT" or args[-1] == "0"):
                    yield OPS[2], replace(
                        other
                        + "("
                        + args[0]
                        + (
                            ""
                            if other == "INT"
                            else "," + (args[1] if len(args) > 1 else "0")
                        )
                        + ")"
                    )
        if fn == "SUM" and len(args) > 1:
            for j, x in enumerate(args):
                rest = args[:j] + args[j + 1 :]
                yield OPS[4], replace(
                    "SUM(" + ",".join(rest) + ")"
                    if len(rest) > 1
                    or ":" in rest[0]
                    or m.start() != 1
                    or end != len(f)
                    else rest[0]
                )
        if fn not in ("SUM", "AVERAGE", "MIN", "MAX", "COUNT"):
            continue
        for idx, x in enumerate(args):
            ref = REF.fullmatch(x)
            if not ref or not ref[2]:
                continue
            a, b = ref.groups()
            z = a.rsplit("!", 1)[-1]
            prefix = a[: -len(z)]
            r, j = rc(z.replace("$", ""))
            v, h = rc(b.replace("$", ""))
            if v < r or h < j:
                continue

            def swap(arg):
                return replace(
                    fn + "(" + ",".join(args[:idx] + [arg] + args[idx + 1 :]) + ")"
                )

            for dr, dj, size in [(1, 0, v - r), (0, 1, h - j)]:
                if not size:
                    continue

                def offset(cell, n):
                    return shifted(cell, dr * n, dj * n)

                for l, t in [(1, 0), (0, -1), (-1, -1), (1, 1)]:
                    first, last = offset(z, l), offset(b, t)
                    if not first or not last:
                        continue
                    if (
                        l == t
                        and key(sn, prefix + (last if t == 1 else first)) not in w.vals
                    ):
                        continue
                    arg = prefix + first + ":" + last
                    if first == last and fn == "SUM" and len(args) == 1:
                        yield OPS[3], replace(prefix + first)
                    else:
                        yield OPS[3], swap(arg)
                if fn == "SUM" and (r == v or j == h) and 2 <= size <= 24:

                    def span(lo, hi):
                        s = prefix + offset(z, lo)
                        return s if lo == hi else s + ":" + offset(b, hi - size)

                    for l in range(1, size):
                        yield OPS[4], swap(span(0, l - 1) + "," + span(l + 1, size))
    for x in omissions(f):
        yield OPS[4], x
    for m in re.finditer(r"<>|>=|<=|[<>+*/-]", masked):
        if (
            m.start() <= 1
            or f[m.start() - 1] in "=(,+-*/<>^"
            or re.search(r"\d[Ee]$", f[: m.start()])
        ):
            continue
        yield OPS[2], f[: m.start()] + {
            ">=": ">",
            "<=": "<",
            ">": ">=",
            "<": "<=",
            "<>": "=",
            "+": "-",
            "-": "+",
            "*": "/",
            "/": "*",
        }[m[0]] + f[m.end() :]
    for m in REF.finditer(f):
        if m[2] or any(
            z.start() <= m.start() < z.end() for z in re.finditer('"[^"]*"', f)
        ):
            continue
        b = m[1].rsplit("!", 1)[-1]
        prefix = m[1][: -len(b)]

        def repl(x):
            return f[: m.start()] + prefix + x + f[m.end() :]

        for dr, dj in [
            (1, 0),
            (-1, 0),
            (0, 1),
            (0, -1),
            (2, 0),
            (-2, 0),
            (0, -2),
            (0, 2),
        ]:
            c = shifted(b, dr, dj)
            if c and number(w.vals.get(key(sn, prefix + c))):
                yield OPS[0], repl(c)
        yield OPS[1], repl(b[1:] if b.startswith("$") else "$" + b)
        yield OPS[1], repl(
            re.sub(r"\$?\d+$", lambda n: n[0][1:] if n[0][0] == "$" else "$" + n[0], b)
        )


def mutate(w):
    groups = collections.defaultdict(list)
    for k, f in w.forms.items():
        if len(f) < 350 and "#REF!" not in f:
            try:
                groups[canonical(k, f)].append(k)
            except ValueError:
                continue
    counts = collections.Counter()
    for ks in groups.values():
        if len(ks) > 128 or not all(number(w.vals.get(a)) for a in ks):
            continue
        k = ks[0]
        f = w.forms[k]
        F = {a: w.forms[a] for a in ks}
        try:
            if any(translate(f, k, a) != F[a] for a in ks):
                continue
        except Exception:
            continue
        seen = set()
        for op, g in variants(k, f, w):
            if (
                counts[op] >= 2500
                or g in seen
                or watermark(g)
                or g == f
                or not REF.search(g)
                or re.search(r"\(\)|[*/+-][*/+]|[+-]-", QUOTED.sub("", g))
            ):
                continue
            seen.add(g)
            if op == OPS[1] and len(ks) == 1:
                continue
            try:
                G = {a: translate(g, k, a) for a in ks}
            except Exception:
                continue
            if op == OPS[1] and all(
                G[a].replace("$", "") == F[a].replace("$", "") for a in ks
            ):
                continue
            if any(
                a in dep(a, b, w) or watermark(b) or b == F[a] for a, b in G.items()
            ):
                continue
            if any(
                not number(w.vals.get(b))
                for a in ks
                for b in set(dep(a, G[a], w)) - set(dep(a, F[a], w))
            ):
                continue
            counts[op] += 1
            yield op, F, G


def stealth(w, op, F, G, c):
    flags = set()
    if c != u.CUES[0]:
        flags.add("LOCAL")
    if any(watermark(f) for f in F.values()):
        flags.add("STYLE")
    if any(watermark(g) for g in G.values()):
        flags.add("WATERMARK")
    if any(re.search(r"\bSUM\(" + u.Q + u.R + r"\)", g) for g in G.values()):
        flags.add("REDUNDANT")
    if any(
        len(set(dep(k, G[k], w))) < len(set(dep(k, F[k], w)))
        and len(dep(k, G[k], w)) == len(dep(k, F[k], w))
        for k in F
    ):
        flags.add("DUPLICATE")
    if op in OPS[:2]:
        for k, left, right in difference(F, G, w):
            if len(left) != len(right):
                flags.add("MISMATCH")
            for a, b in zip(left, right):
                if not all(number(w.vals.get(q)) for q in [a, b]):
                    flags.add("NONNUMERIC")
                    continue
                x, y = w.c[a], w.c[b]
                if (
                    sheet(a) != sheet(b)
                    or x.number_format != y.number_format
                    or x.is_date != y.is_date
                ):
                    flags.add("FORMAT")
                if x.row != y.row and x.column != y.column:
                    flags.add("MISMATCH")
                if x.row != y.row and x.style_id != y.style_id:
                    flags.add("STYLE")
                if x.data_type != y.data_type:
                    flags.add("KIND")
                # In a same-period sum, a single shifted summand or pinned period
                # is an obvious typo. A lagged rate or fixed base in a product can be valid.
                others = [q for q in dep(k, G[k], w) if q != b and sheet(q) == sheet(b)]
                if any(
                    (
                        x.row == w.c[q].row
                        and y.row != x.row
                        or x.column == w.c[q].column
                        and y.column != x.column
                    )
                    for q in others
                    if q in w.c
                ) and not re.search(r"[*/^]", G[k]):
                    flags.add("DRAG")
                if op == OPS[1] and G[k].count("$") < F[k].count("$"):
                    flags.add("UNLOCK")
                if op == OPS[1] and len(dep(k, G[k], w)) < 2:
                    flags.add("CONSTANT_COPY")
    if op == OPS[2] and re.search(r"\b1\*\(", next(iter(G.values()))):
        flags.add("REDUNDANT")
    score = max(0, 100 - 35 * len(flags) - 5 * (op in OPS[:2]) - 5 * (len(F) < 3))
    return score, HIGH if score >= 85 else LOW, sorted(flags)


def shortlist(t):
    w = Book(t)
    by = collections.defaultdict(list)
    if not w.bad:
        for op, F, G in mutate(w):
            c = cue(w, F)
            score, label, flags = stealth(w, op, F, G, c)
            if set(flags) - {"STYLE", "LOCAL"}:
                continue
            peer, far, indirect, apart, n, width, h = priority(w, F, G, c)
            dif = [x for k, a, b in difference(F, G, w) for x in a + b]
            if (
                op in (OPS[4], OPS[3])
                and dif
                and all(w.vals.get(q) in (0, 1) for q in dif)
            ):
                far = False
            if op == OPS[2]:

                def possible(k):
                    return any(
                        w.vals.get(q) in (0, 1) for q in dep(k, F[k], w)
                    ) or bool(re.search(r"[<>]|ROUND|INT\(", F[k]))

                far = not all(map(possible, F))
            pr = (
                int(far) + int(apart and op in OPS[:2]),
                label != HIGH,
                peer,
                indirect,
                -score,
                n,
                width,
                h,
            )
            by[op].append((pr, t[1], op, F, G, c, score, label, flags))
    out = []
    for op, items in by.items():
        cnt = collections.Counter()
        for z in sorted(items, key=lambda z: z[0]):
            F, G = z[3:5]
            k = next(iter(F))
            if cnt[k] >= 3:
                continue
            if not space(w, F, G)[0]:
                continue
            out.append(z)
            cnt[k] += 1
            if sum(cnt.values()) >= QUOTA[op] * 3:
                break
    (W / (t[1] + ".v2")).write_text(json.dumps(out))
    print(t[1], len(out), flush=True)


def schedule(tt):
    # Deduplicate H versions before computing the quota on each raw source.
    source = {t[1]: g[3] for t, g in zip(tt, src.groups())}
    distinct = {}
    groups = collections.defaultdict(list)
    for t in tt:
        h = sha(t[2].read_bytes())
        if h in distinct:
            continue
        distinct[h] = t
        groups[source.get(t[1], h)].append(t)
    assert len(groups) == 89
    return groups


def choose(group):
    out = collections.defaultdict(list)
    rows = [z for t in group for z in json.loads((W / (t[1] + ".v2")).read_text())]
    seen = set()
    cnt = collections.Counter()
    for z in sorted(rows, key=lambda z: z[0]):
        _, i, op, F, G, *_ = z
        h = digest([F, G])
        if h in seen or cnt[op] >= QUOTA[op]:
            continue
        seen.add(h)
        cnt[op] += 1
        out[i].append(z)
    return out


if __name__ == "__main__":
    pool(shortlist, [t for g in schedule(list(tasks())).values() for t in g], 5)


def final_gate(w, op, F, G, c):
    """Conservative, outcome-blind postfilter for publication and freezing."""
    _, _, prior = stealth(w, op, F, G, c)
    flags = set(prior)
    if op == OPS[1]:
        for k, x, y in difference(F, G, w):
            if x and (
                not re.search(r"[*/^]", G[k])
                or not all(
                    number(w.vals.get(q)) and 0 < abs(w.vals[q]) <= 1 for q in x + y
                )
            ):
                flags.add("UNJUSTIFIED_PIN")
    for k in F:
        if any(
            re.search(r"=\s*(?:MIN|MAX|IF|SUM|AVERAGE)\(", str(w.c[q].value), re.I)
            for j in range(1, min(8, w.c[k].column))
            for q in [sheet(k) + "!" + col(j) + str(w.c[k].row)]
            if q in w.c and w.c[q].data_type == "s"
        ):
            flags.add("TEXT_HINT")
    if any(re.search(r"answer key|solution|参考答案", s, re.I) for s in w.w.sheetnames):
        flags.add("ANSWER_KEY")
    if any(
        re.search(r"\b(?:MIN|MAX)\(([^,()]+),\1\)|(?:^=|[(,])0\*", g)
        for g in G.values()
    ):
        flags.add("IDENTITY")
    for k, f in F.items():
        g = G[k]
        if re.search(r"\((?:0|1)\)|[*/]1(?:$|[+*/)-])|^=1\*", QUOTED.sub("", g)):
            flags.add("IDENTITY")
        if op in OPS[:2] and any(
            dep(k, f, w).count(z) > dep(k, g, w).count(z) > 0 for z in dep(k, f, w)
        ):
            flags.add("SPLIT_DRIVER")
        if op == OPS[1] and any(w.vals.get(z) is None for z in dep(k, g, w)):
            flags.add("NONNUMERIC")
        if any(
            not number(w.vals.get(z)) for z in set(dep(k, g, w)) - set(dep(k, f, w))
        ):
            flags.add("NONNUMERIC")
    if op == OPS[1] and len(set(G.values())) == 1:
        flags.add("CONSTANT_COPY")
    score = max(0, 100 - 35 * len(flags) - 5 * (op in OPS[:2]) - 5 * (len(F) < 3))
    return score, HIGH if score >= 85 else LOW, sorted(flags)
