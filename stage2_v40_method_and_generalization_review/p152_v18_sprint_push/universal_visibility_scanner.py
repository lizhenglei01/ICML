"""Offline five-operator scan of the frozen H-state cohort. Run with Python -B."""

import sys, os, csv, json, io, re, math, statistics, hashlib, tempfile, collections, itertools
from pathlib import Path

sys.dont_write_bytecode = True
D = Path(__file__).resolve().parent
V = D.parent
sys.path.append(str(D / "p96_inputs"))
import sources96 as src, score_v2_datatable_safe as sc, openpyxl as xl
from openpyxl.formula.translate import Translator
from openpyxl.utils import get_column_letter as col, coordinate_to_tuple as rc


def tasks():
    m = src.rows(src.D / "p96_legacy59_mapping.csv")
    for i, (s, g, _, h, k, ps) in enumerate(src.groups(), 1):
        row = next(a for a in m if a["legacy_group_id"] == g)
        assert src.sha(ps[1].read_bytes()) == row["old_H_sha256"]
        yield (
            "MIT_R1"
            if i <= 26
            else "MIT_L2" if i <= 34 else "SB2V" if i <= 49 else "WTM"
        ), f"T{i:02}", ps[1], json.loads(row["old_targets"])


import concurrent.futures as cf


def setup():
    
    tempfile.tempdir = str(D)
    sc.assert_lo_version()


def number(x):
    return type(x) in (int, float) and math.isfinite(x)


def load(p):
    w = xl.load_workbook(p, keep_links=False)
    cells = {
        a.title + "!" + c.coordinate: c
        for a in w
        for c in a._cells.values()
        if c.value is not None
    }
    return w, cells


def baseline(t):
    s, i, p, targets = t
    w, c = load(p)
    keys = sorted(k for k, v in c.items() if v.data_type == "f" or number(v.value))
    r = sc.run_lo_dual_process(
        {"x": p.read_bytes()}, [("x", {})], sc.workbook_ranges(p.read_bytes()), keys, []
    )[0]["rows"][0]
    (D / (i + ".base")).write_text(
        json.dumps(
            [any(r[1].values()), [r[0][k] if number(r[0][k]) else None for k in keys]]
        )
    )
    print(i, any(r[1].values()), flush=True)


def pool(fn):
    setup()
    with cf.ProcessPoolExecutor(4) as ex:
        list(ex.map(fn, tasks()))


OPS = [
    "OP1_BRANCH_GUARD",
    "OP2_ADDITIVE_ZERO",
    "OP3_COMPARE_BOUNDARY",
    "OP4_MULT_IDENTITY",
    "OP5_STAT_TIE",
]
TIERS = ["STRICT_NATURAL", "MODERATE_STRESS", "FORCED_ZERO_CONTROL"]
CUES = ["ZERO_LOCAL_CUE", "PEER_ROW_CUE", "EXPLICIT_TEXT_CUE"]
R = r"\$?[A-Z]{1,3}\$?[1-9]\d*"
Q = r"(?:(?:'(?:[^']|'')+'|[\w.]+)!)?"
REF = re.compile(r"(?<![\w$])(" + Q + R + r")(?::(" + R + r"))?(?![\w(])")


def key(sn, x):
    if "!" in x:
        sn, x = x.rsplit("!", 1)
        sn = sn.strip("'").replace("''", "'")
    return sn + "!" + x.replace("$", "")


def refs(sn, f):
    for m in REF.finditer(f):
        a = key(sn, m[1])
        yield a
        if m[2]:
            s, x = a.rsplit("!", 1)
            r, j = rc(x)
            u, v = rc(m[2].replace("$", ""))
            if (u - r + 1) * (v - j + 1) <= 180:
                for l in range(r, u + 1):
                    for b in range(j, v + 1):
                        if (l, b) != (r, j):
                            yield s + "!" + col(b) + str(l)


def watermark(f):
    if re.search(r"\s|\b[a-z]+\(", re.sub(r"'[^']*'|\"[^\"]*'", "", f)):
        return True
    if f.startswith("=("):
        depth = 0
        for j, x in enumerate(f[1:], 1):
            depth += (x == "(") - (x == ")")
            if not depth:
                return j == len(f) - 1
    return False


def splitargs(f, start):
    d = 0
    a = start
    args = []
    quote = None
    for j in range(start, len(f)):
        x = f[j]
        if quote:
            if x == quote:
                quote = None
        elif x in "'\"":
            quote = x
        elif x == "(":
            d += 1
        elif x == ")" and d:
            d -= 1
        elif not d and x in ",)":
            args.append(f[a:j].strip())
            a = j + 1
            if x == ")":
                return args, j + 1
    return [], 0


