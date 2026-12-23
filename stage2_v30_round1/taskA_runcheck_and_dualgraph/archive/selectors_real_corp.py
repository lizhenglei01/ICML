from openpyxl.formula import Tokenizer
from openpyxl.utils import range_boundaries, get_column_letter
import random, re, collections


def refs(sh, f):
    for token in Tokenizer(f).items:
        if token.subtype != "RANGE":
            continue
        sheet, sep, addr = token.value.replace("$", "").rpartition("!")
        sheet = sheet.strip("'").replace("''", "'") if sep else sh
        if not re.fullmatch(r"[A-Za-z]{1,3}\d+(?::[A-Za-z]{1,3}\d+)?", addr):
            continue
        l, u, r, b = range_boundaries(addr)
        for y in range(u, b + 1):
            for x in range(l, r + 1):
                yield sheet, get_column_letter(x) + str(y)


def trace(graph, numbers, t):
    q = collections.deque([t])
    seen = set()
    out = []
    while q:
        p = q.popleft()
        if p in seen:
            continue
        seen.add(p)
        if p in numbers:
            out.append(p)
        q.extend(graph.get(p, []))
    return out


def index(w):
    return {
        (s.title, c.coordinate): c.value
        for s in w
        for c in sorted(s._cells.values(), key=lambda c: (c.row, c.column))
        if type(c.value) in (int, float) or c.data_type == "f"
    }


def select(data, t, k, m, seed, base, root=None):
    nums = {p: v for p, v in data.items() if type(v) in (float, int) and p != t}
    graph = {p: list(refs(p[0], v)) for p, v in data.items() if isinstance(v, str)}
    flat = list(
        dict.fromkeys(x for edges in graph.values() for x in edges if x in nums)
    )
    if m in ("M2", "M3"):
        order = trace(graph, nums, root or t)
    elif m.startswith(("M4", "M5")):
        order = flat
    else:
        order = list(nums)
    if m.endswith("rand") or m in ("M0", "M1"):
        random.Random(seed).shuffle(order)
    order = list(dict.fromkeys(order + list(nums)))[:k]
    f = str(data[t])
    step = 0.1
    hint = None
    if m.startswith(("M1", "M3", "M5")):
        if f.startswith(("=MIN(", "=MAX(")):
            threshold = float(f.rsplit(",", 1)[1][:-1])
            step = min(0.9, max(0.1, 3 * abs(threshold - base) / max(abs(base), 1e-12)))
        if f.startswith("=IF(") and ">" in f:
            hint = next(refs(t[0], f))
            threshold = float(f.split(">")[1].split(",")[0])
    for p in order:
        v = nums[p]
        gap = step * (abs(v) or 1)
        if p == hint:
            gap = max(gap, 1.2 * abs(threshold - v))
        yield [*p, v, v - gap, v + gap]
