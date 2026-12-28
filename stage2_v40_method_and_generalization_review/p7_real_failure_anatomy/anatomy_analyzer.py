# Static review snapshot. Paths, extensions, namespaces and environment references may be placeholders.
from screen_mega_mit import *
from openpyxl.utils import range_boundaries
from openpyxl.formula.translate import Translator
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


A = zipfile.ZipFile("inputs/AstraHigh十四次实测.archive")
B = zipfile.ZipFile(
    "inputs/spreadsheetbench-v2-verified.archive"
)
prefix = next(
    n for n in B.namelist() if n.endswith("/Debugging/dataset.json")
).removesuffix("dataset.json")


def pair(i):
    x = next(x for x in json.loads(B.read(prefix + "dataset.json")) if x["id"] == i)
    return [B.read(prefix + x[k]) for k in ["spreadsheet_path", "golden_response_path"]]


def read(b):
    fs = {}
    vs = {}
    size = {}
    with zipfile.ZipFile(io.BytesIO(b)) as z:
        ss = (
            [
                "".join(t.itertext())
                for t in E.fromstring(z.read("xl/sharedStrings.xml"))
            ]
            if "xl/sharedStrings.xml" in z.namelist()
            else []
        )
        for n, s in sheets(z):
            shared = {}
            size[s] = [0, 0]
            for c in E.fromstring(z.read(n)).iter(N + "c"):
                a = c.get("r")
                k = s, a
                f = c.find(N + "f")
                v = c.findtext(N + "v")
                t = c.get("t", "n")
                if t == "inlineStr":
                    v = "".join(c.itertext())
                if v is None and f is None:
                    continue
                size[s] = list(map(max, size[s], coordinate_to_tuple(a)))
                vs[k] = (
                    ss[int(v)] if t == "s" and v else float(v) if t == "n" and v else v
                )
                if f is not None and f.get("t") != "dataTable":
                    if f.text:
                        fs[k] = "=" + f.text
                        if f.get("si"):
                            shared[f.get("si")] = Translator(fs[k], origin=a)
                    elif f.get("si") in shared:
                        fs[k] = shared[f.get("si")].translate_formula(a)
    return fs, vs, size


def cases():
    for n in A.namelist():
        if n.endswith("/edits.json"):
            e = json.loads(A.read(n))
            a = json.loads(A.read(n.replace("edits", "assessment")))
            yield n.split("/")[1], a, e


def csvrows(p):
    return list(csv.DictReader(p.open(encoding="utf-8-sig")))


def baseline():
    for phase in [4, 5]:
        folder = next(V.glob(f"p{phase}_*"))
        live = csvrows(next(folder.glob("live*/*summary.csv")))
        mf = csvrows(next(folder.glob("*manifest.csv")))
        seen = set()
        for a in live:
            family = a["family"]
            arm = a.get("arm", a.get("dial_level"))
            key = family + "_" + arm
            if key in seen or not int(a["k"]):
                continue
            seen.add(key)
            m = next(
                x
                for x in mf
                if x["family"] == family and x.get("arm", x.get("dial_level")) == arm
            )
            private = folder / "private" / family
            if phase == 4:
                b = (folder / m["workbook"]).read_bytes()
                g = (private / "gold_nocache.workbook").read_bytes()
                targets = [[(x["sheet"], x["cell"])] for x in json.loads(a["repaired"])]
                ops = [x["operator"] for x in json.loads(a["repaired"])]
            else:
                b = (private / (arm + ".workbook")).read_bytes()
                g = (private / "H_healthy.workbook").read_bytes()
                ks = [tuple(x.rsplit("!", 1)) for x in m["addresses"].split(";")]
                width = len(ks) // int(m["blocks"])
                targets = [ks[i : i + width] for i in range(0, len(ks), width)]
                ops = m["operators"].split(";")
            yield "p" + str(phase) + "_" + key, b, g, targets, ops, int(m["k"])


def lo_values(b):
    return {k: float(v) if t == "n" and v else v for k, (t, v) in b.items()}