def variants(sn, f, vals):
    def val(x):
        return vals.get(key(sn, x))

    for m in re.finditer(
        r"\b(IF|MIN|MAX|SUM|AVERAGE|SUMIF|COUNTIF|VLOOKUP|MATCH)\(", f
    ):
        fn = m[1]
        a, end = splitargs(f, m.end())
        if not a:
            continue

        def replace(x):
            return f[: m.start()] + x + f[end:]

        if fn == "IF" and len(a) == 3 or fn in ["MIN", "MAX"] and len(a) == 2:
            for x in a[1:] if fn == "IF" else a:
                if x and x != "0" and (m.start() == 1 or re.fullmatch(Q + R, x)):
                    yield 0, replace(x), f[m.end() : end - 1], fn
        if fn in ["SUMIF", "COUNTIF"] and len(a) >= 2:
            yield 0, replace(
                ("SUM" if fn == "SUMIF" else "COUNT")
                + "("
                + a[-1 if len(a) == 3 else 0]
                + ")"
            ), a[0], fn
        if (
            fn in ["VLOOKUP", "MATCH"]
            and a[-1] in ["0", "FALSE", "1", "TRUE"]
            and len(a) == (4 if fn == "VLOOKUP" else 3)
        ):
            yield 2, replace(
                fn
                + "("
                + ",".join(a[:-1] + ["1" if a[-1] in ("0", "FALSE") else "0"])
                + ")"
            ), a[0], fn
        if fn in ["SUM", "AVERAGE", "MIN", "MAX"]:
            if len(a) > 1:
                for j, x in enumerate(a):
                    if (
                        re.fullmatch(Q + R, x)
                        and number(val(x))
                        and (fn != "SUM" or val(x) == 0)
                    ):
                        yield (1 if fn == "SUM" else 2), replace(
                            fn + "(" + ",".join(a[:j] + a[j + 1 :]) + ")"
                        ), x, fn + "_arg"
            if len(a) != 1 or not re.fullmatch(R + ":" + R, a[0]):
                continue
            x, y = a[0].split(":")
            r, j = rc(x.replace("$", ""))
            u, v = rc(y.replace("$", ""))
            if (r == u) == (j == v) or min(u - r, v - j) < 0:
                continue
            dr, dj = int(r != u), int(j != v)

            def step(x, d):
                h, k = rc(x.replace("$", ""))
                return re.sub(
                    r"[A-Z]+", col(k + d * dj), re.sub(r"\d+", str(h + d * dr), x)
                )

            for b, z in enumerate([x, y]):
                if not number(val(z)):
                    continue
                if fn == "SUM" and val(z) != 0:
                    if (
                        not b
                        and (u + dr > 1048576 or v + dj > 16384)
                        or b
                        and (r <= dr or j <= dj)
                    ):
                        continue
                    other = step(x, -1) if b else step(y, 1)
                    if val(other) != val(z):
                        continue
                    new = step(x, 1 - 2 * b) + ":" + step(y, 1 - 2 * b)
                    yield 2, replace(fn + "(" + new + ")"), z, "SUM_shift"
                else:
                    new = x + ":" + step(y, -1) if b else step(x, 1) + ":" + y
                    yield (1 if fn == "SUM" else 2), replace(
                        fn + "(" + new + ")"
                    ), z, fn + "_edge"
            if fn == "SUM" and 2 <= max(u - r, v - j) <= 100:
                for d in range(1, max(u - r, v - j)):
                    z = step(x, d)
                    if val(z) == 0:
                        yield 1, replace(
                            "SUM("
                            + x
                            + ":"
                            + step(x, d - 1)
                            + ","
                            + step(x, d + 1)
                            + ":"
                            + y
                            + ")"
                        ), z, "SUM_inside"
    for m in re.finditer(r"(?<![<>])(?:>=|<=|>(?!<)|<(?!(?:>|=)))", f):
        yield 2, f[: m.start()] + (m[0][0] if len(m[0]) == 2 else m[0] + "=") + f[
            m.end() :
        ], f, "compare"
    if re.fullmatch("=" + Q + R + "(?:[+-]" + Q + R + ")+", f):
        for m in REF.finditer(f):
            if val(m[1]) == 0:
                b = f[: max(1, m.start() - 1)] + f[m.end() :]
                yield 1, b.replace("=+", "="), m[1], "add"


def coord(k):
    return k.rsplit("!", 1)[1]


def sheet(k):
    return k.rsplit("!", 1)[0]


def sig(f):
    return REF.sub("REF", f).replace(" ", "").upper()


def translate(f, k, l):
    return Translator(f, origin=coord(k)).translate_formula(coord(l))


