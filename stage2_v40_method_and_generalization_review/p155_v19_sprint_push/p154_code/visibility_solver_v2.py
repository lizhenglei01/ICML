"""Visibility search receives F and G only. A budget unit is one paired F,G trial."""

from foundation import *
import statistics as st, random, operator, functools
from openpyxl.formula.tokenizer import Tokenizer

METHODS = ("RANDOM", "HEURISTIC_5RULE", "OURS_V2")
FAIL = "UNSOLVABLE_WITHIN_BUDGET"
TIERS = ["STRICT_NATURAL", "ACTIVE_PLAUSIBLE", "MODERATE_STRESS"]


def refs(sn, f, w=None):
    """Local replacement for the historical scanner's 180-cell range cap."""
    for m in REF.finditer(f):
        first = key(sn, m[1])
        if not m[2]:
            yield first
            continue
        tab, cell = first.rsplit("!", 1)
        r, c = rc(cell)
        end = m[2].replace("$", "")
        h, j = rc(end)
        last = tab + "!" + end
        yield first
        if first == last:
            continue
        yield last
        r, h = sorted((r, h))
        c, j = sorted((c, j))
        if (h - r + 1) * (j - c + 1) > 100000 and w is not None:
            # All populated cells, including every interior nonzero and boundary.
            for k, a in w.c.items():
                if (
                    sheet(k) == tab
                    and r <= a.row <= h
                    and c <= a.column <= j
                    and k not in (first, last)
                ):
                    yield k
            continue
        for y in range(r, h + 1):
            for x in range(c, j + 1):
                k = tab + "!" + col(x) + str(y)
                if k not in (first, last):
                    yield k


def dep(k, f, w=None):
    return list(refs(sheet(k), re.sub('"[^"]*"', "", f), w))


def difference(F, G, w=None):
    for k in F:
        a, b = map(lambda f: collections.Counter(dep(k, f, w)), [F[k], G[k]])
        yield k, list((a - b).elements()), list((b - a).elements())


class Book:
    def __init__(self, t):
        if isinstance(t, (str, Path)):
            t = ("", None, Path(t), [], None)
        self.t = t
        s, i, p, ts, q = t
        self.raw = p.read_bytes()
        self.hash = sha(self.raw)
        self.w, self.c = u.load(p)
        self.bad = ""
        if i is None:
            keys = numeric_keys(self.c)
            try:
                r = dual({"book": self.raw}, [("book", {})], keys)[0]
            except RuntimeError as e:
                if "dual-process non-determinism" not in str(e):
                    raise
                self.bad = "NONDETERMINISTIC"
                return
            b = any(r[1].values())
            nums = [r[0][k] if number(r[0][k]) else None for k in keys]
        else:
            if not (W / (i + ".base")).exists():
                self.bad = "NONDETERMINISTIC"
                return
            h, b, nums = json.loads((W / (i + ".base")).read_text())
            assert h == self.hash
        self.vals = dict(zip(numeric_keys(self.c), nums, strict=True))
        if b:
            self.bad = "BASELINE_ERROR"
        self.forms = {}
        self.inputs = {}
        self.peers = collections.defaultdict(set)
        self.bounds = {}
        self.explicit = any("check" in s.lower() for s in self.w.sheetnames)
        dt = sc.extract_datatable_regions(self.raw)["region_cells"]
        for k, a in self.c.items():
            x = a.value
            if a.comment or re.search(
                r"\bchecks?\b|校验|检查|核对|weekly results|required totals|does not meet|✓|✗|\b0\s*=\s*\w",
                str(x),
                re.I,
            ):
                self.explicit = True
            if k in dt:
                continue
            if a.data_type == "f" and type(x) == str:
                self.forms[k] = x
                self.peers[sheet(k), sig(x)].add(k)
            elif (
                number(x)
                and self.vals.get(k) == x
                and not (1900 <= x <= 2100 and x == int(x))
                and not a.is_date
            ):
                self.inputs[k] = x
        self.labels = {}
        for k, x in list(self.inputs.items()):
            a = self.c[k]
            r, j = a.row, a.column
            sn = sheet(k)

            def cell(y, h):
                return self.c.get(sn + "!" + col(h) + str(y))

            def label(seq):
                return " ".join(
                    str(v.value).lower() for v in seq if v and v.data_type == "s"
                )[:140]

            row = label(cell(r, h) for h in range(1, min(j, 8)))
            head = re.sub(
                r"\b(?:year|month|quarter|period)\s*#?\s*\d+\b",
                "",
                label(cell(y, j) for y in range(1, min(r, 7))),
            )
            self.labels[k] = row
            duration = (
                re.search(
                    r"\b(term|tenor|life|duration|maturity|number of periods)\b", row
                )
                and not re.search("long.term|short.term|rate|premium|growth", row)
                and 1 <= x <= 360
            )
            seq = False
            if x == int(x):
                for dr, dj in [(1, 0), (0, 1)]:
                    run = [
                        (
                            getattr(cell(r + dr * l, j + dj * l), "value", None)
                            if min(r + dr * l, j + dj * l) > 0
                            else None
                        )
                        for l in range(-2, 3)
                    ]
                    seq |= any(
                        all(number(y) for y in chunk)
                        and chunk[0] + 2 == chunk[1] + 1 == chunk[2]
                        for l in range(3)
                        for chunk in [run[l : l + 3]]
                    )
            if (
                seq
                or re.search(
                    r"\b(id|identifier|serial|code|index|date|zip|phone|account no|period|year|month|quarter|scenario|rank|number of periods)\b|编号|年份|期数",
                    (
                        (row + " " + head)
                        if not duration
                        else re.sub(r"\b(?:period|month|year|quarter)\b", "", row)
                    ),
                )
                or abs(x) > 1e12
            ):
                del self.inputs[k]

    def upstream(self, roots):
        seen = set()
        q = collections.deque((x, 0) for x in roots)
        out = []
        while q:
            k, d = q.popleft()
            if k in seen:
                continue
            seen.add(k)
            if k in self.inputs:
                out.append(k)
            elif k in self.forms:
                q.extend((z, d + 1) for z in dep(k, self.forms[k], self))
        return out

    def bound(self, k):
        if k not in self.bounds:
            self.bounds[k] = PlausibleBounds(self, k)
        return self.bounds[k]


