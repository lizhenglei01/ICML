"""Visibility search receives F and G only. A budget unit is one paired F,G trial."""

from foundation import *
import statistics as st, random, operator, functools
from openpyxl.formula.tokenizer import Tokenizer

METHODS = ("RANDOM", "HEURISTIC_5RULE", "OURS_COUNTERFACTUAL")
FAIL = "UNSOLVABLE_WITHIN_BUDGET"
TIERS = ["STRICT_NATURAL", "ACTIVE_PLAUSIBLE", "MODERATE_STRESS"]


def dep(k, f):
    return list(refs(sheet(k), re.sub('"[^"]*"', "", f)))


def difference(F, G):
    for k in F:
        a, b = map(lambda f: collections.Counter(dep(k, f)), [F[k], G[k]])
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
                    r"\b(id|identifier|serial|code|index|date|zip|phone|account no|period|year|month|quarter|scenario|toggle|rank|number of periods)\b|编号|年份|期数",
                    row + " " + head,
                )
                or abs(x) > 1e12
            ):
                del self.inputs[k]

    def upstream(self, roots):
        seen = set()
        q = collections.deque((x, 0) for x in roots)
        out = []
        while q and len(seen) < 400:
            k, d = q.popleft()
            if k in seen:
                continue
            seen.add(k)
            if k in self.inputs:
                out.append(k)
            elif d < 9 and k in self.forms:
                q.extend((z, d + 1) for z in dep(k, self.forms[k]))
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
        self.rate = (
            bool(re.search("growth|increase|inflation|escalat", label))
            and abs(x) <= 0.25
        )
        self.optional = not re.search(
            "salar|wage|payroll|revenue|sales", label
        ) and bool(
            re.search(
                "bonus|optional|other income|other expense|buyback|repurchase|dividend|change in |impairment|prepayment|extraordinary",
                label,
            )
        )
        self.rate = self.rate and not re.search(
            "salary|wages|payroll|revenue|sales", label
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
        if "frequency" in label:
            self.lo, self.hi = 1, 12
        self.freq = "frequency" in label

    def valid(self, y):
        return (
            number(y)
            and y != self.x
            and y != -1
            and self.lo <= y <= self.hi
            and (not self.discrete or y == int(y))
            and (not self.freq or y in [1, 2, 4, 12])
            and (y != 0 or self.optional or self.rate)
        )

    def credible(self, y):
        if not self.valid(y):
            return False
        if self.freq or y == 0:
            return True
        if self.x:
            return abs(y / self.x - 1) <= 0.201 and (
                not self.pct or abs(y - self.x) <= 0.051
            )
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
    roots = list(dict.fromkeys(b for k in F for f in (F[k], G[k]) for b in dep(k, f)))
    focus = list(dict.fromkeys(b for k, a, c in difference(F, G) for b in a + c))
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


def proposals(w, F, G, U, V, method, hiding):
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
        for k, a, b in difference(F, G):
            f = F[k]
            rr = dep(k, f)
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

    if not hiding:
        for l in V[:10]:
            for y in probes(l):
                if w.bound(l).credible(y):
                    yield {l: y}, "sensitivity"
                    break
    if hiding:
        pairs = []
        for k, a, b in difference(F, G):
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
    seen = set()
    k = max(d0, key=lambda j: abs(d0[j]))
    q = proposals(w, F, G, U, V, method, hiding)
    while result["n"] < budget:
        try:
            e, action = pending.popleft() if pending else next(q)
        except StopIteration:
            return done("DOMAIN_OR_RULE_EXHAUSTED")
        if not e or not all(l in U and w.bound(l).valid(v) for l, v in e.items()):
            continue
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
            result.update(
                status="SOLVED",
                edit=e,
                action=action,
                tier=tier,
                hidden=min(base, gap),
                exposed=max(base, gap),
            )
            return done("")
        if hiding and method == METHODS[2] and len(e) == 1 and d[k] != d0[k]:
            l, y = next(iter(e.items()))
            x = w.inputs[l]
            slope = (d[k] - d0[k]) / (y - x)
            if action == "sensitivity" and all(
                z in w.inputs for f in (F[k], G[k]) for z in dep(k, f)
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
                pending.append(({l: root}, "secant"))
                if d[k] * d0[k] < 0:
                    pending.append(({l: (x + y) / 2}, "bisect"))
    return done("BUDGET")