def propose(t, extra=False):
    s, i, p, targets = t
    w, c = load(p)
    bad, nums = json.loads((D / (i + ".base")).read_text())
    vals = dict(
        zip(
            sorted(k for k, v in c.items() if v.data_type == "f" or number(v.value)),
            nums,
            strict=True,
        )
    )
    if bad:
        return []
    dt = sc.extract_datatable_regions(p.read_bytes())["region_cells"]
    inputs = {
        k: v.value
        for k, v in c.items()
        if number(v.value)
        and k not in dt
        and vals.get(k) == v.value
        and not (1900 <= v.value <= 2100 and int(v.value) == v.value)
    }
    forms = {
        k: v.value
        for k, v in c.items()
        if v.data_type == "f" and isinstance(v.value, str) and k not in dt
    }
    groups = collections.defaultdict(list)
    rows = collections.defaultdict(list)
    for k, f in forms.items():
        groups[sheet(k), sig(f)].append(k)
        rows[sheet(k), c[k].row].append(k)
    explicit = any(
        re.search(r"\bchecks?\b|校验|检查|核对|✓|✗", str(v.value), re.I) or v.comment
        for v in c.values()
    ) or any("check" in a.lower() for a in w.sheetnames)

    def upstream(sn, f):
        q = collections.deque((x, 0) for x in refs(sn, f))
        seen = set()
        while q and len(seen) < 70:
            k, d = q.popleft()
            if k in seen:
                continue
            seen.add(k)
            if k in inputs:
                yield k, d
            elif k in forms and d < 5:
                q.extend((x, d + 1) for x in refs(sheet(k), forms[k]))

    def changes(k):
        if extra:
            x = inputs[k]
            a = c[k]
            if (
                op == 0
                and kind == "IF"
                and not d
                and x == 0
                and re.fullmatch(r"=IF\((" + R + r")<>0,\1,[^,]+\)", f)
                and vals[focus] != 0
            ):
                yield 0.95 * vals[focus], 0, "fallback_95pct"
            if op == 1 and x == 0 and not d:
                if kind == "SUM_inside":
                    side = [
                        vals.get(sheet(k) + "!" + col(j) + str(a.row))
                        for j in [max(1, a.column - 1), a.column + 1]
                    ]
                    if all(number(v) and v for v in side) and max(
                        map(abs, side)
                    ) > 10 * min(map(abs, side)):
                        yield min(map(abs, side)), 1, "smaller_flank"
                if (
                    kind == "SUM_edge"
                    and a.row == c[focus].row - 1
                    and c[focus].column == a.column
                    and abs(vals[focus]) > 1
                ):
                    yield 0.05 * abs(vals[focus]), 1, "subtotal_5pct"
            if op == 2 and kind == "compare" and x and not d:
                for ref in refs(sheet(k), dep):
                    v = vals.get(ref)
                    if number(v) and v != x and 0.7 < v / x < 1.3 and v != -1:
                        yield v, 1, "equality"
            return
        x = inputs[k]
        a = c[k]
        pct = "%" in a.number_format
        if x == 0:
            for along in (True, False):
                near = [
                    inputs[l]
                    for d in range(1, 9)
                    for z in (-d, d)
                    if (
                        l := sheet(k)
                        + "!"
                        + col(max(1, a.column + (z if along else 0)))
                        + str(a.row + (0 if along else z))
                    )
                    in inputs
                    and inputs[l] != 0
                    and c[l].number_format == a.number_format
                    and (not pct or abs(inputs[l]) <= 0.5)
                ]
                if near:
                    y = statistics.median(near[:4])
                    if y and y != -1:
                        yield y, (
                            0
                            if along
                            and len(near) >= 2
                            and min(near) * max(near) > 0
                            and max(map(abs, near)) <= 3 * min(map(abs, near))
                            else 1
                        ), ("row_median" if along else "column_median")
                    if along:
                        return
            if pct:
                yield 0.02, 1, "rate_2pp"
            elif a.number_format == "General":
                yield 1, 1, "unit"
        else:
            for factor in (1.2, 0.8, 1.5, 0.6):
                y = x * factor
                if pct and (y <= -1 or abs(y - x) > 0.15):
                    continue
                yield y, 1, "scale"

    out = {}
    seen = set()
    for k in sorted(forms, key=lambda x: x not in targets):
        focus = k
        f = forms[k]
        sn = sheet(k)
        if not number(vals[k]) or len(f) > 400:
            continue
        for op, b, dep, kind in variants(sn, f, vals):
            b = (
                re.sub(r"\s*([,()+*/<>=-])\s*", r"\1", b)
                if "'" not in b and '"' not in b
                else b
            )
            if b == f or watermark(b) or '""' in b or b.startswith("=+"):
                continue
            peers = groups[sn, sig(f)]
            block = {k: b}
            for l in rows[sn, c[k].row]:
                if l == k or sig(forms[l]) != sig(f):
                    continue
                try:
                    if translate(f, k, l) == forms[l]:
                        block[l] = translate(b, k, l)
                except Exception:
                    pass
            if len(block) > 64:
                block = {k: b}
            for inp, d in itertools.islice(upstream(sn, dep), 6):
                for y, tier, method in changes(inp):
                    if op == 1 and (d or inputs[inp] != 0):
                        tier = 1
                    for edits in [block, {k: b}] if len(block) > 1 else [block]:
                        scope = (
                            "ORIG_4STATE_TARGET"
                            if set(edits) <= set(targets)
                            else (
                                "WORKBOOK_WHOLE_ROW"
                                if len(edits) > 1
                                else "WORKBOOK_SINGLE_CELL"
                            )
                        )
                        peer = bool(set(peers) - set(edits))
                        cue = 2 if explicit else 1 if peer or len(edits) == 1 else 0
                        h = (tuple(sorted(edits.items())), inp, y, op)
                        if h in seen:
                            continue
                        seen.add(h)
                        row = (
                            op,
                            k,
                            edits,
                            inp,
                            inputs[inp],
                            y,
                            scope,
                            tier,
                            cue,
                            peer,
                            kind,
                            method,
                            d,
                        )
                        bucket = out.setdefault((op, scope), [])
                        if len(bucket) < 900:
                            bucket.append(row)
    result = []
    for bucket in out.values():
        bucket.sort(key=lambda x: (x[7], x[8], x[12], x[11] == "scale"))
        by = collections.defaultdict(list)
        for a in bucket:
            by[tuple(sorted(a[2].items()))].append(a)
        result.extend(
            itertools.islice(
                (
                    x
                    for layer in itertools.zip_longest(*by.values())
                    for x in layer
                    if x
                ),
                40,
            )
        )
    return result


def digest(x):
    return hashlib.sha256(json.dumps(x, sort_keys=True).encode()).hexdigest()[:16]


def uno(f):
    return "".join(
        x if x.startswith(("'", '"')) else x.replace("!", ".").replace(",", ";")
        for x in re.split(r"""('[^']*'|"[^"]*")""", f)
    )


def supplement(t):
    return check(t, True)


