"""Independent disk-only LO referee. No builder imports."""

import locklo, time

import sys, io, re, math, zipfile, tempfile, subprocess, json, hashlib, csv, random, collections, statistics, os
from pathlib import Path
import secrets, itertools

os.environ["MAX_CONCURRENCY"] = "1"
from lxml import etree as ET
from openpyxl import load_workbook
from openpyxl.formula import Tokenizer
from openpyxl.formula.translate import Translator
from openpyxl.utils import range_boundaries, get_column_letter

ROOT = Path(__file__).resolve().parent
EPS = 1e-10


def sha(b):
    return hashlib.sha256(b).hexdigest()


def num(x):
    return type(x) in (int, float) and math.isfinite(x)


def delta(a, b):
    return num(a) and num(b) and abs(a - b) > EPS


def addr(c):
    return c.parent.title + "!" + c.coordinate


def vals(w):
    return {addr(c): c for s in w for c in s._cells.values() if c.value is not None}


def load(b):
    return load_workbook(io.BytesIO(b))


def save(p, x):
    p.write_text(json.dumps(x, ensure_ascii=False, indent=2))


@locklo.locked
def version():
    v = subprocess.check_output(["libreoffice", "--version"], text=True).strip()
    if "7.3.7.2" not in v:
        raise RuntimeError(v)
    return v


@locklo.locked
def batch(files):
    with tempfile.TemporaryDirectory() as tmp:
        d = Path(tmp)
        out = d / "out"
        out.mkdir()
        for n, b in files.items():
            (d / (n + ".xlsx")).write_bytes(b)
        proc = subprocess.run(
            [
                "libreoffice",
                "-env:UserInstallation=" + (d / "user").as_uri(),
                "--headless",
                "--convert-to",
                "xlsx",
                "--outdir",
                str(out),
                *map(str, sorted(d.glob("*.xlsx"))),
            ],
            capture_output=True,
            timeout=180,
        )
        data = {}
        errors = {}
        for n in files:
            p = out / (n + ".xlsx")
            if proc.returncode or not p.exists():
                errors[n] = ["conversion failed"]
                continue
            vs = vals(load_workbook(p, data_only=True))
            err = [x + " " + str(c.value) for x, c in vs.items() if c.data_type == "e"]
            if err:
                errors[n] = err[:6]
            data[n] = {x: c.value for x, c in vs.items()}
        return data, dict(exit=proc.returncode, errors=errors, files=len(files))


def intervene(blob, k, v):
    sheet, coord = k.rsplit("!", 1)
    f = io.BytesIO()
    with zipfile.ZipFile(io.BytesIO(blob)) as z, zipfile.ZipFile(
        f, "w", zipfile.ZIP_DEFLATED
    ) as out:
        wb = ET.fromstring(z.read("xl/workbook.xml"))
        rel = ET.fromstring(z.read("xl/_rels/workbook.xml.rels"))
        rid = next(
            val
            for s in wb.findall(".//{*}sheet")
            if s.get("name") == sheet
            for a, val in s.attrib.items()
            if a.endswith("}id")
        )
        path = next(t.get("Target") for t in rel if t.get("Id") == rid)
        path = path.lstrip("/") if path.startswith("/") else "xl/" + path
        for n in z.namelist():
            b = z.read(n)
            if n == path:
                xml = ET.fromstring(b)
                node = xml.find(f".//{{*}}c[@r='{coord}']/{{*}}v")
                if node is None:
                    raise ValueError("driver missing")
                node.text = str(v)
                b = ET.tostring(xml)
            out.writestr(zipfile.ZipInfo(n), b, compress_type=zipfile.ZIP_DEFLATED)
    return f.getvalue()


