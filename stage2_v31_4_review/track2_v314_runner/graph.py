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
        self.rev = collections.defaultdict(set)
        for c in cells(w):
            if c.data_type == "f":
                try:
                    self.nodes[key(c)] = parse(c, self.rev)
                except Exception as e:
                    self.bad[key(c)] = str(e)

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

    def candidate(self, k, base):
        c = cell(self.w, k)
        s = c.parent
        if not num(base.get(k)) or not base[k]:
            raise ValueError("non-numeric/zero")
        if not self.rev[k]:
            raise ValueError("terminal")
        if not label(c) or s.sheet_state != "visible":
            raise ValueError("business key")
        m = re.fullmatch(r"=([A-Z]+)(\d+)([-+*/])\1(\d+)", c.value)
        if not m or m[1] != c.column_letter:
            raise ValueError("outside public binary rule")

        def period(a):
            return next(
                (
                    str(s.cell(i, a.column).value)
                    for i in range(a.row - 1, 0, -1)
                    if re.fullmatch(
                        r"(?i)(?:FY\s*\d{2,4}|20\d\d)[AE]?",
                        str(s.cell(i, a.column).value),
                    )
                ),
                None,
            )

        group = [c]
        for step in [-1, 1]:
            j = c.column + step
            while 1 <= j <= s.max_column:
                a = s.cell(c.row, j)
                if a.value != Translator(
                    c.value, origin=c.coordinate
                ).translate_formula(a.coordinate) or not num(base.get(key(a))):
                    break
                group.append(a)
                j += step
        group.sort(key=lambda a: a.column)
        years = list(map(period, group))
        if len(group) < 3:
            raise ValueError("no consensus")
        if None in years or len(set(years)) != len(group):
            raise ValueError("period ambiguity")
        leaves = {}
        v = self.solve(k, {}, leaves)
        if not close(v, base[k]):
            raise ValueError("independent mismatch")
        if len(leaves) < 2:
            raise ValueError("few leaves")
        probes = []
        for t, x in sorted(leaves.items()):
            if (
                abs(x) < 10
                or 1900 <= x <= 2100
                or "%" in cell(self.w, t).number_format
                or cell(self.w, t).parent.data_validations
                and any(
                    cell(self.w, t).coordinate in dv
                    for dv in cell(self.w, t).parent.data_validations.dataValidation
                )
            ):
                continue
            probes.extend([{t: x - 1}, {t: x + 1}])
            if len(probes) == 4:
                break
        if len(probes) < 4:
            raise ValueError("two signed amount drivers unavailable")
        return dict(
            target=k,
            formula=c.value,
            scope=[key(a) for a in group],
            years=years,
            rule=[int(m[2]) - c.row, m[3], int(m[4]) - c.row],
            leaves=leaves,
            probes=probes,
            downstream=self.downstream(k),
        )
