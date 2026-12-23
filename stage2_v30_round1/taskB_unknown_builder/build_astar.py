from graph import *
from build_four_state import build
from openpyxl.worksheet.dimensions import ColumnDimension
from copy import deepcopy


def rebuild(b, m, ref, e):
    # Move the entire dependency closure and context one row. Preserve absolute markers.
    w = read(b)

    def shift(k):
        return re.sub(r"\d+$", lambda z: str(int(z[0]) + 1), k)

    def move(f):
        out = "="
        for t in Tokenizer(f).items:
            v = t.value
            if t.subtype == "RANGE":
                refs("", v)
                pre, sep, a = v.rpartition("!")
                v = pre + sep + ":".join(map(shift, a.split(":")))
            out += v
        return out

    risks = []
    for s in w:
        if (
            len(s.conditional_formatting)
            or s.data_validations.count
            or s.tables
            or s.auto_filter.ref
            or any(c.hyperlink for c in s._cells.values())
        ):
            risks.append(s.title + " auxiliary ranges")
        merges = [str(r) for r in s.merged_cells.ranges]
        for r in merges:
            s.unmerge_cells(r)
        s.insert_rows(1)
        s.row_dimensions.clear()
        s.column_dimensions.clear()
        s.freeze_panes = None
        for r in merges:
            s.merge_cells(":".join(map(shift, r.split(":"))))
        for j in range(1, s.max_column + 1):
            col = get_column_letter(j)
            s.column_dimensions[col].width = 48 if j <= 2 else 20
        for c in s._cells.values():
            if c.data_type == "f":
                c.value = move(c.value)
    a = pack(w)
    new = deepcopy(m)
    before = {
        shift(key(c)): c.comment.text
        for s in read(b)
        for c in s._cells.values()
        if c.comment
    }
    after = {
        key(c): c.comment.text for s in read(a) for c in s._cells.values() if c.comment
    }
    if before != after:
        risks.append("comment mapping")
    for field in ["scope", "downstream"]:
        new[field] = list(map(shift, m[field]))
    new.update(
        target=shift(m["target"]),
        formula=move(m["formula"]),
        leaves={shift(k): x for k, x in m["leaves"].items()},
        probes=[{shift(k): x for k, x in p.items()} for p in m["probes"]],
    )
    av = e.run([a] + [patch(a, p) for p in new["probes"]])
    mismatches = [
        (i, k)
        for i, (old, n) in enumerate(zip(ref, av))
        for k in old
        if not close(old[k], n.get(shift(k)))
    ]
    info = dict(
        mapping="all sheets row +1, column unchanged",
        checks=len(av),
        compared=sum(map(len, ref)),
        mismatches=mismatches[:10],
        count=len(mismatches),
        scope=len(new["scope"]),
        risks=sorted(set(risks)),
        eligible=not mismatches and not risks,
    )
    return info, (
        (new, build(a, new, av, e)) if info["eligible"] else (new, {"H": (a, b"")})
    )
