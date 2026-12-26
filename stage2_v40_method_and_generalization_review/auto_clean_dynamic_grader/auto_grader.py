"""Dependency analysis of submitted workbooks and replacement target formulas."""

import re, collections, math
from openpyxl import load_workbook
from openpyxl.formula.tokenizer import Tokenizer, TokenizerError
from openpyxl.utils import range_boundaries, get_column_letter as col
from openpyxl.styles.numbers import is_date_format
from openpyxl.cell.cell import MergedCell
from datetime import date, time, timedelta

cmpops = {"<", ">", "<>", "=", ">=", "<="}
priority = {**dict.fromkeys(cmpops, 1), "&": 2, "+": 3, "-": 3, "*": 4, "/": 4, "^": 5}
guards = {
    "VLOOKUP": (0, 2),
    "HLOOKUP": (0, 2),
    "MATCH": (0, 1),
    "XMATCH": (0, 1),
    "XLOOKUP": (0, 1),
    "INDEX": (1, 2, 3),
    "OFFSET": (1, 2, 3, 4),
    "CHOOSE": (0,),
}


def parse(f):
    ts = collections.deque(t for t in Tokenizer(f).items if t.type != "WHITE-SPACE")

    def expr(level=0):
        if not ts or ts[0].subtype == "CLOSE" or ts[0].type == "SEP":
            return ("empty", [])
        t = ts.popleft()
        if t.subtype == "OPEN":
            args = [expr()]
            while ts and ts[0].type == "SEP":
                ts.popleft()
                args.append(expr())
            if ts:
                ts.popleft()
            node = (
                (t.value[:-1].upper().split(".")[-1], args)
                if t.type == "FUNC"
                else args[0]
            )
        elif t.type == "OPERATOR-PREFIX":
            node = ("u" + t.value, [expr(6)])
        elif t.subtype == "RANGE":
            node = ("ref", t.value)
        elif t.subtype == "NUMBER":
            node = ("num", float(t.value))
        else:
            node = ("literal", [])
        while ts:
            op = ts[0].value
            if op == "%":
                ts.popleft()
                node = ("%", [node])
                continue
            if priority.get(op, -1) < level:
                break
            ts.popleft()
            node = (op, [node, expr(priority[op] + 1)])
        return node

    return expr()


def closure(graph, roots):
    seen = set()
    q = list(roots)
    while q:
        a = q.pop()
        if a in seen:
            continue
        seen.add(a)
        q.extend(graph.get(a, ()))
    return seen


def name(k):
    return "!".join(k)