def check(t, extra=False):
    s, i, p, targets = t
    path = D / (i + (".extra" if extra else ".json"))
    if path.exists():
        return
    proposals = propose(t, extra)
    bad = json.loads((D / (i + ".base")).read_text())[0]
    passed = []
    hidden = 0
    if proposals:
        raw = p.read_bytes()

        def run(jobs):
            read = set().union(*(set(a[0]) for a in jobs))
            ranges = {}
            for k in read:
                r, j = rc(coord(k))
                u, v = ranges.get(sheet(k), (0, 0))
                ranges[sheet(k)] = max(u, r), max(v, j)
            ranges = {sn: ["A1:" + col(j) + str(r)] for sn, (r, j) in ranges.items()}
            return sc.run_lo_dual_process(
                {"x": raw},
                [("x", a[1]) for a in jobs],
                ranges,
                sorted(read),
                [],
                timeout=900,
            )[0]["rows"]

        def patch(e):
            return {k: uno(v) for k, v in e.items()}

        uniq = {digest(a[2]): a[2] for a in proposals}
        b0, *bs = run([({}, {})] + [(e, patch(e)) for e in uniq.values()])

        def diff(a, b, e):
            if (
                any(a[1].values())
                or any(b[1].values())
                or not all(number(z[0][k]) for k in e for z in (a, b))
            ):
                return None
            return {k: abs(a[0][k] - b[0][k]) for k in e}

        keep = {}
        for h, b1 in zip(uniq, bs):
            gap = diff(b0, b1, uniq[h])
            if gap and max(gap.values()) <= 1e-9:
                keep[h] = (gap, b1)
        jobs = []
        active = []
        for a in proposals:
            e = a[2]
            x = {a[3]: a[5]}
            if digest(e) in keep:
                jobs.extend([(e, x), (e, x | patch(e))])
                active.append(a)
        hidden = len(active)
        for j in range(0, len(active), 35):
            aa = active[j : j + 35]
            rr = run(jobs[2 * j : 2 * (j + len(aa))])
            for a, a0, a1 in zip(aa, rr[::2], rr[1::2]):
                op, k, e, inp, x, y, scope, tier, cue, peer, kind, method, d = a
                gap = diff(a0, a1, e)
                if not gap or gap[k] <= 1e-4:
                    continue
                bg, b1 = keep[digest(e)]
                passed.append(
                    dict(
                        source=s,
                        task=i,
                        candidate=i + "-" + digest(a),
                        operator=OPS[op],
                        scope=scope,
                        realism_tier=TIERS[tier],
                        cue_level=CUES[cue],
                        peer=int(peer),
                        rule=kind,
                        method=method,
                        depth=d,
                        width=len(e),
                        exposed_cells=sum(v > 1e-4 for v in gap.values()),
                        old=x,
                        new=y,
                        hidden_max=max(bg.values()),
                        exposed_gap=gap[k],
                        gold_B=b0[0][k],
                        bug_B=b1[0][k],
                        gold_A=a0[0][k],
                        bug_A=a1[0][k],
                        patch_hash=digest(e),
                        input_hash=digest(inp),
                        target_hash=digest(k),
                        dual_equal=1,
                    )
                )
    path.write_text(json.dumps([len(proposals), hidden, bad, passed]))
    print(i, len(proposals), hidden, len(passed), flush=True)


TIERS.append("ACTIVE_PLAUSIBLE")