def links(w):
    deps = {}
    rev = collections.defaultdict(set)
    for k, c in vals(w).items():
        if c.data_type != "f":
            continue
        deps[k] = []
        for t in Tokenizer(c.value).items:
            if t.subtype != "RANGE":
                continue
            v = t.value
            if v in w.defined_names:
                v = w.defined_names[v].attr_text
            s, r = v.rsplit("!", 1) if "!" in v else (c.parent.title, v)
            try:
                x, y, z, q = range_boundaries(r)
                if (z - x + 1) * (q - y + 1) > 10000:
                    continue
            except (TypeError, ValueError):
                continue
            for row in range(y, q + 1):
                for col in range(x, z + 1):
                    a = (
                        s.strip("'").replace("''", "'")
                        + "!"
                        + get_column_letter(col)
                        + str(row)
                    )
                    deps[k].append(a)
                    rev[a].add(k)
    return deps, rev


def reach(graph, k):
    seen = set()
    todo = [k]
    while todo:
        a = todo.pop()
        if a in seen:
            continue
        seen.add(a)
        todo.extend(graph.get(a, ()))
    return sorted(seen - {k})


def heading(c):
    return next(
        (
            a.value.strip()
            for a in reversed(c.parent[c.row][: c.column - 1])
            if a.data_type == "s"
            and isinstance(a.value, str)
            and a.value.strip() not in ("", "X")
        ),
        "",
    )


def drivers(h, dep, k):
    vs = vals(h)
    eligible = []
    for a in reach(dep, k):
        c = vs.get(a)
        if (
            not c
            or not num(c.value)
            or c.is_date
            or abs(c.value) < 10
            or abs(c.value) >= 1e12
            or 1900 <= c.value <= 2100
            or "%" in c.number_format
        ):
            continue
        if any(c.coordinate in dv for dv in c.parent.data_validations.dataValidation):
            continue
        if re.search(
            r"(?i)\b(id|code|year|date|identifier|scenario|switch|flag|index)\b",
            heading(c),
        ):
            continue
        eligible.append(a)
    return [(x, vs[x].value + j) for x in eligible[:2] for j in (-1, 1)]


def agrees(a, b):
    if not a or not b or a.data_type != "f" or b.data_type != "f":
        return False
    try:
        return (
            Translator(a.value, origin=a.coordinate).translate_formula(b.coordinate)
            == b.value
        )
    except Exception:
        return False


def blind_hits(w):
    # Derive every segment separately from this workbook alone.
    bad = set()
    for sheet in w:
        lanes = collections.defaultdict(dict)
        labels = collections.defaultdict(list)
        for c in sorted(sheet._cells.values(), key=lambda c: (c.row, c.column)):
            if (
                c.data_type in ("s", "inlineStr")
                and isinstance(c.value, str)
                and c.value.strip()
            ):
                labels[c.row].append(c.value.strip())
            if c.data_type == "f" or num(c.value):
                lanes["row", c.row][c.column] = c
                lanes["column", c.column, tuple(labels[c.row])][c.row] = c
        for lane in lanes.values():
            for _, segment in itertools.groupby(
                enumerate(sorted(lane)), lambda p: p[1] - p[0]
            ):
                row = [lane[i] for _, i in segment]
                if len(row) < 3:
                    continue
                # Walk each possible interruption independently. Never extrapolate endpoints.
                for j, c in enumerate(row[1:-1], 1):
                    if agrees(c, row[j - 1]) or agrees(c, row[j + 1]):
                        continue
                    for a in row[:j]:
                        if a.data_type != "f" or agrees(a, c):
                            continue
                        if not any(agrees(a, b) for b in row[j + 1 :]):
                            continue
                        if num(c.value) and c.value == 0:
                            try:
                                expected = (
                                    Translator(a.value, origin=a.coordinate)
                                    .translate_formula(c.coordinate)[1:]
                                    .replace("$", "")
                                )
                                name, pos = (
                                    expected.rsplit("!", 1)
                                    if "!" in expected
                                    else (sheet.title, expected)
                                )
                                if (
                                    re.fullmatch("[A-Za-z]+[0-9]+", pos)
                                    and w[name.strip("'").replace("''", "'")][pos].value
                                    == "."
                                ):
                                    continue
                            except Exception:
                                pass
                        bad.add(addr(c))
                        break
    return sorted(bad)