class PlausibleBounds:
    def __init__(self, w, k):
        a = w.c[k]
        x = self.x = w.inputs[k]
        label = w.labels[k]
        self.pct = "%" in a.number_format or bool(
            re.search(r"growth|inflation|discount rate|interest rate|margin", label)
            and abs(x) < 1
        )
        self.discrete = bool(
            re.search(
                r"frequency|count|units|employees|stores|restaurants|headcount|quantity|shares outstanding",
                label,
            )
        ) and x == int(x)
        self.optional = not re.search(
            "salar|wage|payroll|revenue|sales|income|工资|薪酬|收入", label
        ) and bool(
            re.search(
                "bonus|optional|other expense|buyback|repurchase|dividend|change in |impairment|prepayment|extraordinary",
                label,
            )
        )
        self.duration = bool(
            re.search(
                r"\b(term|tenor|life|duration|maturity|number of periods)\b", label
            )
            and not re.search("long.term|short.term|rate|premium|growth", label)
            and 1 <= x <= 360
        )
        self.discrete |= self.duration and x == int(x)
        self.rate = (
            self.pct
            and abs(x) <= 0.35
            and bool(
                re.search("growth|margin|inflation|escalat|increase|增速|利润率", label)
            )
        )
        self.reported = x == 0 and bool(
            re.search(r"reported.*(?:not tagged|missing)", label)
        )
        self.binary = (
            x in (0, 1)
            and bool(
                re.search(
                    r"\b(flag|switch|toggle|yes/no|binary|indicator)\b|开关", label
                )
            )
            and not re.search(
                "salar|wage|payroll|revenue|sales|income|工资|薪酬|收入", label
            )
        )
        self.veto = not self.binary and bool(
            re.search(
                r"\b(weights?|flag|switch|toggle|dummy|yes/no|binary|indicator)\b|[?？]",
                label,
            )
        )
        self.near = []
        for horizontal in (True, False):
            vals = []
            for d in range(1, 10):
                for l in (-d, d):
                    r, j = a.row + (0 if horizontal else l), a.column + (
                        l if horizontal else 0
                    )
                    if min(r, j) < 1:
                        continue
                    b = sheet(k) + "!" + col(j) + str(r)
                    if w.inputs.get(b) and a.number_format == w.c[b].number_format:
                        vals.append(w.inputs[b])
            if vals:
                self.near = vals[:6]
                break
        self.row = horizontal and bool(self.near)
        self.median = st.median(self.near) if self.near else 0
        scale = abs(self.median) or (0.02 if self.pct else 1)
        if x:
            self.lo, self.hi = sorted((0.5 * x, 1.5 * x))
            if self.rate or self.optional:
                self.lo = min(0, self.lo)
                self.hi = max(0, self.hi)
        else:
            self.lo, self.hi = sorted((0, 1.5 * scale * (-1 if self.median < 0 else 1)))
        if self.pct and not x:
            self.hi = max(0.02, self.hi)
        if self.pct:
            self.lo = max(-0.95, x - 0.15, self.lo)
            self.hi = min(1, x + 0.15, self.hi)
        if self.duration:
            self.lo, self.hi = max(1, 0.4 * x), 1.3 * x
        if self.pct and 0 <= x <= 0.5:
            self.lo, self.hi = max(0, x - 0.05), min(1, x + 0.05)
        if self.rate:
            self.lo, self.hi = min(x, max(-0.05, x - 0.12)), max(x, min(0.45, x + 0.12))
        # A reported-value override can be absent in the source. Its scale
        # comes from the output of a dependent fallback, never from a global prior.
        self.anchor = None
        if self.reported:
            values = [
                w.vals[j]
                for j, f in w.forms.items()
                if "IF(" in f and k in dep(j, f, w) and w.vals.get(j)
            ]
            if values:
                self.anchor = st.median(values)
                self.lo, self.hi = sorted((0.8 * self.anchor, 1.2 * self.anchor))
        self.kind = (
            "term"
            if self.duration
            else (
                "growth_margin"
                if self.rate
                else (
                    "percent"
                    if self.pct
                    else (
                        "reported"
                        if self.reported
                        else "quantity" if self.discrete else "amount"
                    )
                )
            )
        )
        if "frequency" in label:
            self.lo, self.hi = 1, 12
        self.freq = "frequency" in label

        if self.binary:
            self.lo, self.hi, self.kind, self.discrete = 0, 1, "switch", True

    def valid(self, y):
        return (
            number(y)
            and y != self.x
            and y != -1
            and not self.veto
            and not 0 < abs(y) < 1e-7
            and self.lo <= y <= self.hi
            and (not self.discrete or y == int(y))
            and (not self.freq or y in [1, 2, 4, 12])
            and (y != 0 or self.optional or self.rate or self.binary)
        )

    def credible(self, y):
        if not self.valid(y):
            return False
        if self.freq or self.binary or y == 0:
            return True
        if self.x or self.anchor or self.rate:
            return True
        return (
            (self.pct and abs(y) <= 0.05 and self.rate)
            or (self.discrete and y == 1)
            or (
                self.row
                and len(self.near) >= 2
                and min(self.near) * max(self.near) > 0
                and max(map(abs, self.near)) <= 3 * min(map(abs, self.near))
                and 0.66 <= y / self.median <= 1.5
            )
        )


