from engine import *
from openpyxl.formula import Tokenizer
from openpyxl.formula.translate import Translator
from openpyxl.utils import range_boundaries, get_column_letter
import ast, operator, collections


def refs(s, v):
    if "!" in v:
        s, v = v.rsplit("!", 1)
        s = s.strip("'").replace("''", "'")
    if not re.fullmatch(r"\$?[A-Z]{1,3}\$?\d+(:\$?[A-Z]{1,3}\$?\d+)?", v):
        raise ValueError("named reference")
    a, b, c, d = range_boundaries(v)
    if (c - a + 1) * (d - b + 1) > 2000:
        raise ValueError("large range")
    return [
        s + "!" + get_column_letter(x) + str(y)
        for y in range(b, d + 1)
        for x in range(a, c + 1)
    ]


def parse(c, reverse):
    parts = []
    deps = []
    reason = None
    for t in Tokenizer(c.value).items:
        v = t.value
        if t.subtype == "RANGE":
            try:
                r = refs(c.parent.title, v)
            except ValueError as e:
                reason = str(e)
                continue
            for k in r:
                reverse[k].add(key(c))
            parts.append("x" + str(len(deps)))
            deps.append(r)
        elif t.type == "FUNC" and t.subtype == "OPEN":
            if v.upper() not in ("SUM(", "IF("):
                reason = "unsupported " + v
            parts.append(v.upper())
        elif t.subtype == "NUMBER" or v in [
            "(",
            ")",
            "+",
            "-",
            "*",
            "/",
            ",",
            "=",
            "<>",
            ">=",
            "<=",
            ">",
            "<",
        ]:
            parts.append({"=": "==", "<>": "!="}.get(v, v))
        elif v.strip():
            reason = reason or "unsupported token " + v
    if reason:
        raise ValueError(reason)
    return ast.parse("".join(parts), mode="eval").body, deps


ops = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.Eq: operator.eq,
    ast.NotEq: operator.ne,
    ast.Lt: operator.lt,
    ast.Gt: operator.gt,
    ast.LtE: operator.le,
    ast.GtE: operator.ge,
}


def evaluate(n, x):
    ev = lambda y: evaluate(y, x)
    if isinstance(n, ast.Name):
        return x[int(n.id[1:])]
    if isinstance(n, ast.Constant):
        return n.value
    if isinstance(n, ast.BinOp):
        return ops[type(n.op)](ev(n.left), ev(n.right))
    if isinstance(n, ast.UnaryOp):
        return (-1 if isinstance(n.op, ast.USub) else 1) * ev(n.operand)
    if isinstance(n, ast.Compare) and len(n.ops) == 1:
        return ops[type(n.ops[0])](ev(n.left), ev(n.comparators[0]))
    if isinstance(n, ast.Call):
        if n.func.id == "IF" and len(n.args) == 3:
            return ev(n.args[1 if ev(n.args[0]) else 2])
        if n.func.id == "SUM":
            return sum(sum(v) if isinstance(v, list) else v for v in map(ev, n.args))
    raise ValueError("unsupported AST")


def label(c):
    return next(
        (
            a.value.strip()
            for a in reversed(c.parent[c.row][: c.column - 1])
            if a.data_type == "s"
            and isinstance(a.value, str)
            and a.value.strip()
            and a.value.strip() != "X"
        ),
        "",
    )