def algebra(t):
    s, i, p, targets = t
    bad, nums = json.loads((D / (i + ".base")).read_text())
    if bad:
        return []
    w, c = load(p)
    vals = dict(
        zip(
            sorted(k for k, v in c.items() if v.data_type == "f" or number(v.value)),
            nums,
            strict=True,
        )
    )
    dt = sc.extract_datatable_regions(p.read_bytes())["region_cells"]
    inputs = {
        k: v.value
        for k, v in c.items()
        if number(v.value)
        and k not in dt
        and vals.get(k) == v.value
        and not (1900 <= v.value <= 2100 and int(v.value) == v.value)
    }
    forms = {
        k: v.value
        for k, v in c.items()
        if v.data_type == "f" and isinstance(v.value, str) and k not in dt
    }
    groups = collections.defaultdict(list)
    for k, f in forms.items():
        groups[sheet(k), sig(f)].append(k)
    explicit = any(
        re.search(r"\bchecks?\b|校验|检查|核对|✓|✗", str(v.value), re.I) or v.comment
        for v in c.values()
    ) or any("check" in a.lower() for a in w.sheetnames)
    buf = collections.defaultdict(dict)

    def emit(op, bug, inp, b, kind):
        x = inputs.get(inp)
        if x is None or not number(b) or watermark(bug) or bug == f or b == -1:
            return
        if b and (not x or not 0.5 <= b / x <= 2):
            return
        if b == x and op != 3:
            return
        y = x if b != x else (1.1 if b else 0.03)
        label = " ".join(
            str(z.value)
            for z in w[sheet(inp)][c[inp].row][: min(c[inp].column - 1, 8)]
            if z.data_type == "s"
        ).lower()
        pct = "%" in c[inp].number_format
        tier = 2 if b == 0 else 1
        method = (
            "ACTIVE_ZERO" if op == 1 else "ACTIVE_IDENTITY" if op == 3 else "ACTIVE_TIE"
        )
        if op == 1 and re.search(
            r"bonus|optional|other income|other expense|dividend|buyback|repurchase|acquisition|change in |drawdown|prepayment|short.term debt|short.term borrow|deferred tax|impairment|extraordinary",
            label,
        ):
            tier = 3
        if (
            op == 3
            and b == 0
            and abs(x) <= 0.25
            and (
                pct
                or re.search(
                    r"growth|discount|inflation|increase|margin|escalat", label
                )
            )
        ):
            tier = 3
        if (
            op == 3
            and b == 1
            and 0.8 <= x <= 1.2
            and not pct
            and re.search(r"factor|multiple|exchange|fx rate", label)
        ):
            tier = 3
        if op == 4 and 0.8 <= b / x <= 1.2:
            tier = 3
        if b == x:
            tier = 0 if pct and b == 0 and "growth" in label else 1
            method = "DEFAULT_IDENTITY"
        peers = groups[sheet(k), sig(forms[k])]
        block = {k: bug}
        for l in peers[:100]:
            if c[k].row != c[l].row:
                continue
            try:
                if (
                    translate(forms[k], k, l) == forms[l]
                    and translate(bug, k, l) == bug
                ):
                    block[l] = bug
            except Exception:
                pass
        for e in [block, {k: bug}] if len(block) > 1 else [block]:
            scope = (
                "ORIG_4STATE_TARGET"
                if set(e) <= set(targets)
                else "WORKBOOK_WHOLE_ROW" if len(e) > 1 else "WORKBOOK_SINGLE_CELL"
            )
            peer = bool(set(peers) - set(e))
            cue = 2 if explicit else 1 if peer or len(e) == 1 else 0
            row = (op, k, e, inp, b, y, scope, tier, cue, peer, kind, method, 0)
            buf[op, scope, tier][digest(row)] = row

    for k in sorted(forms, key=lambda x: x not in targets):
        f = forms[k].strip().replace("=+", "=", 1)
        sn = sheet(k)
        if not number(vals[k]) or len(f) > 240:
            continue
        for m in REF.finditer(f):
            if m[2]:
                continue
            inp = key(sn, m[1])
            if inp not in inputs:
                continue
            l, r = m.span()
            prev = f[l - 1]
            nxt = f[r : r + 1]
            if prev in "+-" and nxt in ("", "+", "-") and "(" not in f and ")" not in f:
                emit(1, f[: l - 1] + f[r:], inp, 0, "drop_add")
            if l == 1 and nxt in ("+", "-") and "(" not in f:
                emit(1, ("=" + f[r:]).replace("=+", "="), inp, 0, "drop_first")
            if prev in "*/" and nxt in ("", "*", "/", "+", "-", ")"):
                emit(3, f[: l - 1] + f[r:], inp, 1, "factor")
            if l == 1 and nxt == "*":
                emit(3, "=" + f[r + 1 :], inp, 1, "factor")
            if (
                f[max(0, l - 4) : l] in ("*(1-", "*(1+", "/(1+", "/(1-")
                and nxt == ")"
                and f[r + 1 : r + 2] != "^"
            ):
                emit(3, f[: l - 4] + f[r + 1 :], inp, 0, "rate")
        for m in re.finditer(r"\b(SUM|AVERAGE|MIN|MAX)\(", f):
            fn = m[1]
            a, end = splitargs(f, m.end())
            if not a:
                continue
            ks = list(refs(sn, ",".join(a)))
            if not ks or len(ks) > 100:
                continue
            for j, inp in enumerate(ks):
                if inp not in inputs or not inputs[inp]:
                    continue
                if len(a) == len(ks) > 1 and all(re.fullmatch(Q + R, x) for x in a):
                    new = ",".join(a[:j] + a[j + 1 :])
                elif (
                    len(a) == 1
                    and re.fullmatch(R + ":" + R, a[0])
                    and len(ks) > 1
                    and j in (0, len(ks) - 1)
                ):
                    x, y = a[0].split(":")
                    if (
                        rc(coord(ks[0]))[0] != rc(coord(ks[-1]))[0]
                        and rc(coord(ks[0]))[1] != rc(coord(ks[-1]))[1]
                    ):
                        continue

                    def adjust(x, l):
                        return re.sub(
                            r"[A-Z]+",
                            col(rc(coord(l))[1]),
                            re.sub(r"\d+", str(rc(coord(l))[0]), x),
                        )

                    new = (
                        x + ":" + adjust(y, ks[-2]) if j else adjust(x, ks[1]) + ":" + y
                    )
                else:
                    continue
                bug = f[: m.end()] + new + f[end - 1 :]
                if fn == "SUM":
                    emit(1, bug, inp, 0, "sum_drop")
                else:
                    other = [
                        vals.get(l) for l in ks if l != inp and number(vals.get(l))
                    ]
                    if other:
                        emit(
                            4,
                            bug,
                            inp,
                            {"AVERAGE": statistics.mean, "MAX": max, "MIN": min}[fn](
                                other
                            ),
                            fn + "_tie",
                        )
    return [a for v in buf.values() for a in list(v.values())[:8]]


def active(t):
    s, i, p, targets = t
    path = D / (i + ".active")
    if path.exists():
        return
    proposals = algebra(t)
    passed = []
    hidden = 0
    raw = p.read_bytes()
    for j in range(0, len(proposals), 25):
        part = proposals[j : j + 25]
        jobs = []
        read = set()
        for op, k, e, inp, b, y, *_ in part:
            read.update(e)
            patch = {l: uno(f) for l, f in e.items()}
            for value in [b, y]:
                jobs.extend([("x", {inp: value}), ("x", {inp: value} | patch)])
        ranges = {}
        for l in read:
            r, h = rc(coord(l))
            u, v = ranges.get(sheet(l), (0, 0))
            ranges[sheet(l)] = max(u, r), max(v, h)
        ranges = {sn: ["A1:" + col(h) + str(r)] for sn, (r, h) in ranges.items()}
        rr = sc.run_lo_dual_process(
            {"x": raw}, jobs, ranges, sorted(read), [], timeout=900
        )[0]["rows"]
        for a, b0, b1, a0, a1 in zip(part, rr[::4], rr[1::4], rr[2::4], rr[3::4]):
            op, k, e, inp, x, y, scope, tier, cue, peer, kind, method, d = a
            if any(
                any(r[1].values()) or not all(number(r[0][l]) for l in e)
                for r in [b0, b1, a0, a1]
            ):
                continue
            bg = {l: abs(b0[0][l] - b1[0][l]) for l in e}
            if max(bg.values()) > 1e-9:
                continue
            hidden += 1
            gap = {l: abs(a0[0][l] - a1[0][l]) for l in e}
            if gap[k] <= 1e-4:
                continue
            passed.append(
                dict(
                    source=s,
                    task=i,
                    candidate=i + "-" + digest(a),
                    operator=OPS[op],
                    scope=scope,
                    realism_tier=TIERS[tier],
                    cue_level=CUES[cue],
                    peer=int(peer),
                    rule=kind,
                    method=method,
                    depth=d,
                    width=len(e),
                    exposed_cells=sum(v > 1e-4 for v in gap.values()),
                    old=x,
                    new=y,
                    hidden_max=max(bg.values()),
                    exposed_gap=gap[k],
                    gold_B=b0[0][k],
                    bug_B=b1[0][k],
                    gold_A=a0[0][k],
                    bug_A=a1[0][k],
                    patch_hash=digest(e),
                    input_hash=digest(inp),
                    target_hash=digest(k),
                    dual_equal=1,
                )
            )
    path.write_text(json.dumps([len(proposals), hidden, False, passed]))
    print(i, len(proposals), hidden, len(passed), flush=True)