def space(w, F, G):
    roots = list(
        dict.fromkeys(b for k in F for f in (F[k], G[k]) for b in dep(k, f, w))
    )
    focus = list(dict.fromkeys(b for k, a, c in difference(F, G, w) for b in a + c))
    return w.upstream(roots), w.upstream(focus or roots)


import ast


def local(k, f, vals):
    """Small arithmetic interpreter, no execution of workbook text."""
    names = {}

    def sub(m):
        if m[2]:
            raise ValueError()
        n = "x" + str(len(names))
        names[n] = vals[key(sheet(k), m[1])]
        return n

    def rec(n):
        if type(n) == ast.Name:
            return names[n.id]
        if type(n) == ast.Constant and number(n.value):
            return float(n.value)
        if type(n) == ast.UnaryOp:
            return {ast.USub: operator.neg, ast.UAdd: operator.pos}[type(n.op)](
                rec(n.operand)
            )
        if type(n) == ast.BinOp:
            return {
                ast.Add: operator.add,
                ast.Sub: operator.sub,
                ast.Mult: operator.mul,
                ast.Div: operator.truediv,
            }[type(n.op)](rec(n.left), rec(n.right))
        raise ValueError()

    return rec(ast.parse(REF.sub(sub, f[1:]).strip(), mode="eval").body)