class Analysis:
    def __init__(self, path, targets):
        self.w = load_workbook(path, keep_links=False)
        self.targets = targets
        self.diff = {k: g for k, g in targets.items() if self.w[k[0]][k[1]].value != g}
        self.sub = {k: self.w[k[0]][k[1]].value for k in self.diff}
        self.names = {s.title.casefold(): s.title for s in self.w}
        self.bounds = {s.title: (s.max_row, s.max_column) for s in self.w}
        self.direct = set()
        self.edges = {}
        self.ops = {}
        self.branch = set()
        self.threshold = collections.defaultdict(set)
        self.scalar = set()
        self.sequence = set()
        self.unsupported = 0
        for sheet in self.w:
            for c in list(sheet._cells.values()):
                if c.data_type == "f":
                    self.scan((sheet.title, c.coordinate), c.value)
        submitted = self.edges.copy()
        old = self.ops.copy()
        for k, g in self.diff.items():
            self.scan(k, g)
        union = {k: v | submitted.get(k, set()) for k, v in self.edges.items()}
        self.taint = closure(union, self.direct)
        self.segment = closure(union, self.branch)
        self.cover = collections.defaultdict(set)
        self.delta = collections.defaultdict(set)
        self.flip = set()
        for t in self.diff:
            a = closure(self.edges, [t])
            b = closure(submitted, [t])
            for k in (a | b) - union.keys():
                self.cover[k].add(t)
            for k in (a ^ b) - union.keys():
                self.delta[k].add(t)
            for u in (a & b) & self.diff.keys():
                for v in self.edges[u] & submitted.get(u, set()):
                    if self.ops[u][v] != old[u][v]:
                        for k in closure(union, [v]) - union.keys():
                            self.delta[k].add(t)
                            if ("-" in self.ops[u][v]) != ("-" in old[u][v]):
                                self.flip.add(k)
        self.distance = {}
        queue = collections.deque((k, 0) for k in self.diff)
        while queue:
            k, n = queue.popleft()
            if k in self.distance:
                continue
            self.distance[k] = n
            queue.extend((v, n + 1) for v in union.get(k, ()))
        self.reasons = {k: self.guard(k) for k in self.cover}

    def refs(self, s, r, axis=""):
        if "!" in r:
            sh, r = r.rsplit("!", 1)
            s = self.names.get(sh.strip("'").replace("''", "'").casefold())
        if not s:
            self.unsupported += 1
            return []
        try:
            x, y, X, Y = range_boundaries(r.replace("$", ""))
        except ValueError:
            self.unsupported += 1
            return []
        rows, cols = self.bounds[s]
        x = x or 1
        y = y or 1
        X = X or cols
        Y = Y or rows
        if axis == "VLOOKUP":
            X = x
        if axis == "HLOOKUP":
            Y = y
        if (X - x + 1) * (Y - y + 1) > 200000:
            return [
                (s, c.coordinate)
                for c in self.w[s]._cells.values()
                if x <= c.column <= X and y <= c.row <= Y
            ]
        return [(s, col(i) + str(j)) for j in range(y, Y + 1) for i in range(x, X + 1)]

    def scan(self, k, f):
        s = k[0]
        ops = self.ops[k] = collections.defaultdict(set)
        try:
            tree = parse(f)
        except (TokenizerError, ValueError, IndexError, TypeError):
            self.unsupported += 1
            tree = ("literal", [])

        def walk(node, op="+", guard=False, branch=False, axis=""):
            fn, args = node
            if fn == "num":
                return {}, args
            if fn == "ref":
                keys = self.refs(s, args)
                for v in keys:
                    ops[v].add(op)
                if len(keys) == 1:
                    self.scalar.update(keys)
                if guard:
                    self.direct.update(keys)
                if axis:
                    self.direct.update(self.refs(s, args, axis))
                if branch:
                    self.branch.update(keys)
                return ({keys[0]: 1}, 0) if len(keys) == 1 else None
            ls = []
            for i, a in enumerate(args):
                tag = (
                    ("-" if op == "+" else "+")
                    if (fn == "-" and i or fn == "u-")
                    else op if fn in ("", "+", "-", "u+", "SUM") else fn + str(i)
                )
                ls.append(
                    walk(
                        a,
                        tag,
                        guard or i in guards.get(fn, ()),
                        branch or fn in cmpops | {"MAX", "MIN", "IF", "ABS", "SIGN"},
                        fn if i == 1 and fn in ("VLOOKUP", "HLOOKUP") else axis,
                    )
                )

            def combine(a, b, m):
                d = a[0].copy()
                for v, z in b[0].items():
                    d[v] = d.get(v, 0) + m * z
                return {v: z for v, z in d.items() if z}, a[1] + m * b[1]

            def scale(a, m):
                return {v: z * m for v, z in a[0].items()}, a[1] * m

            if fn in cmpops | {"MAX", "MIN", "ABS", "SIGN", "IF"}:
                pairs = (
                    [(ls[0], ({}, 0))]
                    if fn in ("ABS", "SIGN", "IF")
                    else [(a, b) for i, a in enumerate(ls) for b in ls[:i]]
                )
                for a, b in pairs:
                    if a and b:
                        d, c = combine(a, b, -1)
                        if len(d) == 1:
                            v, z = next(iter(d.items()))
                            self.threshold[v].add(-c / z)
            if not ls or not all(ls):
                return None
            if fn in ("u-", "u+", "%"):
                return scale(ls[0], {"u-": -1, "u+": 1, "%": 0.01}[fn])
            if len(ls) != 2:
                return None
            a, b = ls
            if fn in ("+", "-"):
                if node is tree and fn == "+" and args[0][0] == "ref" and b == ({}, 1):
                    self.sequence.update(a[0])
                return combine(a, b, 1 if fn == "+" else -1)
            if fn == "*" and (not a[0] or not b[0]):
                return scale(a, b[1]) if not b[0] else scale(b, a[1])
            if fn == "/" and not b[0] and b[1]:
                return scale(a, 1 / b[1])

        walk(tree)
        self.edges[k] = set(ops)

    def guard(self, k):
        sh, addr = k
        sheet = self.w[sh]
        c = sheet[addr]
        v = c.value
        why = []
        if k in self.direct:
            why.append("lookup")
        elif k in self.taint:
            why.append("transitive")
        if isinstance(c, MergedCell) or k in self.targets:
            why.append("structural")
        if isinstance(v, (date, time, timedelta)) or is_date_format(c.number_format):
            why.append("date")
        if v is not None and type(v) not in (int, float):
            return why + ["non_numeric"]
        integer = v is not None and int(v) == v
        if integer and 1900 <= v <= 2100:
            why.append("year")
        if integer and k in self.sequence:
            why.append("sequence")
        labels = []
        for dr, dc in [(0, -1), (-1, 0)]:
            for i in range(1, 9):
                n = sheet._cells.get((c.row + i * dr, c.column + i * dc))
                if n and n.data_type == "s" and n.value:
                    labels.append(str(n.value).lower().strip())
                    break
        for label in labels:
            if re.search(r"\b(flag|toggle|boolean|switch|binary)\b", label):
                why.append("flag")
            if (
                re.search(
                    r"^(?:year|yr|fy|date|month|quarter|qtr|period|id|code|no\.|#|index|rank|count|num_|stores|units_count|months|days|weeks|years)s?$",
                    label,
                )
                or integer
                and re.search(
                    r"\b(?:id|code|rank|count|stores|months|weeks|days|years)\b|num_|units_count",
                    label,
                )
                and not re.search("revenue|cash|growth|rate|margin|cost|sales", label)
            ):
                why.append("discrete")
        if v == 1:
            why.append("binary")
        if v in (1000, 1000000, 12, 365, 360, 52, 24) and (
            not labels
            or re.search(
                r"\b(unit|thousand|million|days|months|conversion|basis)s?\b",
                " ".join(labels),
            )
        ):
            why.append("constant")
        if not v and (k not in self.delta or k not in self.scalar):
            why.append("uncontrolled_zero")
        return sorted(set(why))

    def plan(self, mode):
        safe = [
            k
            for k, r in self.reasons.items()
            if not r or mode == "NoTaint" and r == ["transitive"]
        ]
        val = lambda k: self.w[k[0]][k[1]].value
        pool = [k for k in safe if val(k)]
        picked = []
        covered = set()
        points = {}

        def score(k):
            return (
                bool(self.delta.get(k)),
                k in self.segment,
                len(self.cover[k] - covered),
                len(self.delta.get(k, set())),
                k in self.threshold,
                -self.distance[k],
                len(self.cover[k]),
            )

        while pool and len(picked) < 3:
            k = max(sorted(pool), key=score)
            pool.remove(k)
            picked.append(k)
            covered.update(self.cover[k])
            for f in (0.999, 1.001) if mode == "SmallScale" else (0.9, 1.1, 0.75, 1.25):
                points[k, val(k) * f] = "scale"
            if mode != "SmallScale":
                for c in sorted(self.threshold.get(k, ())):
                    for sign in (-1, 1):
                        points[k, c + sign * (abs(c) * 0.1 or 1)] = "cross"
        zero = [k for k in safe if not val(k)]
        if mode not in ("NoZeroProbe", "SmallScale") and zero:
            k = max(
                sorted(zero),
                key=lambda k: (k in self.flip, len(self.delta[k]), len(self.cover[k])),
            )
            points[k, 100.0] = "zero"
        return points
