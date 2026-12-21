import sys, json, io
from collections import Counter
from fractions import Fraction
from openpyxl import load_workbook
from openpyxl.formula.translate import Translator


def classify(cells, r, c):
    cell = cells[r, c]
    record = dict(addr=cell.coordinate, axes=[])
    if not isinstance(cell.value, str):
        return record | dict(status="unsupported")
    try:
        Translator(cell.value, origin=cell.coordinate)
    except Exception:
        return record | dict(status="unsupported")
    best = None
    for dr, dc in ((0, 1), (1, 0)):
        votes = Counter()
        for sign in (-1, 1):
            for step in range(1, 5):
                near = cells.get((r + sign * step * dr, c + sign * step * dc))
                if near is None or not isinstance(near.value, str):
                    break
                try:
                    v = Translator(
                        near.value, origin=near.coordinate
                    ).translate_formula(cell.coordinate)
                except Exception:
                    break
                votes[v] += 1
        n = sum(votes.values())
        axis = dict(n=n)
        if n >= 2:
            expr, k = votes.most_common(1)[0]
            if 3 * k >= 2 * n:
                axis.update(expected=expr, support=k, match=expr == cell.value)
                if expr != cell.value and (best is None or (k, Fraction(k, n)) > best):
                    best = k, Fraction(k, n)
                    record.update(score=[k, n], winning_axis=len(record["axes"]))
        record["axes"].append(axis)
    if best:
        status = "candidate"
    elif any("match" in a for a in record["axes"]):
        status = "match"
    elif any(a["n"] >= 2 for a in record["axes"]):
        status = "no_consensus"
    else:
        status = "insufficient"
    return record | dict(status=status)


def rank(rows):
    def key(x):
        k, n = x["score"]
        return k, Fraction(k, n)

    counts = Counter(key(x) for x in rows if "score" in x)
    ranks = {}
    start = 1
    for score in sorted(counts, reverse=True):
        ranks[score] = [start, start + counts[score] - 1]
        start += counts[score]
    for x in rows:
        if "score" in x:
            x["rank"] = ranks[key(x)]
    return rows


def predict(data):
    w = load_workbook(io.BytesIO(data), data_only=False, keep_links=False)
    rows = []
    for sheet in w.worksheets:
        cells = {k: v for k, v in sheet._cells.items() if v.data_type == "f"}
        rows.extend(classify(cells, *k) | dict(sheet=sheet.title) for k in cells)
    w.close()
    return rank(rows)


if __name__ == "__main__":
    json.dump(predict(sys.stdin.buffer.read()), sys.stdout)