def raw_proposals(w, F, G, U, V, method, hiding):
    rng = random.Random(int(digest([w.hash, F, G])[:16], 16))
    x = w.inputs
    if method == METHODS[0]:
        for _ in range(500):
            k = rng.choice(U)
            b = w.bound(k)
            y = rng.uniform(b.lo, b.hi)
            yield {k: round(y) if b.discrete else y}, "uniform"
        return

    def probes(k):
        b = w.bound(k)
        z = x[k]
        return [
            z * 1.2,
            z * 0.8,
            b.median,
            st.mean(b.near) if b.near else 0,
            0,
            1,
            0.02,
            z * 1.5,
            z * 0.5,
            b.lo,
            b.hi,
        ]

    if method == METHODS[1]:
        for k, a, b in difference(F, G, w):
            f = F[k]
            rr = dep(k, f, w)
            if re.search(r"\b(IF|MAX|MIN|SUMIF|COUNTIF)\(", f):
                for y in range(11):
                    for l in w.upstream(rr)[:6]:
                        yield {l: probes(l)[y]}, "guard"
            if re.search(r"[<>]", f):
                for l in rr:
                    if l in x:
                        for j in rr:
                            yield {l: w.vals.get(j)}, "compare"
                        for v in re.findall(r"[<>]=?(\d+(?:\.\d+)?)", f):
                            yield {l: float(v)}, "compare"
            for l in a or (rr if not b else []):
                if l not in x:
                    continue
                if re.search(r"SUM\(|[+-]", f):
                    for v in [0] if hiding else probes(l) if x[l] == 0 else []:
                        yield {l: v}, "add_zero"
                if re.search(r"[*/]", f):
                    for v in [1, 0] if hiding else probes(l) if x[l] in (0, 1) else []:
                        yield {l: v}, "identity"
                for fn, func in [("MIN(", min), ("MAX(", max), ("AVERAGE(", st.mean)]:
                    other = [w.vals[z] for z in rr if z != l and number(w.vals.get(z))]
                    if fn in f and other:
                        yield {l: func(other)}, "stat_tie"
        return

    def compatible(l, m):
        a, b = w.c[l], w.c[m]
        return (
            sheet(l) == sheet(m)
            and (a.column == b.column or a.row == b.row)
            and a.number_format == b.number_format
        )

    # Use changes in the two formula trees to prioritize common ancestors
    # and branch controls. No mutation category is passed into this search.
    controls = []
    for k in F:
        for m in re.finditer(r"\b(?:IF|MIN|MAX|SUMIF|COUNTIF)\(", F[k]):
            args, _ = u.splitargs(F[k], m.end())
            if not args:
                continue
            items = args[:1] if m[0] == "IF(" else args
            for arg in items:
                controls.extend(w.upstream(dep(k, arg, w)))
    V = list(dict.fromkeys(controls + V + U))
    V.sort(
        key=lambda l: (
            not w.bound(l).duration,
            not bool(w.bound(l).anchor),
            l not in controls,
            not w.bound(l).rate,
        )
    )
    for l in V[:15]:
        b = w.bound(l)
        if b.anchor:
            yield {l: b.anchor * 0.95}, "reported"
        if b.duration:
            for ratio in [0.6, 0.4, 0.7, 1.2]:
                yield {l: round(x[l] * ratio)}, "tenor"
    for k in F:
        for m in re.finditer(r"(>=?|<=?|<>|=)(-?\d+(?:\.\d+)?)", F[k][1:]):
            for l in dep(k, F[k], w):
                if l in x:
                    yield {l: float(m[2])}, "threshold"
    if controls:
        for j in (0, 1):
            for l in V[:6]:
                b = w.bound(l)
                y = (b.lo if b.lo or b.rate else x[l] * 0.5, b.hi)[j]
                if b.discrete:
                    y = round(y)
                if b.credible(y):
                    yield {l: y}, "guard_edge"
    if not hiding:
        for l in V[:10]:
            for y in probes(l):
                if w.bound(l).credible(y):
                    yield {l: y}, "sensitivity"
                    break
    if hiding:
        pairs = []
        for k, a, b in difference(F, G, w):
            for l, m in zip(a, b):
                if l in x and m in x and compatible(l, m):
                    pairs.extend([(l, m), (m, l)])
        if pairs:
            for d in (0, 1):
                joint = {l: x[m] for l, m in pairs[d::2] if x[l] != x[m]}
                if len(joint) <= 12:
                    yield joint, "group_equal"
        for l, m in pairs:
            yield {l: x[m]}, "pair"
        for l in V[:6]:
            for m in V[:6]:
                if l != m and compatible(l, m):
                    yield {l: x[m]}, "pair"
        for l in V[:8]:
            for y in (0, 1):
                if w.bound(l).credible(y):
                    yield {l: y}, "identity"
    if controls:
        for sign in [-1, 1]:
            joint = {}
            for l in V[:10]:
                b = w.bound(l)
                y = (
                    b.lo
                    if (sign < 0)
                    != bool(re.search("cost|opex|expense|debt|interest", w.labels[l]))
                    else b.hi
                )
                if b.discrete:
                    y = round(y)
                if b.credible(y):
                    joint[l] = y
            if 1 < len(joint) <= 10:
                yield joint, "joint_edge"
    for j in [0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10]:
        for l in V[:10]:
            y = probes(l)[j]
            if w.bound(l).discrete:
                y = round(y)
            yield {l: y}, "sensitivity" if j < 2 else "boundary"
    for _ in range(200):
        l = rng.choice(V)
        b = w.bound(l)
        y = rng.uniform(b.lo, b.hi)
        yield {l: round(y) if b.discrete else y}, "diff_sample"


