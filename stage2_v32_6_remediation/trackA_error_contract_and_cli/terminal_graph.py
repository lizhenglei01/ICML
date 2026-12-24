"""Counterfactual eligibility audit. Remove only the terminal exclusion."""

import shared_control as sc
from shared_control import ast, cell, num, label, re, Translator, key, close
from collections import Counter


class Terminal(sc.Graph):
    def candidate(self, k, base, independent=False):
        c = cell(self.w, k)
        s = c.parent
        if not num(base.get(k)) or not base[k]:
            raise ValueError("non-numeric/zero")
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
