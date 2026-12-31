from discover import *


def variants(k, ts, touched, refs, grid, zero=False):
    s = pos(k)[0]

    def join(b, e, v):
        return (
            "="
            + "".join(t.value for t in ts[:b])
            + v
            + "".join(t.value for t in ts[e:])
        )

    # Match complete terms at one grouping depth, preserving nested products.
    stack = [0]
    for n, t in enumerate(ts):
        if t.subtype == "OPEN":
            stack.append(n + 1)
        elif t.subtype == "CLOSE":
            stack.pop()
        elif t.type == "SEP":
            stack[-1] = n + 1
        elif t.type == "OPERATOR-INFIX" and t.value in ("+", "-"):
            end = n + 1
            depth = 0
            while end < len(ts):
                a = ts[end]
                if not depth and (
                    a.type == "SEP"
                    or a.subtype == "CLOSE"
                    or a.value in ("+", "-", "<", ">", "=", "<=", ">=", "<>")
                ):
                    break
                depth += (a.subtype == "OPEN") - (a.subtype == "CLOSE")
                end += 1
            for l, h in [(stack[-1], n), (n + 1, end)]:
                block = ts[l:h]
                if any(t.value in ("=", "<", ">", "<=", ">=", "<>") for t in block):
                    continue
                if any(
                    t.subtype == "RANGE"
                    and any(
                        q in touched and (zero or grid.get(q) == 0)
                        for q in refs(s, t.value)
                    )
                    for t in block
                ):
                    yield "add", join(l, h, "0")
            stack[-1] = n + 1
    for n, t in enumerate(ts):
        if t.subtype == "RANGE":
            keys = refs(s, t.value)
            if not touched.intersection(keys):
                continue
            if len(keys) == 1:
                v = grid.get(keys[0])
                if not num(v):
                    continue
                for ix in [n - 1, n + 1]:
                    if ix < 0 or ix >= len(ts):
                        continue
                    op = ts[ix].value
                    if op in ("*", "/") and v == 1 and (ix < n or op == "*"):
                        yield "multiply", join(min(ix, n), max(ix, n) + 1, "")
                    if op == "*" and v == 0:
                        yield "multiply", join(n, n + 1, "0")
                    if (
                        op in ("+", "-")
                        and v == 0
                        and not any(
                            z.value in ("*", "/") for z in ts[max(n - 1, 0) : n + 2]
                        )
                    ):
                        yield "add", join(n, n + 1, "0")
            if (
                ":" in t.value
                and n > 0
                and ts[n - 1].value.upper() in ("SUM(", "MIN(", "MAX(", "AVERAGE(")
            ):
                prefix, _, r = t.value.rpartition("!")
                l, b, h, e = range_boundaries(r.replace("$", ""))
                if not all([l, b, h, e]):
                    continue
                for x, y, u, v in [
                    (l + 1, b, h, e),
                    (l, b, h - 1, e),
                    (l, b + 1, h, e),
                    (l, b, h, e - 1),
                ]:
                    if x <= u and y <= v:
                        dst = (
                            prefix + "!" if prefix else ""
                        ) + f"{col(x)}{y}:{col(u)}{v}"
                        if touched.intersection(set(keys) - set(refs(s, dst))):
                            yield "range", join(n, n + 1, dst)
        if t.value in ["<", ">", "<=", ">="]:
            yield "boundary", join(
                n, n + 1, t.value[0] if len(t.value) == 2 else t.value + "="
            )
        if t.value.upper() in ["IF(", "MIN(", "MAX(", "SUM("]:
            level = 0
            args = []
            start = n + 1
            for m in range(start, len(ts)):
                z = ts[m]
                if level == 0 and (z.subtype == "CLOSE" or z.type == "SEP"):
                    args.append("".join(y.value for y in ts[start:m]))
                    start = m + 1
                    if z.subtype == "CLOSE":
                        fun = t.value.upper()
                        if not any(
                            y.subtype == "RANGE"
                            and touched.intersection(refs(s, y.value))
                            for y in ts[n:m]
                        ):
                            break
                        if fun == "SUM(":
                            if len(args) > 1:
                                for ix, arg in enumerate(args):
                                    if any(
                                        y.subtype == "RANGE"
                                        and any(
                                            q in touched and (zero or grid.get(q) == 0)
                                            for q in refs(s, y.value)
                                        )
                                        for y in Tokenizer("=" + arg).items
                                    ):
                                        yield "add", join(
                                            n,
                                            m + 1,
                                            "SUM("
                                            + ",".join(args[:ix] + args[ix + 1 :])
                                            + ")",
                                        )
                            break
                        for ix, arg in enumerate(args):
                            if fun == "IF(" and ix == 0:
                                continue
                            if not arg or arg in ('""', "0") or ":" in arg:
                                continue
                            if fun != "IF(" and len(args) > 2:
                                yield "branch", join(
                                    n,
                                    m + 1,
                                    fun + ",".join(args[:ix] + args[ix + 1 :]) + ")",
                                )
                            if (
                                fun != "IF("
                                and len(args) == 2
                                and "0" in args
                                and re.fullmatch(r"[$A-Za-z0-9]+", arg)
                                and grid.get(next(iter(refs(s, arg)), None), -1) > 0
                                and not zero
                            ):
                                continue
                            yield "branch", join(n, m + 1, "(" + arg + ")")
                            if fun == "IF(" and len(args) == 3 and args[1] != args[2]:
                                yield "branch", join(
                                    n,
                                    m + 1,
                                    "IF(" + args[0] + "," + arg + "," + arg + ")",
                                )
                        break
                level += (z.subtype == "OPEN") - (z.subtype == "CLOSE")


