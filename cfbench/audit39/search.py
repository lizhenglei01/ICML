"""One-pass, bounded retrieval; no business admission from text similarity."""

from cfbench.audit34.common import D, F, R, O, read, sha, dep, same, gold
from openpyxl.utils.cell import coordinate_to_tuple
from openpyxl.utils.datetime import from_excel
import json, collections, math, re, time

L = D / "audit39"


def save(name, data):
    with (L / name).open("x") as h:
        json.dump(data, h, ensure_ascii=False, indent=1)


def header(v, fmt):
    if isinstance(v, (float, int)) and "yy" in fmt.lower() and 25000 < v < 90000:
        return str(from_excel(v).date())
    s = str(v).upper().strip().removesuffix(".0")
    if re.fullmatch(r"(?:(?:[1-4]Q|Q[1-4])?FY\s?\d{2,4}|(?:19|20)\d\d)[AEP]?", s):
        return s


def words(x):
    return set(re.findall("[a-z0-9]+", x.lower())) - set(
        "the of as a by and in for to at is on or vs less add total net".split()
    ) | ({"net"} if re.search(r"\bnet\b", x, re.I) else set())


def scan(f):
    start = time.monotonic()
    src = D / "audit37/private" / (f + ".json")
    assert (
        sha(src) == read(D / "audit37/inventory.json")["private/" + src.name]["sha256"]
    )
    assert sha(gold(f)) == read(O / "registration_v2.json")["families"][f]["gold_sha"]
    b = read(src)
    excluded = set()
    for key, v in read(O / (f + ".build.json")).items():
        if "trials" in v:
            for t in v["trials"]:
                if t["source"]:
                    excluded.add((tuple(t["target"]), tuple(t["source"])))
    rec = {}
    index = collections.defaultdict(set)
    num = collections.Counter()
    for s, tab in b.items():
        labels = collections.defaultdict(list)
        dates = collections.defaultdict(list)
        for c, (x, v, fmt) in tab.items():
            row, col = coordinate_to_tuple(c)
            hd = header(v, fmt)
            if hd:
                dates[col].append((row, c, hd))
            elif type(x) == str and not x.startswith("=") and words(x):
                labels[row].append((col, c, x))
        for c, (x, v, fmt) in tab.items():
            if (
                type(v) not in (int, float)
                or not math.isfinite(v)
                or v == 0
                or "yy" in fmt.lower()
            ):
                continue
            row, col = coordinate_to_tuple(c)
            formula = str(x).startswith("=")
            num["numeric"] += 1
            num["formulas"] += formula
            label = max((a for a in labels[row] if a[0] < col), default=None)
            if not label:
                continue
            date = max((a for a in dates[col] if a[0] < row), default=None)
            terms = words(label[2])
            k = (s, c)
            rec[k] = dict(
                row=row,
                label=label[1:],
                terms=sorted(terms),
                header=date[1:] if date else None,
                formula=formula,
                unit="percent" if "%" in fmt else "numeric",
                raw=x,
                value=v,
                format=fmt,
            )
            for w in terms:
                index[w].add(k)
    num["labelled"] = len(rec)
    num["labelled_formulas"] = sum(x["formula"] for x in rec.values())
    possible = []
    limit = False
    for k, a in sorted(rec.items()):
        if not a["formula"]:
            continue
        terms = set(a["terms"])
        for j in sorted(set.union(*(index[w] for w in terms))):
            if j[0] == k[0]:
                continue
            d = rec[j]
            z = set(d["terms"])
            score = len(terms & z) / len(terms | z)
            if score < 0.5:
                continue
            if num["scanned"] == 300000:
                limit = True
                break
            num["scanned"] += 1
            if (k, j) in excluded:
                num["old_pair"] += 1
                continue
            if a["unit"] != d["unit"]:
                num["format_class"] += 1
                continue
            if same(a["value"], d["value"]):
                num["equal"] += 1
                continue
            if not 0.5 <= d["value"] / a["value"] <= 1.5:
                num["ratio_sign"] += 1
                continue
            both = bool(a["header"] and d["header"])
            match = both and a["header"][1] == d["header"][1]
            possible.append((not match, -score, not both, k, j))
        if limit:
            break
    num["prefilter"] = len(possible)
    # A difference in value alone does not rule out shared sources.
    graph = {}

    def trace(k):
        if k in graph:
            return graph[k]
        seen = set()
        todo = [k]
        leaves = set()
        ambig = []
        while todo:
            node = todo.pop()
            if node in seen:
                continue
            seen.add(node)
            s, c = node
            x = b.get(s, {}).get(c, [None])[0]
            if str(x).startswith("="):
                try:
                    r = list(dep.refs(s, x))
                except Exception:
                    r = []
                if not r or re.search(
                    r"\b(OFFSET|INDIRECT|CHOOSE|INDEX)\(|\$?[A-Z]+:\$?[A-Z]+", x, re.I
                ):
                    ambig.append(node)
                todo.extend(r)
            elif x is not None:
                leaves.add(node)
        graph[k] = seen, leaves, ambig
        return graph[k]

    unique = set()
    rows = []
    for _, neg, __, k, j in sorted(possible):
        a, d = rec[k], rec[j]
        rid = (k[0], a["row"], j[0], d["row"])
        if rid in unique:
            num["repeat_row"] += 1
            continue
        unique.add(rid)
        if len(rows) >= 12:
            num["over_cap"] += 1
            continue
        u, l, x = trace(k)
        v, t, y = trace(j)
        ancestry = (
            "cycle_if_inserted"
            if k in v
            else (
                "upstream_component"
                if j in u
                else (
                    "same_leaves"
                    if l and l == t
                    else "some_shared" if l & t else "no_shared_found"
                )
            )
        )
        rows.append(
            dict(
                target=k,
                source=j,
                left=a,
                right=d,
                score=-neg,
                ancestry=ancestry,
                shared=len(l & t),
                uncertain_nodes=len(x) + len(y),
            )
        )
    num["review"] = len(rows)
    assert num["scanned"] == sum(
        num[t] for t in ["old_pair", "format_class", "equal", "ratio_sign", "prefilter"]
    )
    return dict(counts=num, limit=limit, rows=rows, seconds=time.monotonic() - start)


if __name__ == "__main__":
    assert (
        sha(L / "frozen.json")
        == "532e089346e5846c6694cbcc05c0766ee764792455d0743a3ae8114b6e38e595"
    )
    assert sha(R / "cfbench/audit38/gate.py") == read(L / "frozen.json")["gate"]
    for f in F:
        data = scan(f)
        save("private/" + f + ".json", data)
        print(f, data["counts"], flush=True)