def prepare():
    cache = {}
    for key, b, g, *_ in baseline():
        print(key, flush=True)
        cache[key] = list(map(lo_values, calc([patch(b), patch(g)])))
    for i in ["04_01", "06_01", "07_02"]:
        b, g = pair(i)
        f, v, _ = read(b)
        h, w, _ = read(g)
        items = [patch(b), patch(g)]
        if i == "04_01":
            for s in ["Balance Sheet", "Cash Flow Statement", "LBO Analysis"]:
                items.append(
                    patch(g, {k: f[k] for k in h if k[0] == s and f.get(k) != h[k]})
                )
        if i == "06_01":
            e = next(e for t, a, e in cases() if t == "x13")
            items.append(
                patch(
                    g,
                    {
                        tuple(k.split("!")): x[1]
                        for k, x in e["actions"].items()
                        if k.startswith("Supporting Schedules!") and k.endswith("44")
                    },
                )
            )
        print(i, flush=True)
        cache[i] = list(map(lo_values, calc(items)))
    return cache


def census():
    result = []
    tables = {}
    for t, a, e in cases():
        i = a["id"]
        if t in ("x01", "x02", "x03", "x04"):
            roots = prior[i]
        else:
            (f, v, _), (g, w, _) = map(read, pair(i))
            tables[i] = set()
            with zipfile.ZipFile(io.BytesIO(pair(i)[0])) as z:
                for n, s in sheets(z):
                    if b"dataTable" not in z.read(n):
                        continue
                    for dt in E.fromstring(z.read(n)).iter(N + "f"):
                        if dt.get("t") != "dataTable":
                            continue
                        l, r, h, b = range_boundaries(dt.get("ref"))
                        for y in range(r, b + 1):
                            for c in range(l, h + 1):
                                k = s, col(c) + str(y)
                                if (c, y) != (l, r) and v.get(k) != w.get(k):
                                    tables[i].add("!".join(k))
            roots = {"!".join(k) for k in f.keys() | g.keys() if f.get(k) != g.get(k)}
            if i == "03_10":
                assert (v["LBO", "C14"], w["LBO", "C14"]) == (1, 0.01)
                roots.add("LBO!C14")
            if t in ["c", "d"]:
                if t == "c":
                    prior = {}
                prior[i] = roots
            else:
                sites = json.loads(A.read("evidence/" + t + "/direct_sites.json"))
                assert {x["address"] for x in sites} == roots - (
                    {"LBO!C14"} if i == "03_10" else set()
                ), i
        assert a["output_sha256"] == e["output"] and a["input_sha256"] == e["input"]
        ctr = {}
        for n in A.namelist():
            if n.startswith("evidence/" + t + "/") and n.endswith(".json"):
                j = json.loads(A.read(n))
                if isinstance(j, dict) and "modification_accuracy" in j:
                    ctr[Path(n).stem] = [
                        j["modification_accuracy"],
                        j["regression_failed"],
                    ]
        extras = e["actions"].keys() - roots - tables[i]
        assert len(extras) == e["also_changed_beyond_reference"], t
        result.append(
            dict(
                extra=sorted(extras),
                extra_formula=sum(
                    str(e["actions"][k][1]).startswith("=") for k in extras
                ),
                case=t,
                id=i,
                output=e["output"],
                roots=sorted(roots),
                missed=sorted(roots - e["actions"].keys()),
                extra_including_table_cache=sorted(e["actions"].keys() - roots),
                official_extra=e["also_changed_beyond_reference"],
                controls=ctr,
            )
        )
    return result


def graph(fs, cap=20000):
    up = defaultdict(set)
    down = defaultdict(set)
    for k, x in fs.items():
        try:
            tokens = Tokenizer(x).items
        except Exception:
            continue
        for t in tokens:
            if t.subtype != "RANGE":
                continue
            s, _, a = t.value.replace("$", "").rpartition("!")
            s = s.strip("'").replace("''", "'") or k[0]
            if not re.fullmatch("[A-Za-z]{1,3}[0-9]+(:[A-Za-z]{1,3}[0-9]+)?", a):
                continue
            l, r, h, b = range_boundaries(a)
            if (h - l + 1) * (b - r + 1) > cap:
                continue
            for c in range(l, h + 1):
                for y in range(r, b + 1):
                    p = (s, col(c) + str(y))
                    up[k].add(p)
                    down[p].add(k)
    return up, down


def reach(graph, ks):
    seen = set(ks)
    front = seen
    d = 0
    while front:
        front = {c for k in front for c in graph.get(k, ())} - seen
        seen = seen | front
        d += bool(front)
    return seen - set(ks), d