class Graph:
    def __init__(self, w):
        self.w = w
        self.nodes = {}
        self.bad = {}
        self.extra = {}
        self.rev = collections.defaultdict(set)
        for c in cells(w):
            if c.data_type == "f":
                try:
                    self.nodes[key(c)] = parse(c, self.rev)
                except Exception as e:
                    self.bad[key(c)] = str(e)
                    try:
                        if c.value.startswith("=OFFSET("):
                            driver, dest = bounded_offset(c)
                            if not 1 <= driver.value <= 3:
                                raise ValueError("unsupported selector")
                            self.extra[key(c)] = [
                                [key(driver)],
                                [key(c.offset(row=j)) for j in (1, 2, 3)],
                            ]
                            self.rev[key(dest)].add(key(c))
                            self.rev[key(driver)].add(key(c))
                            continue
                        self.extra[key(c)] = [
                            self.resolve(c.parent.title, t.value)
                            for t in Tokenizer(c.value).items
                            if t.subtype == "RANGE"
                        ]
                    except ValueError:
                        pass

        for k, rs in self.extra.items():
            if not cell(w, k).value.startswith("=OFFSET("):
                for rr in rs:
                    for t in rr:
                        self.rev[t].add(k)

    def resolve(self, s, t):
        if t in self.w.defined_names:
            d = self.w.defined_names[t]
            if d.type != "RANGE":
                raise ValueError("unsupported name")
            t = d.attr_text
        return refs(s, t)

    def solve(self, k, edits, leaves, stack=()):
        if k in stack:
            raise ValueError("cycle")
        if k in self.bad:
            raise ValueError("dependency unsupported")
        if k not in self.nodes:
            c = cell(self.w, k)
            v = c.value
            if (
                not num(v)
                or c.is_date
                or not label(c)
                or re.search(
                    r"(?i)\b(id|code|year|date|identifier|scenario|switch|flag|index)\b",
                    label(c),
                )
                or abs(v) >= 1e12
            ):
                raise ValueError("domain/ID/date/blank")
            leaves[k] = v
            return edits.get(k, v)
        n, rs = self.nodes[k]
        args = []
        for r in rs:
            a = [self.solve(t, edits, leaves, stack + (k,)) for t in r]
            args.append(a[0] if len(a) == 1 else a)
        return evaluate(n, args)

    def downstream(self, k):
        seen = set()
        todo = [k]
        while todo:
            for x in self.rev[todo.pop()] - seen:
                seen.add(x)
                todo.append(x)
        return sorted(seen)

    def candidate(self, k, base, independent=False):
        c = cell(self.w, k)
        s = c.parent
        if not num(base.get(k)) or not base[k]:
            raise ValueError("non-numeric/zero")
        if not self.rev[k]:
            raise ValueError("terminal")
        if not label(c) or s.sheet_state != "visible":
            raise ValueError("business key")
        n, rs = self.nodes[k]
        agg = (
            isinstance(n, ast.Call)
            and n.func.id == "SUM"
            and len(rs) == 1
            and len(rs[0]) >= 2
            and re.fullmatch(r"=SUM\([^(),]+:[^(),]+\)", c.value, re.I)
        )
        if not agg and not (
            isinstance(n, ast.BinOp)
            and len(rs) >= 2
            and all(len(r) == 1 for r in rs)
            and not any(isinstance(t, ast.Call) for t in ast.walk(n))
        ):
            raise ValueError("outside arithmetic/SUM")
        groups = []
        for dr, dc in [(0, 1), (1, 0)]:
            group = [c]
            for step in (-1, 1):
                a = c
                while a.row + step * dr > 0 and a.column + step * dc > 0:
                    a = a.offset(step * dr, step * dc)
                    if not num(base.get(key(a))) or a.value != Translator(
                        c.value, origin=c.coordinate
                    ).translate_formula(a.coordinate):
                        break
                    group.append(a)
            groups.append(sorted(group, key=lambda a: (a.row, a.column)))
        group = max(groups, key=len)
        if not independent and len(group) < 3:
            raise ValueError("no consensus")
        leaves = {}
        if not close(self.solve(k, {}, leaves), base[k]):
            raise ValueError("independent mismatch")
        probes = []
        for t, x in sorted(leaves.items()):
            a = cell(self.w, t)
            if (
                abs(x) < 10
                or 1900 <= x <= 2100
                or "%" in a.number_format
                or any(
                    a.coordinate in dv
                    for dv in a.parent.data_validations.dataValidation
                )
            ):
                continue
            probes.extend([{t: x - 1}, {t: x + 1}])
            if len(probes) == 4:
                break
        if len(probes) < 4:
            raise ValueError("two drivers unavailable")
        return dict(
            target=k,
            formula=c.value,
            scope=list(map(key, group)),
            leaves=leaves,
            probes=probes,
            downstream=self.downstream(k),
            kind="sum" if agg else "arithmetic",
            tier="standard_tier" if independent else "easy_tier",
        )

    def closure(self, roots):
        seen = set()
        todo = list(roots)
        while todo:
            k = todo.pop()
            if k in seen:
                continue
            seen.add(k)
            if k in self.extra:
                todo.extend(t for r in self.extra[k] for t in r)
                continue
            if k in self.bad:
                raise ValueError("unsupported closure")
            if k in self.nodes:
                todo.extend(t for r in self.nodes[k][1] for t in r)
            elif cell(self.w, k).value is not None and not num(cell(self.w, k).value):
                raise ValueError("non-numeric closure")
        return sorted(seen)