def audit_task(t):
    s, i, p, ts = t
    w, c = load(p)
    out = []
    n = h = 0
    for ext, fn in [
        (".json", lambda: propose(t)),
        (".extra", lambda: propose(t, True)),
        (".active", lambda: algebra(t)),
    ]:
        count, hid, bad, z = json.loads((D / (i + ext)).read_text())
        n += count
        h += hid
        if not z:
            continue
        plan = {i + "-" + digest(a): a for a in fn()}
        for a in z:
            item = plan[a["candidate"]]
            op, k, e, inp, b, y, scope, tier, cue, peer, kind, method, d = item
            assert digest(e) == a["patch_hash"] and all(
                not watermark(f) for f in e.values()
            )
            if kind.startswith(("AVERAGE_", "MIN_", "MAX_")):
                op = 4
            label = " ".join(
                str(v.value) for v in w[sheet(inp)][c[inp].row] if v.data_type == "s"
            ).lower()
            # Business review of observed labels. Do not interpret an unlabelled zero as optional.
            reason = "rule_screen"
            if method == "unit" and "new company resta" in label and op == 1 and not d:
                tier = 0
                reason = "one_new_unit"
            if (
                method == "smaller_flank"
                and s == "WTM"
                and c[inp].row > 3
                and "loss" in str(w[sheet(inp)].cell(3, c[inp].column).value).lower()
            ):
                tier = 0
                reason = "adjacent_loss_proxy"
            if method == "subtotal_5pct" and "change in net working" in label:
                tier = 0
                reason = "working_capital_sensitivity"
            if (
                method == "scale"
                and abs(y / b - 1) <= 0.201
                and (
                    "debt term" in label
                    or "debt paydown" in label
                    or kind in ("MIN_edge", "MAX_edge")
                    and s == "MIT_L2"
                )
            ):
                tier = 0
                reason = "term_or_ratio_sensitivity"
            if method == "equality" and "holding period" in label and y == int(y):
                tier = 0
                reason = "whole_year_horizon"
            if method == "ACTIVE_IDENTITY" and "payment frequency" in label:
                tier = 3
                reason = "annual_vs_semiannual"
            if (
                method == "ACTIVE_IDENTITY"
                and b == 0
                and ("tax rate" in label or s == "SB2V" and "/(1+" in c[k].value)
            ):
                tier = 2
                reason = "tax_or_linked_zero"
            if method == "ACTIVE_ZERO" and s == "MIT_R1" and i == "T16":
                tier = 2
                reason = "project_label_insufficient"
            if (
                method == "scale"
                and ("toggle" in label or "scenario" in label)
                and y != int(y)
            ):
                reason = "invalid_discrete_stress"
            if method == "column_median":
                reason = "cross_item_scale_unverified"
            if (
                method == "fallback_95pct"
                or "0 = " in label
                or s == "WTM"
                and i == "T57"
            ):
                cue = 2
            # A singleton without a measured peer stays in the conservative risk bucket.
            a.update(
                operator=OPS[op],
                realism_tier=TIERS[tier],
                cue_level=CUES[cue],
                audit=reason,
                default_input=c[inp].value,
                input_B=b,
                input_A=y,
                orig_overlap=len(set(ts) & set(e)),
                syntax_clean=int(not any(f.startswith("=+") for f in e.values())),
                origin=ext[1:],
            )
            del a["old"], a["new"]
            assert a["default_input"] in (b, y)
            out.append(a)
    (D / (i + ".audit")).write_text(json.dumps([n, h, out]))


SOURCES = {"MIT_R1": 26, "MIT_L2": 8, "SB2V": 15, "WTM": 10}


def write(name, rows):
    with (D / name).open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=rows[0])
        w.writeheader()
        w.writerows(rows)


def count(rows):
    return len({a["task"] for a in rows})


def eligible(a):
    return a["realism_tier"] in (TIERS[0], TIERS[3]) and int(a["syntax_clean"])


def matrix(z):
    for s, op, tier, cue in itertools.product(SOURCES, OPS, TIERS, CUES):
        g = [
            a
            for a in z
            if (a["source"], a["operator"], a["realism_tier"], a["cue_level"])
            == (s, op, tier, cue)
        ]
        yield dict(
            source=s,
            operator=op,
            realism_tier=tier,
            cue_level=cue,
            total=SOURCES[s],
            covered=count(g),
            coverage=count(g) / SOURCES[s],
            pairs=len(g),
            original=count([a for a in g if a["scope"].startswith("ORIG")]),
            whole_row=count([a for a in g if a["scope"].endswith("ROW")]),
            single=count([a for a in g if a["scope"].endswith("CELL")]),
        )