def trace(d, dep, hops=4):
    path = {d: 0}
    wave = [d]
    for depth in range(1, hops + 1):
        wave = list(
            dict.fromkeys(j for k in wave for j in dep.get(k, ()) if j not in path)
        )
        path.update(dict.fromkeys(wave, depth))
    return path


def anchored(j, src, ts, refs):
    return any(
        u.subtype == "RANGE"
        and u.value.count("$") >= 2
        and refs(pos(j)[0], u.value) == (src,)
        for u in ts[j]
    )


def plans(F, dd, dep, ts, refs, grid, blocked=lambda op, d: False):
    groups = collections.defaultdict(list)

    def shape(f):
        return re.sub(r"[A-Z]{1,3}\d+", "@", canon(f))

    for k in ts:
        groups[shape(F[k])].append(k)

    @lru_cache(None)
    def peers(k):
        group = groups[shape(F[k])]
        if len(group) > 300:
            return []
        return [j for j in group if copyable(k, F[k], j, F[j])]

    seen = set()
    eligible = {p["key"]: p["original"] for p in dd}
    quota = collections.Counter()
    for fallback in (False, True):
        for p in dd:
            d = p["key"]
            paths = trace(d, dep, 1 if fallback else 4)
            touched = set(paths)
            keys = [k for k in paths if k != d]
            for k in keys:
                if k not in ts or not num(grid.get(k)):
                    continue
                if fallback:
                    g = "=" + "".join(
                        (
                            str(p["original"])
                            if t.subtype == "RANGE" and refs(pos(k)[0], t.value) == (d,)
                            else t.value
                        )
                        for t in ts[k]
                    )
                    if canon(g) == canon(F[k]):
                        continue
                    opts = [("stale", g)]
                else:
                    opts = variants(k, ts[k], touched, refs, grid, 0 in p["options"])
                for op, g in opts:
                    if blocked(op, d) or quota[op, d] >= 6:
                        continue
                    try:
                        if not any(
                            t.subtype == "RANGE" for t in Tokenizer(g).items
                        ) and not (op == "stale" and any(t in g for t in "(*-/+")):
                            continue
                        family = peers(k)
                        if len(family) > 64 or any(
                            pos(j)[0] != pos(k)[0] for j in family
                        ):
                            continue
                        bad = {}
                        for j in family:
                            tr = lambda f: Translator(
                                f, origin=pos(k)[1]
                            ).translate_formula(pos(j)[1])
                            if canon(tr(F[k])) != canon(F[j]) or not num(grid.get(j)):
                                break
                            if fallback:
                                # A copied formula can depend on a different editable scalar in each row.
                                row = []
                                for t, u in zip(ts[k], ts[j]):
                                    if t.subtype == "RANGE" and refs(
                                        pos(k)[0], t.value
                                    ) == (d,):
                                        (src,) = refs(pos(j)[0], u.value)
                                        if src in eligible:
                                            row.append(str(eligible[src]))
                                        elif (
                                            u.value.count("$") < 2
                                            and grid.get(src) == p["original"]
                                            and anchored(j, src, ts, refs)
                                        ):
                                            # Keep the fixed base reference in the denominator.
                                            # The historical source itself is never edited.
                                            row.append(str(p["original"]))
                                        else:
                                            raise ValueError("ineligible peer")
                                    else:
                                        row.append(u.value)
                                bad[j] = "=" + "".join(row)
                            else:
                                bad[j] = tr(g)
                        if len(bad) != len(family) or not bad:
                            continue
                        if op == "range":
                            before, after = next(
                                (x.value, y.value)
                                for x, y in zip(ts[k], Tokenizer(g).items)
                                if x.value != y.value
                            )
                            for j, tt in ts.items():
                                if (
                                    pos(j)[0] == pos(k)[0]
                                    and j not in bad
                                    and any(t.value == before for t in tt)
                                ):
                                    bad[j] = "=" + "".join(
                                        after if t.value == before else t.value
                                        for t in tt
                                    )
                            if len(bad) > 32:
                                continue
                        key = d, tuple(sorted(bad.items()))
                        if key in seen:
                            continue
                        seen.add(key)
                        quota[op, d] += 1
                        yield p, op, bad, paths[k]
                    except Exception:
                        continue