def proposals(w, F, G, U, V, method, hiding):
    """One admission rule across strategies. Interleave common and changed inputs."""
    stream = raw_proposals(w, F, G, U, V, method, hiding)
    focus = set(V)
    universe = set(U)

    def round_robin():
        if method != METHODS[2]:
            yield from stream
            return
        common = [l for l in U if l not in focus]
        # When both formulas use exactly the same refs, consider switches on either side.
        sensitive = [
            l for l in U if not w.inputs[l] or w.inputs[l] == 1 and w.bound(l).binary
        ]

        def single(l):
            b = w.bound(l)
            x = w.inputs[l]
            if b.binary:
                return 1 - x
            choices = (
                [b.anchor, b.median, 1, 0.02, b.hi, b.lo]
                if x == 0
                else [x * 1.2, x * 0.8, b.hi, b.lo]
            )
            vals = [round(v) if b.discrete else v for v in choices if number(v)]
            return next(
                (v for v in vals if b.credible(v)),
                next((v for v in vals if b.valid(v)), None),
            )

        def legal_ticks(keys):
            for l in keys:
                y = single(l)
                if y is not None:
                    yield {l: y}, "interaction"

        ticks = legal_ticks(
            dict.fromkeys(
                [l for l in sensitive if l not in focus]
                + [l for l in sensitive if l in focus]
                + common
            )
        )
        if common or sensitive:
            yield from itertools.islice(ticks, 1)
        count = 0
        visited = set()
        for e, action in stream:
            if not e or not all(
                k in universe and w.bound(k).valid(y) for k, y in e.items()
            ):
                continue
            token = digest(e)
            if token in visited:
                continue
            visited.add(token)
            yield e, action
            count += 1
            if count % 3 == 0:
                yield from itertools.islice(ticks, 1)
        yield from ticks

    for e, action in round_robin():
        if e and all(k in universe and w.bound(k).valid(y) for k, y in e.items()):
            yield e, action