def scan(h, u, baseline=None):
    return [blind_hits(h), blind_hits(u)]


def xml_signature(blob):
    signature = {}
    with zipfile.ZipFile(io.BytesIO(blob)) as z:
        for n in z.namelist():
            if not re.fullmatch(r"xl/worksheets/[^/]+[.]xml", n):
                continue
            for c in ET.fromstring(z.read(n)).iterfind(".//{*}c"):
                if c.find("{*}f") is None:
                    continue
                vs = c.findall("{*}v")
                signature[n, c.get("r")] = (
                    tuple(sorted(c.attrib.items())),
                    tuple(sorted(c.find("{*}f").attrib.items())),
                    tuple(ET.QName(ch).localname for ch in c),
                    tuple(v.text for v in vs),
                )
    return signature


def xml_equal(u, h):
    sig = xml_signature(u)
    return bool(sig) and sig == xml_signature(h)


def diff(w, z):
    a, b = vals(w), vals(z)
    return sorted(
        k
        for k in a.keys() | b.keys()
        if k not in a or k not in b or a[k].value != b[k].value
    )


def pairmap(h, ah, k, ak, dep):
    ad, _ = links(ah)
    hv, av = vals(h), vals(ah)
    mapping = {}
    todo = [(k, ak)]
    while todo:
        x, y = todo.pop()
        if x not in dep and y in ad and len(ad[y]) == 1:
            leaf = ad[y][0]
            if (
                av[y].column != av[leaf].column
                or av[y].value.replace("$", "").replace("'", "") != "=" + leaf
            ):
                raise ValueError("invalid input alias")
            y = leaf
        if x in mapping:
            if mapping[x] != y:
                raise ValueError("inconsistent reference")
            continue
        if x not in dep:
            if not y.startswith("Inputs!") or hv[x].value != av[y].value:
                raise ValueError("unequal leaf")
        else:
            if len(dep[x]) != len(ad[y]):
                raise ValueError("arity")
            todo.extend(zip(dep[x], ad[y]))
        mapping[x] = y
    return mapping


HIST = ROOT.parents[1] / "v31_3_taskH_builder_ablation"


def readstates(folder):
    return {s: (folder / (s + ".xlsx")).read_bytes() for s in "CKUH"}


def prepare(folder):
    b = readstates(folder)
    h = load(b["H"])
    (k,) = diff(h, load(b["C"]))
    dep, rev = links(h)
    p = drivers(h, dep, k)
    files = dict(b)
    for i, (x, v) in enumerate(p):
        for s in "HU":
            files[s + str(i)] = intervene(b[s], x, v)
    sd = folder / "shared" if (folder / "shared").exists() else folder
    a = {}
    mp = {}
    error = None
    if (sd / "AH.xlsx").exists():
        try:
            a = {"A" + s: (sd / ("A" + s + ".xlsx")).read_bytes() for s in "CKUH"}
            files.update(a)
            ah = load(a["AH"])
            (ak,) = diff(ah, load(a["AC"]))
            mp = pairmap(h, ah, k, ak, dep)
            for i, (x, v) in enumerate(p):
                for s in ["AH", "AU"]:
                    files[s + str(i)] = intervene(a[s], mp[x], v)
        except Exception as ex:
            error = repr(ex)
    return files, k, p, mp, error


def plans():
    for root, rows in [
        (HIST, json.loads((HIST / "build.json").read_text())["rows"]),
        (ROOT, json.loads((ROOT / "plus.json").read_text())),
    ]:
        for x in rows:
            yield root / "private" / x["folder"]