def delta(g, b, bad):
    pairs = [(g[k], b[k]) for k in bad]
    return max(abs(x - y) for x, y in pairs), max(
        abs(x - y) / max(1e-9, abs(x)) for x, y in pairs
    )


def search(c, clean, boxes, F, dd, dep, ts, refs, grid, out):
    trials = collections.Counter()
    out["trials"] = trials

    @lru_cache(16)
    def gold(d, v):
        return c.grid(a.patch(clean, {d: v}), boxes)

    # Evaluate all admitted algebraic candidates before the stale fallback.
    caps = dict(branch=18, add=14, range=8, multiply=7, boundary=6, stale=12)
    out["caps"] = caps
    counts = collections.Counter()
    out["generated"] = counts
    per = collections.Counter()
    for p, op, bad, depth in plans(
        F,
        dd,
        dep,
        ts,
        refs,
        grid,
        lambda op, d: trials[op] >= caps[op]
        or per[op, d] >= (4 if op == "branch" else 5),
    ):
        d = p["key"]
        counts[op] += 1
        if trials[op] >= caps[op] or per[op, d] >= (4 if op == "branch" else 5):
            continue
        trials[op] += 1
        per[op, d] += 1
        try:
            start = p["original"]
            if c.grid(a.patch(clean, bad), boxes) != grid:
                if op not in ("add", "branch") or 0 not in p["options"]:
                    continue
                start = 0
                if c.grid(a.patch(clean, {**bad, d: 0}), boxes) != gold(d, 0):
                    continue
            pts = []
            opts = p["options"]
            for v in dict.fromkeys(
                [p["original"], *opts[:6], min(opts), max(opts), *opts[6:10]]
            ):
                if v == start:
                    continue
                try:
                    g = gold(d, v)
                    if any(
                        isinstance(x, str)
                        and x != grid.get(k)
                        and re.search(
                            r"\b(invalid|error|fail|check|exceed|infeasible)\b", x, re.I
                        )
                        for k, x in g.items()
                    ):
                        continue
                    b = c.grid(a.patch(clean, {**bad, d: v}), boxes)
                    ab, rel = delta(g, b, bad)
                    if ab <= 1e-7 or rel < 0.0001:
                        continue
                    pts.append((v, ab, rel))
                    triple = next(
                        (
                            (u, z, q)
                            for u, x, y in pts
                            if y < 0.30
                            for z, h, t in pts
                            if t >= 0.30 and h > x
                            for q, _, _ in pts
                            if q not in (u, z)
                        ),
                        None,
                    )
                    if triple:
                        yield dict(
                            driver=p,
                            op=op,
                            bad=bad,
                            depth=depth,
                            points=[start, *triple],
                        )
                        break
                except (ValueError, KeyError, TypeError):
                    continue
        except (ValueError, KeyError, TypeError, AssertionError):
            continue
