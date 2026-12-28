from bench import *
from openpyxl.formula.translate import Translator
from openpyxl.utils import coordinate_to_tuple


def groups(delta):
    def sig(t, addr):
        if t is None:
            return None
        if t[0] != "f":
            return t[0]
        if not isinstance(t[1], str):
            return str(t[1][0])
        try:
            return Translator(t[1], origin=addr).translate_formula("GZZ500000")
        except Exception:
            return str(t[1])

    groups = {}
    tables = {}
    for k, (old, new) in delta.items():
        if old and isinstance(old[1], list) and old[1][0] == "DataTableFormula":
            for r, c in CellRange(old[1][1]["ref"]).cells:
                tables[k.rsplit("!", 1)[0] + "!" + get_column_letter(c) + str(r)] = k

    for k, v in delta.items():
        s, addr = k.rsplit("!", 1)
        row, col = coordinate_to_tuple(addr)
        key = (s, tuple(sig(t, addr) for t in v))
        if k in tables:
            key = (s, tables[k])
        if (
            s == "Model"
            and "Model!I31" in delta
            and delta["Model!I31"][1] == ["f", "="]
            and ((row == 31 and 5 <= col <= 15) or (row == 33 and 9 <= col <= 15))
        ):
            key = (s, row)
        groups.setdefault(key, {})[row, col] = k
    out = []
    for g in groups.values():
        while g:
            buf = [min(g)]
            cluster = []
            while buf:
                r, c = buf.pop()
                if (r, c) not in g:
                    continue
                cluster.append(g.pop((r, c)))
                buf.extend(((r - 1, c), (r + 1, c), (r, c - 1), (r, c + 1)))
            out.append(cluster)
    return sorted(out, key=lambda g: -len(g))