def rank(a):
    return (
        [
            "STRICT_NATURAL",
            "ACTIVE_PLAUSIBLE",
            "MODERATE_STRESS",
            "FORCED_ZERO_CONTROL",
        ].index(a["realism_tier"]),
        -int(a["syntax_clean"]),
        CUES.index(a["cue_level"]),
        not a["scope"].startswith("ORIG"),
        -int(a["width"]),
        a["candidate"],
    )


def pick(z):
    selections = [
        (
            "T03",
            "fallback_95pct",
            "回退分支",
            "报告值从零改为回退估算的 95%，说明文字提示了零的含义。",
        ),
        ("T21", "ACTIVE_ZERO", "可选收入", "其他收入从零恢复到原额，属于主动隐藏。"),
        ("T32", "ACTIVE_IDENTITY", "支付频率", "年付改回半年付，漏乘频率因子才显现。"),
        (
            "T31",
            "MIN_edge",
            "极值范围",
            "缩短最小值区间，改变样本输入使被删端点成为极值。",
        ),
        (
            "T35",
            "one_new_unit",
            "新增网点",
            "默认零新增，改为新增一家。同步处理同构公式块。",
        ),
        (
            "T39",
            "working_capital_sensitivity",
            "原目标营运资金",
            "以小计绝对值的 5% 模拟营运资金变动，保留原目标子集。",
        ),
        (
            "T44",
            "whole_year_horizon",
            "持有期边界",
            "持有期从五年调至六年，严格和非严格比较在临界年分离。",
        ),
        (
            "T59",
            "smaller_flank",
            "损耗项",
            "采用同行相邻估算损耗的量级，其他行仍保留正确求和。",
        ),
        (
            "T52",
            "ACTIVE_ZERO",
            "工资反例",
            "将原本非零的工资清零才能隐藏，只作强制对照。",
        ),
    ]
    for i, token, name, note in selections:
        yield min(
            (
                a
                for a in z
                if a["task"] == i and token in [a["audit"], a["method"], a["rule"]]
            ),
            key=rank,
        ), name, note


def probes(t, a):
    s, i, p, ts = t
    plans = (
        algebra(t) if a["origin"] == "active" else propose(t, a["origin"] == "extra")
    )
    row = next(x for x in plans if i + "-" + digest(x) == a["candidate"])
    _, k, e, inp, b, y, *_ = row
    assert digest(e) == a["patch_hash"]
    jobs = []
    for value in [y, b]:
        x = {} if value == a["default_input"] else {inp: value}
        jobs.extend([("x", x), ("x", x | {l: uno(f) for l, f in e.items()})])
    rr = sc.run_lo_dual_process(
        {"x": p.read_bytes()}, jobs, sc.workbook_ranges(p.read_bytes()), sorted(e), []
    )[0]["rows"]
    assert not any(any(r[1].values()) for r in rr)
    values = [r[0][k] for r in rr]
    assert values == [a[x] for x in ("gold_A", "bug_A", "gold_B", "bug_B")]
    assert all(not watermark(f) and watermark("=(" + f[1:] + ")") for f in e.values())
    return dict(
        candidate=a["candidate"],
        tampered_B=values[:2],
        tampered_A=values[2:],
        watermark_caught=len(e),
        patch_hash=digest(e),
    )


def publish():
    z = []
    summary = []
    tt = list(tasks())
    for s, i, p, ts in tt:
        n, h, rows = json.loads((D / (i + ".audit")).read_text())
        bad = json.loads((D / (i + ".base")).read_text())[0]
        for a in rows:
            if (
                a["operator"] == OPS[1]
                and a["realism_tier"] == TIERS[0]
                and a["input_B"] != 0
            ):
                a["realism_tier"] = TIERS[1]
        rows.sort(key=rank)
        z.extend(rows)
        good = [a for a in rows if eligible(a)]
        orig = [a for a in good if a["scope"].startswith("ORIG")]
        best = rows[0] if rows else {}
        summary.append(
            dict(
                source=s,
                task=i,
                gold_sha256=src.sha(p.read_bytes()),
                targets=len(ts),
                targets_hash=digest(ts),
                tested=n,
                hidden=h,
                passed=len(rows),
                strict=sum(a["realism_tier"] == TIERS[0] for a in rows),
                active=sum(a["realism_tier"] == TIERS[3] for a in rows),
                eligible=len(good),
                eligible_original=len(orig),
                eligible_new=len(good) - len(orig),
                eligible_zero_cue=sum(a["cue_level"] == CUES[0] for a in good),
                best=best.get("candidate", ""),
                operator=best.get("operator", ""),
                scope=best.get("scope", ""),
                tier=best.get("realism_tier", ""),
                cue=best.get("cue_level", ""),
                status=(
                    "baseline_error"
                    if bad
                    else (
                        "eligible"
                        if good
                        else (
                            "stress_or_control_only"
                            if rows
                            else "no_valid_pair" if n else "no_proposal"
                        )
                    )
                ),
            )
        )
    write("p150_all_candidates.csv", z)
    write("p150_59tasks_feasibility.csv", summary)
    write("p150_summary_by_source_and_op.csv", list(matrix(z)))
    cards = list(pick(z))
    evidence = [probes(tt[int(a["task"][1:]) - 1], a) for a, _, _ in cards]
    report(z, summary, cards)
    files = sorted(D.glob("p150_*.csv")) + [D / "p150_feasibility_report.md"]
    (D / "evidence.json").write_text(
        json.dumps(
            dict(
                probes=evidence,
                hashes={p.name: src.sha(p.read_bytes()) for p in files},
                lo="7.3.7.2",
                new_calls=0,
            ),
            indent=2,
        )
    )


