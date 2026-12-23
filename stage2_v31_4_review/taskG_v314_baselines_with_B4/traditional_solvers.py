"""Public bytes in, edit and decision out. B3 is ExceLint 风格自研启发式复现（heuristic reproduction，非原版 ExceLint 工具）."""

from collections import Counter, defaultdict
from io import BytesIO
from math import log2
import random, re
from openpyxl import load_workbook
from openpyxl.formula.translate import Translator
from openpyxl.formula import Tokenizer
from openpyxl.utils import column_index_from_string

NOTE = "ExceLint 风格自研启发式复现（heuristic reproduction，非原版 ExceLint 工具）"
NAMES = ["B0_Random", "B1_NeighborCopy", "B2_FormulaConsensus", "B3_ExceLintStyle"]


def address(c):
    return c.parent.title + "!" + c.coordinate


def fingerprint(c, sheets):
    if c.data_type != "f":
        return ((), ("numeric",))
    vectors = []
    ops = []
    for t in Tokenizer(c.value).items:
        if t.type == "WHITE-SPACE":
            continue
        if t.subtype != "RANGE":
            ops.append(t.value.upper())
            continue
        sheet, _, ref = t.value.rpartition("!")
        idx = sheets[c.parent.title]
        offset = (
            sheets.get(sheet.strip("'").replace("''", "'"), sheet) if sheet else idx
        )
        for endpoint in ref.split(":"):
            match = re.fullmatch(r"(\$?)([A-Za-z]{1,3})(\$?)(\d+)", endpoint)
            if not match:
                ops.append(endpoint)
                continue
            a, x, b, y = match.groups()
            vectors.append(
                (
                    offset - idx if isinstance(offset, int) else offset,
                    int(y) - c.row,
                    column_index_from_string(x) - c.column,
                )
            )
            ops.append(("ref", a, b))
    return tuple(vectors), tuple(ops)


def segments(cells, gap):
    for axis in (0, 1):
        groups = defaultdict(list)
        for pos, c in cells.items():
            groups[pos[axis]].append((pos[1 - axis], c))
        for group in groups.values():
            run = []
            prev = 0
            for i, c in sorted(group):
                if i - prev > gap + 1:
                    if len(run) >= 3:
                        yield run
                    run = []
                run.append(c)
                prev = i
            if len(run) >= 3:
                yield run


def translated(a, b):
    try:
        return Translator(a.value, origin=a.coordinate).translate_formula(b.coordinate)
    except Exception:
        return None


def anomalies(ws, cells, mode, sheets):
    fp = {c: fingerprint(c, sheets) for c in cells.values()}
    norm = {
        c: (
            Translator(c.value, origin=c.coordinate).translate_formula("JZZ500000")
            if c.data_type == "f"
            else None
        )
        for c in cells.values()
    }
    for line in segments(cells, 2 if mode == 2 else 0):
        if mode == 1:
            for i, c in enumerate(line):
                near = line[
                    max(0, min(i - 1, len(line) - 3)) : max(
                        0, min(i - 1, len(line) - 3)
                    )
                    + 3
                ]
                a, b = [x for x in near if x != c]
                if fp[a][0] and norm[a] == norm[b] != norm[c]:
                    yield c, a, 1, "two adjacent translations agree"
        elif mode == 2:
            ((key, n),) = Counter(norm[x] for x in line).most_common(1)
            if key and n == len(line) - 1 and n / len(line) >= 2 / 3:
                c = next(x for x in line if norm[x] != key)
                a = next(x for x in line if norm[x] == key)
                if fp[a][0]:
                    yield c, a, n / len(line), f"{n}/{len(line)} consensus"
        else:
            for i, c in enumerate(line):
                others = [x for x in line[max(0, i - 4) : i + 5] if x != c]
                counts = Counter(fp[x] for x in others)
                ((dom, n),) = counts.most_common(1)
                if not dom[0] or n < 2 or counts[fp[c]]:
                    continue
                p = n / len(others)
                entropy = -sum(
                    v / len(others) * log2(v / len(others)) for v in counts.values()
                )
                u, v = set(dom[0]), set(fp[c][0])
                distance = 1 - len(u & v) / len(u | v)
                if dom[1] != fp[c][1]:
                    distance = max(distance, 0.6)
                score = (
                    p * (0.6 + distance) * len(others) / (len(others) + 1)
                    - entropy * 0.4
                )
                if score > 0.52:
                    a = next(x for x in others if fp[x] == dom)
                    yield c, a, score, f"local entropy={entropy:.3f} distance={distance:.3f}"


def solve(blob, prompt, mode, seed=0):
    w = load_workbook(BytesIO(blob))
    sheets = {s.title: i for i, s in enumerate(w)}
    candidates = {}
    pool = []
    for ws in w:
        cells = {
            pos: c
            for pos, c in ws._cells.items()
            if (c.data_type == "f" and isinstance(c.value, str))
            or type(c.value) in (int, float)
        }
        if mode == 0:
            pool.extend(cells.values())
            continue
        for c, a, score, why in anomalies(ws, cells, mode, sheets):
            f = translated(a, c)
            if not f or f == c.value or "#REF!" in f:
                continue
            # Prefer changes consistent with one shifted endpoint or a frozen expression.
            old, op = fingerprint(c, sheets)
            new, nop = fingerprint(a, sheets)
            if mode > 1:
                if (
                    old
                    and op == nop
                    and len(old) == len(new)
                    and sum(x != y for x, y in zip(old, new)) == 1
                ):
                    score += 1
                elif not old and c.data_type == "f":
                    score += 0.9
            k = (address(c), f)
            candidates[k] = max(
                candidates.get(k, (0, "")), (score, why + " from " + address(a))
            )
    if mode == 0:
        rng = random.Random(bytes([seed]) + blob)
        if pool and rng.random() < 0.5:
            c = rng.choice(pool)
            candidates[address(c), "=1" if c.value != "=1" else "=0"] = (
                1,
                "random edit",
            )
    ranked = sorted(candidates.items(), key=lambda x: -x[1][0])
    if ranked and (mode != 1 or len(ranked) == 1):
        (k, f), (score, reason) = ranked[0]
        return {k: f}, dict(
            action="repair",
            first_cell=k,
            evidence=[reason, f"score={score:.4f}, alternatives={len(ranked)-1}"],
        )
    return {}, dict(
        action="preserve",
        first_cell=None,
        evidence=[f"{len(ranked)} candidates; no unique repair"],
    )
