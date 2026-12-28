import re
from openpyxl.utils.cell import (
    coordinate_to_tuple,
    get_column_letter as col,
    column_index_from_string,
)
from openpyxl.formula.tokenizer import Tokenizer
from collections import defaultdict, Counter

ref = re.compile(r"(?<![\w.])(\$?)([A-Z]{1,3})(\$?)(\d+)(?![\w!])")


def signature(k, f):
    r, c = coordinate_to_tuple(k[1])

    def sub(m):
        a, x, b, y = m.groups()
        return (
            "R"
            + (y if b else f"[{int(y)-r}]")
            + "C"
            + (x if a else f"[{column_index_from_string(x)-c}]")
        )

    try:
        return "".join(
            ref.sub(sub, t.value.upper()) if t.subtype == "RANGE" else t.value
            for t in Tokenizer(f).items
            if t.type != "WHITE-SPACE"
        )
    except Exception:
        return f


def outliers(fs):
    lines = defaultdict(dict)
    for k, f in fs.items():
        r, c = coordinate_to_tuple(k[1])
        v = signature(k, f)
        lines[k[0], 0, r][c] = lines[k[0], 1, c][r] = (v, k)
    hits = set()
    for line in lines.values():
        for start in line:
            if all(i in line for i in range(start, start + 5)):
                block = [line[i] for i in range(start, start + 5)]
                v, n = Counter(a for a, k in block).most_common(1)[0]
                if n == 4:
                    hits.update(k for a, k in block if a != v)
    return hits


def audit(fs, nums, errors, targets):
    rows = Counter((s, coordinate_to_tuple(a)[0]) for s, a in fs)
    hard = {
        k
        for k in nums.keys() - fs.keys()
        if rows[k[0], coordinate_to_tuple(k[1])[0]] >= 2
    }
    hits = outliers(fs)
    t = set(targets)
    return dict(
        H1_hits=len(t.intersection(errors)),
        H1_flags=len(errors),
        H2_hits=len(t & hard),
        H2_flags=len(hard),
        H3_tp=len(hits & t),
        H3_fp=len(hits - t),
        H3_fn=len(t - hits),
        negatives=len(fs) - len(t),
    )


def stats(data):
    d = Counter()
    for a in data:
        d.update(a)
    tp, fp, fn = [d[k] for k in ("H3_tp", "H3_fp", "H3_fn")]
    return dict(
        d,
        precision=tp / (tp + fp) if tp + fp else None,
        recall=tp / (tp + fn) if tp + fn else None,
        fpr=fp / d["negatives"],
    )