def populate():
    import pickle

    print(version(), flush=True)
    cache = ROOT / "cache"
    cache.mkdir(exist_ok=True)
    todo_by_rep = [{}, {}]
    for folder in list(plans()) + list((ROOT / "private").glob("fixed_extra*")):
        if not (folder / "H.xlsx").exists():
            continue
        files, *_ = prepare(folder)
        for rep in [0, 1]:
            todo_by_rep[rep].update(
                {
                    sha(b): b
                    for s, b in files.items()
                    if (not rep or s in "CKUH")
                    and not (cache / (str(rep) + sha(b))).exists()
                }
            )
    for rep, group in enumerate(todo_by_rep):
        for offset in range(0, len(group), 40):
            todo = dict(list(group.items())[offset : offset + 40])
            t = time.monotonic() - locklo.wait
            data, log = batch(todo)
            assert not log["exit"] and set(data) == set(todo)
            log.update(
                seconds=time.monotonic() - locklo.wait - t,
                folder="pooled",
                rep=rep,
                hashes=list(todo),
            )
            with open("conversions.jsonl", "a") as f:
                f.write(json.dumps(log) + "\n")
            for d in todo:
                (cache / (str(rep) + d)).write_bytes(
                    pickle.dumps((data[d], log["errors"].get(d)))
                )
            print("pooled", rep, len(todo), flush=True)


def structural(files, prefix):
    c, k, u, h = [files[prefix + s] for s in "CKUH"]
    w, z, empty = map(load, [h, u, c])
    (target,) = diff(w, empty)
    pre, bad = scan(w, z)
    return dict(
        target=target,
        blank=target not in vals(empty),
        identical=k == u,
        xml=xml_equal(u, h),
        edit=diff(w, z) == [target] and vals(w)[target].data_type == "f",
        preexisting=pre,
        violations=bad,
        unique=not pre and bad == [target],
    )


def clean(s):
    return all(s[k] for k in ["blank", "identical", "xml", "edit"])


def skeleton(c):
    return tuple(
        "REF" if t.subtype == "RANGE" else t.value
        for t in Tokenizer(c.value).items
        if t.type != "WHITE-SPACE"
    )


def downstream_map(h, a, mp, k):
    d, r = links(h)
    ad, ar = links(a)
    v, av = vals(h), vals(a)
    left = reach(r, k)
    right = reach(ar, mp[k])
    # Extend a rooted correspondence by operand position. Never match on U output.
    known = mp.copy()
    pending = set(left)
    while pending:
        changed = False
        for x in sorted(pending):
            if not any(t in known and (t == k or t in left) for t in d[x]):
                continue
            options = []
            for y in right:
                if (
                    y in known.values()
                    or skeleton(v[x]) != skeleton(av[y])
                    or len(d[x]) != len(ad[y])
                ):
                    continue
                if all(
                    t not in known
                    or known[t] == u
                    or (known[t].startswith("Inputs!") and ad.get(u) == [known[t]])
                    for t, u in zip(d[x], ad[y])
                ):
                    options.append(y)
            if len(options) > 1:
                options = [
                    y
                    for y in options
                    if heading(av[y]).split(" | ")[-1] == heading(v[x])
                ]
            if len(options) == 1:
                known[x] = options[0]
                pending.remove(x)
                changed = True
        if not changed:
            raise ValueError("unresolved downstream " + str(pending))
    return {x: known[x] for x in left}


def calculate(files, cached):
    if not cached:
        d, l = batch(files)
        s, ll = batch({x: files[x] for x in "CKUH"})
        return d, s, l["errors"], ll["errors"]
    import pickle

    def get(tags, i):
        data = {}
        err = {}
        for tag in tags:
            data[tag], e = pickle.loads(
                (ROOT / "cache" / (str(i) + sha(files[tag]))).read_bytes()
            )
            if e:
                err[tag] = e
        return data, err

    d, e = get(files, 0)
    s, ee = get("CKUH", 1)
    return d, s, e, ee