def report(z, summary, cards):
    good = [a for a in z if eligible(a)]
    lines = [
        "# P150｜五类显隐算子离线可行性",
        "",
        f"59 组中 {count(good)} 组有严格自然或主动合理配对，原目标仅 T39（严格自然）与 T45（主动调平均值）两组，均只命中原目标子集。允许改选目标显著增加覆盖，但严格自然且通过局部线索筛查的仅 T35–T39，均来自同一个底稿簇。WTM 的自然命中仍有邻行答案。不能据此声称跨来源无泄题，更未验证模型难度。",
        "",
        "|来源|严格自然|主动合理|两者并集|其中原目标|其中另选目标|严格且零局部线索|含压力和对照的数值上限|",
        "|---|---|---|---|---|---|---|---|",
    ]
    for s, den in list(SOURCES.items()) + [("MIT", 34), ("全部", 59)]:
        q = [a for a in z if s == "全部" or a["source"].startswith(s)]
        g = [a for a in q if eligible(a)]
        strict = [a for a in g if a["realism_tier"] == TIERS[0]]

        def fmt(x):
            return f"{count(x)}/{den} ({count(x)/den:.1%})"

        lines.append(
            "|"
            + s
            + "|"
            + "|".join(
                map(
                    fmt,
                    [
                        strict,
                        [a for a in g if a["realism_tier"] == TIERS[3]],
                        g,
                        [a for a in g if a["scope"].startswith("ORIG")],
                        [a for a in g if not a["scope"].startswith("ORIG")],
                        [a for a in strict if a["cue_level"] == CUES[0]],
                        q,
                    ],
                )
            )
            + "|"
        )
    lines += [
        "",
        "按冻结任务组去重，各列可重叠。MIT_R1 的 26 组来自 13 个家族，SB2V 的 15 组来自 3 个簇。T01–26、27–34、35–49、50–59 按 P96 清单顺序映射，逐一核验 H 态金标哈希与目标，未使用受损 U 态。",
        "",
        "## 搜索和失败",
        "",
        f'共检验 {sum(a["tested"] for a in summary)} 个提案，{sum(a["hidden"] for a in summary)} 个通过隐藏筛查，{len(z)} 个通过两环境，{len(good)} 个进入合理并集。T20、T26 默认重算报错，仍计入分母。无提案或未通过不表示数学上不可能。扫描每个底稿的全部公式，生成器只支持可解析的常见形式。依赖追溯最多 5 层、70 节点、6 个输入，基础和补充分轮每算子每范围最多 40 个，主动轮每算子每范围每初筛等级最多 8 个。未生成完整八份工作簿或调用模型。',
        "",
        "OP1 剥离条件或保护分支，OP2 漏加零项，OP3 改比较、查找或移动求和边界，OP4 漏乘因子或增长折扣项，OP5 缩减统计范围或主动调平。严格自然要求 B 为默认值，按同行中位数、业务单位、合理年限或相邻损耗等定标。主动合理含可选项归零、频率或增长单位元、近邻调平。压力层单列跨科目估值、未核实倍率和离散编号异常，强制对照含正常工资、收入和无充分依据的零税率。二者均不计入合理覆盖。T51 有一条多余前导加号，仅留在数值明细。",
        "",
        "每个配对在两个独立 LO 7.3.7.2 进程校验，同一目标块和错误公式，全部改写格 B 差值至多 1e-9，锚点 A 差值大于 1e-4，四个状态全簿无公式报错。块内不要求每格都暴露，详见 exposed_cells。ORIG 指改写集包含于原目标，整行指同行平移同构块，其余为单格。",
        "",
        f'合理候选中 {sum(a["peer"] for a in good)} 条在同页保留同构式，peer=1 可直接筛出，含 T39、T44、T59。明文或批注优先标 EXPLICIT_TEXT_CUE。单格不推定安全，PEER_ROW_CUE 中 {sum(not a["peer"] and a["cue_level"]==CUES[1] for a in good)} 条合理候选未检出精确同构式，仅属保守风险标记。ZERO_LOCAL_CUE 要求同行块同步、同页无剩余同构式且未命中明文规则，不能排除语义提示。',
        "",
        "## 九个复核案例",
        "",
    ]
    for a, name, note in cards:
        lines += [
            f'**{a["task"]} · {a["source"]} · {name}（{a["operator"][:3]}）**  ',
            f'{note} B→A 输入 {a["input_B"]:.7g}→{a["input_A"]:.7g}，隐藏最大差 {a["hidden_max"]:.3g}，暴露差 {a["exposed_gap"]:.7g}。{a["realism_tier"]} / {a["cue_level"]} / {a["scope"]}，编号 `{a["candidate"]}`。',
            "",
        ]
    lines += [
        "## 复核",
        "",
        "运行 `python -B universal_visibility_scanner.py` 可重建全部结果。九例另用双进程交换环境重算，B 改用 A 后隐藏失效，A 改用 B 后暴露失效，给真实错误公式加外括号均被捕获。只读 `python -B verify_p150.py` 核对哈希、全表阈值、矩阵、探针记录、隐私和进程，不启动 LO。new_calls=0。",
    ]
    (D / "p150_feasibility_report.md").write_text("\n".join(lines) + "\n")


def cleanup():
    for ext in ("base", "json", "extra", "active", "audit"):
        for p in D.glob("T[0-9][0-9]." + ext):
            p.unlink()


if __name__ == "__main__":
    cleanup()
    for fn in (baseline, check, supplement, active, audit_task):
        pool(fn)
    publish()
    cleanup()