def check(v):
    return {
        k
        for k, x in v.items()
        if isinstance(x, str)
        and len(x) < 70
        and re.search(
            r"^(?:balance\?|check\b|balance check|balance sheet check|bs check|balance test|in balance)",
            x.strip(),
            re.I,
        )
    }


def num(x):
    return isinstance(x, (int, float))


def anatomy(cache):
    rows = []

    def group(key, b, g, blocks, ops, count, clusters):
        f, v, size = read(b)
        h, w, _ = read(g)
        u, d = graph(h)
        broken, gold, *isol = cache[key]
        if key in ("04_01", "07_02"):
            broken, gold = v, w
        if key == "06_01":
            f = h.copy()
            actions = next(e["actions"] for t, a, e in cases() if t == "x13")
            for k in blocks[0]:
                f[k] = actions["!".join(k)][1]
            broken = isol[0]
            gold = cache[key][1]
        flags = outliers(f)
        checks = {(s, coordinate_to_tuple(a)[0]) for s, a in check(w)}
        for j, (ks, op) in enumerate(zip(blocks, ops)):
            s, a = ks[0]
            r, c = coordinate_to_tuple(a)
            label = next(
                (
                    w[s, col(z) + str(r)]
                    for z in range(1, c)
                    if isinstance(w.get((s, col(z) + str(r))), str)
                ),
                None,
            )
            bv = [broken.get(k) for k in ks]
            gv = [gold.get(k) for k in ks]
            err = [abs(x - y) if num(x) and num(y) else None for x, y in zip(bv, gv)]
            rel = [x / abs(y) if x != None and y else None for x, y in zip(err, gv)]
            mask = next(
                (i for i, x in enumerate(err) if x == None or x > 1e-8), len(ks)
            )
            downstream, depth = reach(d, ks)
            similar = []
            for k in ks:
                rr, cc = coordinate_to_tuple(k[1])
                near = [
                    (s, col(xx) + str(yy))
                    for xx, yy in [
                        (cc - 1, rr),
                        (cc + 1, rr),
                        (cc, rr - 1),
                        (cc, rr + 1),
                    ]
                    if xx > 0 and yy > 0
                ]
                similar.extend(
                    signature(k, f[k]) == signature(n, f[n])
                    for n in near
                    if n in f and k in f
                )
            test = isol[j] if key == "04_01" else broken
            balance = [
                (k[1], test.get(k), cache[key][1].get(k))
                for k in h
                if (k[0], coordinate_to_tuple(k[1])[0]) in checks and k in downstream
            ]
            rows.append(
                dict(
                    group={"04_01": 1 if j == 2 else 2, "06_01": 3, "07_02": 4}.get(
                        key, 5
                    ),
                    key=key,
                    sheet=s,
                    addresses=[a for _, a in ks],
                    operator=op,
                    sheets=len(size),
                    formula_sheets=len(set(k[0] for k in f)),
                    formulas=len(f),
                    nonempty=len(v),
                    cross_ratio=sum("!" in x for x in f.values()) / len(f),
                    clusters=clusters,
                    sites=count,
                    sheet_index=list(size).index(s) + 1,
                    dimensions=size[s],
                    label=label,
                    explicit_arithmetic=bool(label and re.search(r"=|\+| - ", label)),
                    broken_formula=[f.get(k, v.get(k)) for k in ks],
                    gold_formula=[h[k] for k in ks],
                    broken=bv,
                    gold=gv,
                    abs_diff=err,
                    relative=rel,
                    leading_zero_mask_periods=mask,
                    valid_prefix=(
                        sum(
                            num(v.get(("BS Ann", c + "33")))
                            for c in "BCDEFGHIJKLMNOPQRS"[:14]
                        )
                        if key == "06_01"
                        else None
                    ),
                    blank_suffix=(
                        sum(
                            v.get(("BS Ann", c + "33")) is None
                            for c in "BCDEFGHIJKLMNO"
                        )
                        if key == "06_01"
                        else None
                    ),
                    excel_errors=sum(str(x).startswith("#") for x in bv),
                    numeric_nonzero=sum(num(x) and x != 0 for x in bv),
                    same_order=sum(
                        x != None and 0.1 <= abs(y / z) <= 10
                        for x, y, z in zip(rel, bv, gv)
                    ),
                    H3=len(flags.intersection(ks)),
                    neighbor_similarity=(
                        sum(similar) / len(similar) if similar else None
                    ),
                    upstream_depth=reach(u, ks)[1],
                    fanout=len(downstream),
                    balance_rows=len(checks),
                    reachable_checks=balance,
                )
            )

    for i in ["04_01", "06_01", "07_02"]:
        b, g = pair(i)
        f, v, _ = read(b)
        h, w, _ = read(g)
        roots = [k for k in h if f.get(k) != h[k]]
        if i == "04_01":
            blocks = [
                sorted(k for k in roots if k[0] == s)
                for s in ["Balance Sheet", "Cash Flow Statement", "LBO Analysis"]
            ]
            ops = ["double_count", "double_count", "omit_cash"]
        if i == "06_01":
            blocks = [[("Supporting Schedules", c + "44") for c in "FGHIJKLMNOPQRS"]]
            ops = ["extra_cross_sheet"]
        if i == "07_02":
            blocks = [[k] for k in sorted(roots)]
            ops = ["hardcode"] * len(blocks)
        group(
            i,
            b,
            g,
            blocks,
            ops,
            len(roots),
            len(set((s, coordinate_to_tuple(a)[0]) for s, a in roots)),
        )
    for key, b, g, blocks, ops, k in baseline():
        group(key, b, g, blocks, ops, k, len(blocks))
    return rows