def score(folder, cached=False):
    r = dict(
        valid=False,
        matched=False,
        joint=False,
        stable=False,
        witness=False,
        unique=False,
    )
    if not (folder / "H.xlsx").exists():
        return dict(r, error="no_emit")
    try:
        files, k, p, mp, error = prepare(folder)
        b = structural(files, "")
        r.update(b, drivers=p, U=sha(files["U"]))
        h = load(files["H"])
        dep, rev = links(h)
        ds = reach(rev, k)
        r["downstream"] = len(ds)
        d, s, e, ee = calculate(files, cached)
        r.update(
            errors=list(e),
            second_errors=list(ee),
            stable=not ee
            and all(x in d and x in s and x not in e and d[x] == s[x] for x in "CKUH"),
        )
        js = ["", "0", "1", "2", "3"]

        def complete(prefix):
            return all(
                prefix + t + j in d and prefix + t + j not in e
                for j in js
                for t in "HU"
            )

        if len(p) != 4 or len(set(x for x, v in p)) != 2 or not complete(""):
            return dict(r, error="missing or invalid B scenarios")
        responsive = all(delta(d["H"].get(k), d["H" + j].get(k)) for j in js[1:])
        evidence = [
            j or "base"
            for j in js
            if delta(d["H" + j].get(k), d["U" + j].get(k))
            and any(delta(d["H" + j].get(t), d["U" + j].get(t)) for t in ds)
        ]
        r.update(
            evidence=evidence,
            witness=bool(
                evidence
                and responsive
                and any(
                    delta(d["H"].get(t), d["H" + j].get(t)) for j in js[1:] for t in ds
                )
            ),
        )
        r["valid"] = r["stable"] and r["witness"] and r["unique"] and clean(b)
        if error or not mp or not complete("A"):
            return dict(r, error=error or "no complete A*")
        a = structural(files, "A")
        r["astar"] = a
        ah = load(files["AH"])
        if (
            ah.sheetnames != ["Inputs", "Schedule"]
            or len(set(mp.values())) != len(mp)
            or mp[k] != a["target"]
        ):
            raise ValueError("mapping")
        dm = downstream_map(h, ah, mp, k)
        r["children"] = dm
        r["mapped_drivers"] = [mp[x] for x, v in p[::2]]
        diffs = {}
        for t in "HU":
            rows = []
            for j in js:
                u, z = d[t + j], d["A" + t + j]
                if j:
                    x, v = p[int(j)]
                    if u[x] != v or z[mp[x]] != v:
                        raise ValueError("driver mismatch")
                    if any(
                        u[g] != d["H"][g] or z[mp[g]] != d["AH"][mp[g]]
                        for g, _ in p
                        if g != x
                    ):
                        raise ValueError("unintended intervention")
                pairs = [(u[x], z[y]) for x, y in (mp | dm).items()]
                if not all(num(u[x]) and num(z[y]) for x, y in mp.items()):
                    raise ValueError("non-numeric probe")
                if any(
                    not (num(x) and num(y)) and (type(x) != type(y) or x != y)
                    for x, y in pairs
                ):
                    raise ValueError("downstream label mismatch")
                rows.append(
                    [u[k], z[mp[k]], max(abs(x - y) for x, y in pairs if num(x))]
                )
            diffs[t] = rows
        r["checks"] = diffs
        r["matched"] = bool(
            clean(b)
            and clean(a)
            and b["unique"]
            and a["unique"]
            and not e
            and all(row[2] <= EPS for rows in diffs.values() for row in rows)
            and all(
                any(
                    delta(d[prefix + "H" + j][target], d[prefix + "U" + j][target])
                    for j in js
                )
                for prefix, target in [("", k), ("A", mp[k])]
            )
        )
        r["joint"] = r["valid"] and r["matched"]
    except Exception as ex:
        r["error"] = repr(ex)
    return r


if __name__ == "__main__":
    populate()
