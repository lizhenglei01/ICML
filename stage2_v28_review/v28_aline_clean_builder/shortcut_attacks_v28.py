"""Frozen before generating the evaluation cohort. No labels, seeds or file names."""

from collections import Counter
from zipfile import ZipFile
from xml.etree import ElementTree as ET
from openpyxl import load_workbook


def preserved(path, w):
    result = set()
    with ZipFile(path) as z:
        for i, s in enumerate(
            (s for s in w if any(c.comment for row in s for c in row)), 1
        ):
            root = ET.fromstring(z.read(f"xl/comments/comment{i}.xml"))
            for c in root.findall(".//{*}comment"):
                if any(
                    t.get("{http://www.w3.org/XML/1998/namespace}space") == "preserve"
                    for t in c.iter()
                ):
                    result.add((s.title, c.get("ref")))
    return result


def predict(path):
    w = load_workbook(path)
    marks = preserved(path, w)
    ledger = w["ApprovalLedger"]
    order = [c.value for c in ledger["A"][1:]]
    rows = {k: ledger.cell(i, 2) for i, k in enumerate(order, 2)}
    data = {}
    for s in w:
        if not s.title.startswith("Ops_"):
            continue
        for r in range(3, 8):
            k, b, c, d, e, _, _, h = [s.cell(r, j).value for j in range(1, 9)]
            x = s.cell(r, 8)
            a = rows[k]
            comment = x if x.comment else a
            t = comment.comment.text if comment.comment else ""
            raw = s.cell(r, 9).value or a.value
            expected = round(b * (c - d) * (1 - e), 2)
            actual = expected if x.data_type == "f" else h
            data[k] = (
                len(raw),
                len(t),
                bool(t)
                and (
                    t != t.rstrip()
                    or (comment.parent.title, comment.coordinate) in marks
                ),
                bool(t),
                x.data_type,
                actual,
                abs(actual - expected),
                int(s.title.split("_")[1]),
                r,
            )
    w.close()

    def outlier(j):
        counts = Counter(v[j] for v in data.values())
        return next((k for k, v in data.items() if counts[v[j]] == 1), None)

    def extreme(j):
        return max(data, key=lambda k: data[k][j])

    def unique(j):
        return sum(v[j] == max(x[j] for x in data.values()) for v in data.values()) == 1

    def vote(k, flag):
        return {"guess": k, "bad": bool(flag)}

    results = {}
    for name, j in [("cell_length", 0), ("comment_length", 1), ("unique_type", 4)]:
        k = outlier(j)
        results[name] = vote(k, k)
    for name, j in [("whitespace_xml", 2), ("unique_comment", 3)]:
        ks = [k for k, v in data.items() if v[j]]
        results[name] = vote(ks[0] if len(ks) == 1 else None, len(ks) == 1)
    last = list(data)[-1]
    high = max(data, key=lambda k: data[k][7:])
    end = order[-1]
    for name, k in [
        ("last_candidate", last),
        ("max_sheet", high),
        ("ledger_endpoint", end),
    ]:
        results[name] = vote(k, data[k][4] == "n")
    results["numeric_max"] = vote(extreme(5), unique(5))
    results["downstream"] = vote(
        extreme(6) if data[extreme(6)][6] > 0.005 else None, data[extreme(6)][6] > 0.005
    )
    return results