def export(cache):
    rows = anatomy(cache)
    scores = {}
    for name in ["04_01_C", "06_01", "07_02"]:
        folder = (
            "hard2_paired_diagnosis"
            if name.endswith("_C")
            else "hard10_conservative_guard"
        )
        j = json.loads(
            next(V.glob("p3*/" + folder + "/" + name + ".score.json")).read_text()
        )
        scores[name] = {
            k: j.get("summary", j).get(k)
            for k in ["correct", "targets", "official_pass", "regression"]
        }
        if "omissions" in j:
            scores[name].update(omissions=j["omissions"], special=j["special"])
    for phase in [4, 5]:
        live = csvrows(next(V.glob(f"p{phase}*/live*/*summary.csv")))
        scores["p" + str(phase)] = {
            k: sum(int(x[k]) if x[k].isdigit() else x[k] == "True" for x in live)
            for k in (
                ["repaired_targets", "k", "full_pass"]
                if phase == 4
                else [
                    "blocks_repaired_count",
                    "total_blocks",
                    "cells_repaired_count",
                    "k",
                    "strict_full_pass",
                ]
            )
        }
    f, v, _ = read(pair("06_01")[0])
    horizon = dict(
        source=[v.get(("BS Ann", c + "33")) for c in "BCDEFGHIJKLMNO"],
        headers=[v.get(("BS Ann", c + "15")) for c in "BCDEFGHIJKLMNO"],
        years=[v["Supporting Schedules", c + "7"] for c in "FGHIJKLMNOPQRS"],
        native=[v["Supporting Schedules", c + "44"] for c in "FGHIJKLMNOPQRS"],
        roll=[f.get(("Supporting Schedules", "K" + str(r))) for r in range(40, 45)],
    )
    f, v, _ = read(pair("04_01")[0])
    checks = dict(
        cash=[v["LBO Analysis", c + "38"] for c in "EFGHI"],
        debt32=[v["Balance Sheet", c + "32"] for c in "JKLMN"],
        native_check=[v["Balance Sheet", c + "61"] for c in "JKLMN"],
        lo_checks=[
            [vs.get(("Balance Sheet", c + "61")) for c in "JKLMN"]
            for vs in cache["04_01"]
        ],
    )
    data = dict(
        model_calls=0,
        gemini_calls=0,
        network_calls=0,
        rows=rows,
        scores=scores,
        horizon=horizon,
        checks=checks,
        census=census(),
    )
    (R / "real_failure_anatomy.json").write_text(
        json.dumps(data, ensure_ascii=False, indent=2)
    )
    with (R / "real_failure_anatomy.csv").open("w", encoding="utf-8-sig") as out:
        writer = csv.DictWriter(out, fieldnames=rows[0])
        writer.writeheader()
        for row in rows:
            writer.writerow(
                {
                    k: json.dumps(v, ensure_ascii=False) if isinstance(v, list) else v
                    for k, v in row.items()
                }
            )


if __name__ == "__main__":
    export(prepare())