def solve_visibility(workbook, target_block, F, G, budget=30, method=METHODS[2]):
    w = workbook if isinstance(workbook, Book) else Book(workbook)
    assert set(F) == set(G) == set(target_block) and method in METHODS and budget >= 1
    t = time.perf_counter()
    result = dict(
        status=FAIL,
        reason="BUDGET",
        tier="",
        n=0,
        trace=[],
        hidden=None,
        exposed=None,
        action="",
        edit={},
        first_n=None,
        hit_n=None,
    )

    def done(reason):
        result["reason"] = reason
        result["seconds"] = time.perf_counter() - t
        return result

    if w.bad:
        return done(w.bad)
    if not hasattr(w, "lo"):
        with Twin() as lo:
            lo.load(
                {"F": sc.patch_xlsx(w.raw, F, True), "G": sc.patch_xlsx(w.raw, G, True)}
            )
            w.lo = lo
            try:
                return solve_visibility(w, target_block, F, G, budget, method)
            finally:
                del w.lo
    U, V = space(w, F, G)
    V = V or U
    result.update(inputs=len(U), focus=len(V))

    def trial(e):
        a, b = w.lo.run([("F", e), ("G", e)], F)
        ok = not any(any(r[1].values()) for r in [a, b]) and all(
            number(r[0][k]) for r in (a, b) for k in F
        )
        d = {k: a[0][k] - b[0][k] for k in F} if ok else {}
        gap = max(map(abs, d.values()), default=None)
        result["trace"].append([gap, time.perf_counter() - t, digest(e)])
        result["n"] += 1
        return gap, d

    base, d0 = trial({})
    result["base"] = base
    if base is None:
        return done("ERROR_OR_NONNUMERIC")
    if not U:
        return done("NO_LEGAL_INPUT")
    if 1e-9 < base <= 1e-4:
        return done("GRAY_ZONE")
    hiding = base > 1e-4
    pending = collections.deque()
    history = collections.defaultdict(list)
    seen = set()
    k = max(d0, key=lambda j: abs(d0[j]))
    q = proposals(w, F, G, U, V, method, hiding)
    while result["n"] < budget:
        try:
            e, action = pending.popleft() if pending else next(q)
        except StopIteration:
            return done("DOMAIN_OR_RULE_EXHAUSTED")
        assert e and all(l in U and w.bound(l).valid(v) for l, v in e.items())
        h = digest(e)
        if h in seen:
            continue
        seen.add(h)
        gap, d = trial(e)
        if gap is None:
            continue
        if gap <= 1e-9 and hiding or gap > 1e-4 and not hiding:
            tier = (
                TIERS[int(hiding)]
                if all(w.bound(l).credible(v) for l, v in e.items())
                else TIERS[2]
            )
            if result["first_n"] is None:
                result["first_n"] = result["n"]
            elif tier == TIERS[2]:
                continue
            result.update(
                hit_n=result["n"],
                status="SOLVED",
                edit=e,
                domains=sorted(w.bound(l).kind for l in e),
                action=action,
                tier=tier,
                hidden=min(base, gap),
                exposed=max(base, gap),
            )
            if tier in TIERS[:2]:
                return done("")
            # A stress crossing is provisional. Keep searching for a credible edit.
            continue
        if hiding and method == METHODS[2] and len(e) == 1 and d[k] != d0[k]:
            l, y = next(iter(e.items()))
            x = w.inputs[l]
            slope = (d[k] - d0[k]) / (y - x)
            if action == "sensitivity" and all(
                z in w.inputs for f in (F[k], G[k]) for z in dep(k, f, w)
            ):
                try:
                    residual = local(k, F[k], w.inputs | e) - local(
                        k, G[k], w.inputs | e
                    )
                    if abs(residual - d[k]) < 1e-10 and residual != d0[k]:
                        slope = (residual - d0[k]) / (y - x)
                except (SyntaxError, ValueError, KeyError, ArithmeticError, TypeError):
                    pass
            if slope and abs(d[k]) > 1e-9:
                root = x - d0[k] / slope
                if w.bound(l).discrete and number(root):
                    root = round(root)
                if w.bound(l).valid(root):
                    pending.append(({l: root}, "secant"))
                # Bracket a sign switch and refine against previous paid samples.
                other = [(x, d0[k])] + history[l]
                history[l].append((y, d[k]))
                bracket = [(v, r) for v, r in other if r * d[k] < 0]
                if bracket:
                    v, r = min(bracket, key=lambda p: abs(p[0] - y))
                    mid = (v + y) / 2
                    mid = round(mid) if w.bound(l).discrete else mid
                    if w.bound(l).valid(mid):
                        pending.append(({l: mid}, "bisect"))
    return done("BUDGET")
