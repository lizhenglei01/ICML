import sys

sys.dont_write_bytecode = True
import tempfile, os, subprocess, datetime, io, math
from concurrent.futures import ThreadPoolExecutor
import openpyxl as xl
import openpyxl.cell._writer as _writer
from openpyxl.compat import safe_string

# Avoid openpyxl rounding source numeric literals at 16 significant digits.
_writer.safe_string = lambda x: (
    repr(x) if type(x) is float and math.isfinite(x) else safe_string(x)
)
from native import (
    D,
    P,
    P166,
    source,
    index,
    rc,
    col,
    ET,
    Counter,
    re,
    json,
    hashlib,
    zipfile,
    Path,
)
from functools import lru_cache
from openpyxl.formula.tokenizer import Tokenizer
from openpyxl.utils import range_boundaries

VER = ["V0_Hidden", "V1_Math", "V2_Symptom", "V3_Stress"]


def get(w, k):
    s, p = k.rsplit("!", 1)
    return w[s][p]


def calc(jobs):
    with tempfile.TemporaryDirectory(prefix="p175-run-") as td:
        env = dict(
            os.environ,
            HOME=td,
            TMPDIR=td,
            XDG_CONFIG_HOME=td,
            XDG_CACHE_HOME=td,
            MAX_CONCURRENCY="1",
            LC_ALL="C.UTF-8",
            TZ="Asia/Shanghai",
            SAL_USE_VCLPLUGIN="svp",
        )
        result = json.loads(
            subprocess.check_output(
                ["<USR><BIN>/python3", "-B", str(D / "lo_grid.py")],
                input=json.dumps(jobs).encode(),
                env=env,
            )
        )
    return {
        k: {
            f"{s}!{col(j)}{i}": x
            for s, grid in g.items()
            for i, row in enumerate(grid, 1)
            for j, x in enumerate(row, 1)
        }
        for k, g in result.items()
    }


TASK_HASH = "4cb38b85ad15e35b91060d4d344e4c6c338fc79f44c94886ecb706f6651ce6e4"
ATOL = 1e-9


def digest(b):
    return hashlib.sha256(b).hexdigest()


def clean(w, t):
    w.properties.creator = None
    w.properties.lastModifiedBy = None
    w.properties.created = datetime.datetime(2000, 1, 1)
    w._external_links = []
    for sheet in w:
        sheet._images = []
    for s in w:
        for a in list(s._cells.values()):
            if a.comment:
                a.comment = None
            if a.hyperlink:
                a.hyperlink = None
            if a.data_type == "s" and re.fullmatch(r"https?://\S+", a.value):
                a.value = None

    return w


def encode(w):
    raw = io.BytesIO()
    w.save(raw)
    out = io.BytesIO()
    with zipfile.ZipFile(raw) as z, zipfile.ZipFile(out, "w") as dest:
        for name in sorted(z.namelist()):
            b = z.read(name)
            if name == "docProps/core.xml" or name.startswith(
                ("xl/worksheets/sheet", "xl/charts/")
            ):
                tree = ET.fromstring(b)
                for el in tree.xpath(
                    '//*[local-name()="creator" or local-name()="lastModifiedBy" or local-name()="modified" or local-name()="numCache" or local-name()="strCache" or local-name()="multiLvlStrCache"]'
                ):
                    el.getparent().remove(el)
                for cell in tree.iter("{*}c"):
                    if cell.find("{*}f") is not None:
                        for val in cell.findall("{*}v"):
                            cell.remove(val)
                b = ET.tostring(tree, encoding="utf-8")
            if name == "xl/workbook.xml" and b"'Summary'!$C$2:$O$19" in b:
                b = b.replace(b"'Summary'!$C$2:$O$19", b"Summary!$C$2:$O$19")
            dest.writestr(zipfile.ZipInfo(name), b, compress_type=zipfile.ZIP_DEFLATED)
    return out.getvalue()


def privacy(b):
    hits = []
    with zipfile.ZipFile(io.BytesIO(b)) as z:
        for name in z.namelist():
            assert name.endswith((".xml", ".rels")), name
            if re.search("externalLinks|comments|customXml|vbaProject", name, re.I):
                hits.append(name)
            tree = ET.fromstring(z.read(name))
            for el in tree.iter():
                key = ET.QName(el).localname
                if (
                    key
                    in (
                        "creator",
                        "lastModifiedBy",
                        "author",
                        "authors",
                        "numCache",
                        "strCache",
                        "multiLvlStrCache",
                        "externalReference",
                        "hyperlink",
                    )
                    or el.get("TargetMode") == "External"
                ):
                    hits.append((name, key))
                if (
                    key == "c"
                    and el.find("{*}f") is not None
                    and el.find("{*}v") is not None
                ):
                    hits.append((name, el.get("r")))
                for value in [el.text or "", *el.attrib.values()]:
                    if value.startswith(
                        (
                            "http://schemas.",
                            "http://purl.org/",
                            "http://www.w3.org/",
                            "http://schemas.microsoft.",
                        )
                    ) and key in ("Relationship", "graphicData"):
                        continue
                    if LEAK.search(value):
                        hits.append((name, key, value[:70]))
    assert not hits, hits[:5]
    return len(hits)


LEAK = re.compile(
    r"(?i)(?:[a-z]:[\\/]|/(?:home|media|Users|mnt|tmp|var|opt|root|Volumes|private)/|https?://|file:|mailto:|[\w.+-]+@[\w.-]+\.\w+|REDACTED_NAME|fin-model-edits|gold\.xlsx|p17[35]_|V[0123]_(?:hidden|math|symptom|stress)|answer.key|ground.truth|buggy|fault.inject)"
)


def mapping(w):
    return {
        s.title + "!" + a.coordinate: (a.data_type, a.value)
        for s in w
        for a in s._cells.values()
        if a.value is not None
    }


def paths(t, v):
    i = t
    p = Path(i) / VER[v]
    return Path("private") / p / "gold.xlsx", (
        Path("private" if v == 3 else "frozen_inputs") / p / "input.xlsx"
    )


def loadbook(p):
    return xl.load_workbook(io.BytesIO(p.read_bytes()))


def diff(f, g):
    assert f.keys() == g.keys()
    return [
        k
        for k, x in f.items()
        if x != g[k]
        and not (
            isinstance(x, float) and isinstance(g[k], float) and abs(x - g[k]) <= ATOL
        )
    ]


def guard(t, F, H):
    if (
        F.sheetnames != H.sheetnames
        or H._external_links
        or F.defined_names != H.defined_names
    ):
        return "structure"
    f, h = map(mapping, [F, H])
    ks = set(block(t))
    if f.keys() != h.keys():
        return "shape"
    for k, v in h.items():
        if k in ks:
            if v[0] != "f":
                return "constant"
        elif v != f[k]:
            return "outside:" + k
    return "ok"


def version():
    with tempfile.TemporaryDirectory(prefix="p175-version-") as temp:
        s = subprocess.check_output(
            [
                "libreoffice",
                "-env:UserInstallation=" + Path(temp).as_uri(),
                "--version",
            ],
            text=True,
        ).strip()
    assert "LibreOffice 7.3.7.2 " in s
    return "LibreOffice 7.3.7.2"


def residual():
    import time

    for _ in range(50):
        rows = _residual()
        if not rows:
            return []
        time.sleep(0.1)
    return _residual()


def _residual():
    return [
        p
        for p in subprocess.check_output(["ps", "-eo", "args="], text=True).splitlines()
        if re.match(r"^\S*(?:soffice(?:\.bin)?|oosplash|libreoffice)\s", p)
        and "p175-" in p
    ]


from candidates import CASES, RULES, faults


def block(t):
    s, r, *_ = CASES[t]
    a, b = map(rc, r.split(":"))
    return [
        s + "!" + col(j) + str(i)
        for i in range(a[0], b[0] + 1)
        for j in range(a[1], b[1] + 1)
    ]


@lru_cache(None)
def original(t):
    assert digest(source(t).read_bytes()) == index()[t]["sha256"]
    return mapping(xl.load_workbook(source(t)))


def urls(t):
    return {
        k
        for k, (a, v) in original(t).items()
        if a == "s" and re.fullmatch(r"https?://\S+", v)
    }


def formulas(t, k):
    return original(t)[k][1], *faults(t, k)


def base(t):
    return clean(xl.load_workbook(source(t)), t)


def dims(w):
    return {
        s.title: [
            max((a.row for a in s._cells.values() if a.value != None), default=1),
            max((a.column for a in s._cells.values() if a.value != None), default=1),
        ]
        for s in w
    }


def setv(w, t, v):
    for k, vals in CASES[t][3].items():
        get(w, k).value = vals[v]


def fill(w, t, mode):
    for k in block(t):
        get(w, k).value = formulas(t, k)[mode]


def signature(b):
    b = {
        k: (
            (0.0 if abs(x) <= ATOL else float(format(x, ".12g")))
            if type(x) == float
            else x
        )
        for k, x in b.items()
    }
    return digest(
        json.dumps(b, sort_keys=True, ensure_ascii=False, allow_nan=False).encode()
    )


def xml_names(b):
    with zipfile.ZipFile(io.BytesIO(b)) as z:
        return sorted(
            (sorted(x.attrib.items()), x.text)
            for x in ET.fromstring(z.read("xl/workbook.xml")).iter("{*}definedName")
        )


def refs(key, formula):
    sheet = key.rsplit("!", 1)[0]
    result = set()
    for token in Tokenizer(formula).items:
        if token.subtype != "RANGE":
            continue
        prefix, sep, addr = token.value.rpartition("!")
        name = prefix.strip("'").replace("''", "'") if sep else sheet
        left, top, right, bottom = range_boundaries(addr)
        assert all([left, top, right, bottom]), (key, formula, addr)
        result.update(
            f"{name}!{col(j)}{i}"
            for i in range(top, bottom + 1)
            for j in range(left, right + 1)
        )
    return result


@lru_cache(None)
def native_audit(t):
    raw = original(t)
    keys = set(block(t))
    used = Counter()
    before = set()
    after = set()
    for k, (a, x) in raw.items():
        if a != "f":
            continue
        if k in keys:
            f, g, _ = formulas(t, k)
            toks = Tokenizer(g).items
            assert all(
                u.type in ("PAREN", "OPERATOR-INFIX", "OPERATOR-PREFIX")
                or (u.type == "OPERAND" and u.subtype in ("RANGE", "NUMBER"))
                for u in toks
            )
            assert refs(k, g) <= raw.keys()
            before.update(refs(k, f))
            after.update(refs(k, g))
            x = g
        used.update(refs(k, x))
    dropped = before - after
    orphan = sorted(k for k in dropped if not used[k])
    assert not orphan, (t, orphan)
    assert all(used[k] for k in CASES[t][3]), (
        t,
        [k for k in CASES[t][3] if not used[k]],
    )
    from gates import gate

    audit = gate(t, raw, block(t), formulas)

    return dict(
        **audit,
        defined_names_added=0,
        sibling_boundary_templates=0,
        no_sibling_boundary_template=1,
        trigger="native_boundary",
        non_url_text_edits=0,
        if_stub_in_G=0,
        orphan_param=int(bool(orphan)),
        orphan_cells=orphan,
        removed_reference_remaining_users={k: used[k] for k in sorted(dropped)},
        driver_users={k: used[k] for k in CASES[t][3]},
    )


def stealth(t, w, m):
    raw = original(t)
    current = mapping(w)
    assert not w.defined_names and all(not s.defined_names for s in w)
    assert current.keys() == raw.keys() - urls(t)
    assert all(not k.startswith(("Inputs!", "Assumptions!", "Cover!")) for k in urls(t))
    ks = block(t)
    for k, (a, x) in current.items():
        if k in ks:
            assert a == "f" and x == formulas(t, k)[m]
        elif k in CASES[t][3]:
            assert a == raw[k][0] == "n" and x in CASES[t][3][k]
        else:
            assert (a, x) == raw[k], (t, k, (a, x), raw[k])
    native_audit(t)
    count = sum(a == "f" for a, x in current.values())
    assert len(w.sheetnames) >= 3 and count >= 150
    return count


def create():
    prompt = next(P.glob("p166*/frozen_inputs/*/*/TASK.md")).read_bytes()
    assert digest(prompt) == TASK_HASH
    for t in CASES:
        w = base(t)
        for v in reversed(range(4)):
            setv(w, t, v)
            for m, p in enumerate(paths(t, v)):
                fill(w, t, m)
                stealth(t, w, m)
                b = encode(w)
                privacy(b)
                path = D / p
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(b)
                if m and v < 3:
                    path.with_name("TASK.md").write_bytes(prompt)
        print("created", t, flush=True)


def label(t, v, probe):
    return f"{t}/{VER[v]}/{probe}"


def modes(t):
    return ["equiv", "memo", "local", "other", "alternative"] + (
        ["no_profit_floor"] if t == "B5_027" else []
    )


def alt(t, k):
    s, p = k.rsplit("!", 1)
    i, j = rc(p)
    c = col(j)
    if t == "B5_027":
        a = formulas(t, k)[1][2:]
        return f"-MIN(MAX({a},0),MAX({col(j-1)}25,0))"
    # A one-period loss offset is an alternative model, not an equivalent repair.
    pos = block(t).index(k)
    if not pos:
        return formulas(t, k)[0][1:]
    sign = "-" if t == "B4_020" else ""
    cur = formulas(t, k)[1][1 + len(sign) :]
    prev = formulas(t, block(t)[pos - 1])[1][1 + len(sign) :]
    return f"{sign}MAX(0,{cur}+MIN(0,{prev}))"


def jobs_for(td, full):
    jobs = {}
    for v in reversed(range(4)):
        for t in CASES:
            fp, gp = [D / p for p in paths(t, v)]
            w = loadbook(fp)
            dim = dims(w)
            for name, p in [("gold", fp), ("fault", gp)]:
                jobs[label(t, v, name)] = (str(p), dim)
            if not full:
                continue
            keys = block(t)

            def add(mode, book):
                p = Path(td) / (t + str(v) + mode + ".xlsx")
                book.save(p)
                jobs[label(t, v, mode)] = (str(p), dim)

            add("resave", w)
            pristine = loadbook(fp)
            driver = next(iter(CASES[t][3]))
            get(w, driver).value += 1
            assert guard(t, pristine, w) == "outside:" + driver
            get(w, driver).value -= 1
            setv(w, t, v)
            for k in keys:
                get(w, k).value = 0
            assert guard(t, pristine, w) == "constant"
            for mode in modes(t):
                for k in keys:
                    f, g, h = [x[1:] for x in formulas(t, k)]
                    d = CASES[t][3][driver]
                    accept = ",".join(
                        f"'{driver.split('!')[0]}'!{driver.split('!')[1]}={x}"
                        for x in d[:3]
                    )
                    x = {
                        "equiv": f"SUM({f})",
                        "memo": f"IF(OR({accept}),{f},{g})",
                        "local": f if k == keys[-1] else g,
                        "other": h,
                        "alternative": alt(t, k),
                        "no_profit_floor": f.replace("MAX(" + g[1:] + ",0)", g[1:]),
                    }[mode]
                    get(w, k).value = "=" + x
                assert guard(t, pristine, w) == "ok"
                add(mode, w)
            raw = xl.load_workbook(source(t))
            setv(raw, t, v)
            add("original_logic", raw)
    return jobs


def dual(full):
    with tempfile.TemporaryDirectory(prefix="p175-probes-") as td:
        jobs = jobs_for(td, full)
        print("LO x 2", len(jobs), flush=True)
        with ThreadPoolExecutor(2) as ex:
            a, b = list(ex.map(calc, [jobs, jobs]))
        for k in a:
            assert not diff(a[k], b[k]), (k, diff(a[k], b[k])[:4])
        assert a.keys() == b.keys() == jobs.keys()
        assert not residual()
        return a


def legal(t, d):
    def zero(k):
        assert abs(d[k]) < 1e-6, (t, k, d[k])

    if t == "B9_011":
        assert 0 < d["Assumptions!B66"] < 1
        for c in "BCDE":
            assert d[f"PnL!{c}36"] >= 0 and d[f"PnL!{c}4"] > 0
            assert abs(d[f"PnL!{c}37"] - (d[f"PnL!{c}35"] - d[f"PnL!{c}36"])) <= ATOL
    elif t == "B7_018":
        assert d["DCF!E29"] > d["DCF!E30"] and d["DCF!I34"] > 0 and d["DCF!I29"] > 0
        for c in "EFGHI":
            assert d[f"DCF!{c}12"] >= 0 and d[f"DCF!{c}9"] > 0
            assert abs(d[f"DCF!{c}13"] - (d[f"DCF!{c}11"] - d[f"DCF!{c}12"])) <= ATOL
    elif t == "B5_011":
        for i in range(5, 9):
            zero("Checks!D" + str(i))
        for i in range(5, 17):
            assert all(d[f"Forecast!{c}{i}"] >= 0 for c in "NVOPQ")
    elif t == "B4_020":
        assert all(d[f"DCF!{c}13"] <= 0 for c in "DEFGHIJKLM")
        assert d["DCF!C49"] == d["DCF!C50"] == "OK"
        zero("Sensibilidad!B30")
        assert d["DCF!C40"] > 0 and d["DCF!C32"] > 0
    elif t == "B5_027":
        for j in range(6, 46):
            c = col(j)
            a = col(j - 1)
            assert d[f"CFS!{c}25"] >= -ATOL and d[f"CFS!{c}21"] <= ATOL
            assert d[f"Construction!{a}43"] == d[f"Balance Sheet!{c}19"] == 1
            for s, x, y in [
                ("Construction", f"{a}16", f"{a}28"),
                ("Balance Sheet", f"{c}10", f"{c}16"),
            ]:
                assert abs(d[s + "!" + x] - d[s + "!" + y]) < 0.01, (
                    t,
                    s,
                    x,
                    y,
                    d[s + "!" + x],
                    d[s + "!" + y],
                )


def identity(t, d):
    for k in block(t):
        s, p = k.rsplit("!", 1)
        i, j = rc(p)
        c = col(j)
        if t == "B9_011":
            x = max(0, d[f"PnL!{c}35"] * d["Assumptions!B66"])
        elif t == "B7_018":
            x = max(0, d[f"DCF!{c}11"]) * d["DCF!E26"]
        elif t == "B5_011":
            x = max(d[f"Forecast!L{i}"] - d[f"Forecast!M{i}"], 0) * d["Assumptions!D19"]
        elif t == "B4_020":
            x = -max(d[f"DCF!{c}8"] - d[f"DCF!{c}12"], 0) * d["Hipótesis!B21"]
        elif t == "B5_027":
            x = -min(
                max(d[f"P&L!{c}25"] * d["Input Assumptions!D45"], 0),
                max(d[f"CFS!{c}19"] + (d[f"CFS!{col(j-1)}25"] or 0), 0),
            )
        assert abs(x - d[k]) <= ATOL, (t, k, x, d[k])


def analyze(z):
    pool = index()
    ev = {
        "gate": "STRICT_NATIVE_STEALTH_V4",
        "new_calls": 0,
        "privacy_hits": 0,
        "lo_version": version(),
        "reverse_order": VER[::-1],
        "atol": ATOL,
        "independent_processes": 2,
        "jobs_per_process": len(z),
        "tasks": {},
    }
    assert len(z) == sum(4 * (4 + len(modes(t))) for t in CASES)
    for t, (s, r, sink, changes) in CASES.items():
        secondary = {
            "B5_011": "Forecast!V16",
            "B4_020": "DCF!C27",
            "B5_027": "CFS!AS25",
            "B9_011": "PnL!E41",
            "B7_018": "DCF!I29",
        }[t]
        source_row = pool[t]
        ks = block(t)
        item = ev["tasks"][t] = {
            "sheets": int(source_row["sheets"]),
            "formulas": int(source_row["read_f"]),
            "source_sha256": source_row["sha256"],
            "target": ks,
            "sink": sink,
            "secondary": secondary,
            "rule": RULES[t][1],
            "wrong_boundary": RULES[t][2],
            "versions": {},
        }
        for v in reversed(range(4)):
            f, g = [z[label(t, v, q)] for q in ["gold", "fault"]]
            legal(t, f)
            if not v:
                legal(t, g)
            different = diff(f, g)
            touched = [k for k in ks if k in different]

            def measures(d):
                return [
                    sum(d[k] for k in ks) * (-1 if t in ("B4_020", "B5_027") else 1),
                    d[secondary],
                ]

            mf, mg = measures(f), measures(g)
            assert min(mf) > 0 and mg[1] > 0
            if v == 1:
                assert len(touched) == 1 and ks[-1] not in touched and min(mg) > 0
                assert 1 < abs(f[sink] - g[sink]) < 0.01 * mf[0]
                assert all(type(f[k]) == type(g[k]) == float for k in different)
            if v >= 2:
                assert len(touched) >= 2 and abs(f[sink] - g[sink]) > 10 * abs(
                    z[label(t, 1, "fault")][sink]
                )
                if t in ("B5_011", "B7_018", "B9_011"):
                    assert mg[0] < 0
            if t == "B5_027":
                cash = [g[f"CFS!{col(j)}25"] for j in range(6, 46)]
                if v == 1:
                    assert sum(x < -ATOL for x in cash) == 1
                if v == 2:
                    assert sum(x < -ATOL for x in cash) > 1 and min(cash) == g[sink]
                assert 0 < f["Input Assumptions!D45"] <= 1
            elif v == 1:
                assert g[ks[-1]] == f[ks[-1]] != 0
            identity(t, f)
            assert bool(different) == (v != 0) and (
                v == 0 or abs(f[sink] - g[sink]) > ATOL
            )
            if v == 2:
                if t == "B4_020":
                    assert f[sink] == 0 and g[sink] > 1
                else:
                    assert f[sink] >= 0 and g[sink] < -1

            raw = z[label(t, v, "original_logic")]
            assert set(diff(f, raw)) == set(urls(t)), (t, diff(f, raw)[:10])

            probes = {
                q: len(diff(f, z[label(t, v, q)]))
                for q in ["gold", "resave", "fault"] + modes(t)
            }
            assert not any(probes[q] for q in ["gold", "resave", "equiv"])
            assert bool(probes["memo"]) == (v == 3)
            assert v != 2 or probes["local"] > 0
            it = item["versions"][VER[v]] = {
                "inputs": {k: a[v] for k, a in changes.items()},
                "F": f[sink],
                "G": g[sink],
                "aggregate_and_secondary_F": mf,
                "aggregate_and_secondary_G": mg,
                "changed_targets": touched,
                "negative_cash_periods_G": (
                    sum(x < -ATOL for x in cash) if t == "B5_027" else None
                ),
                "grid_diffs": len(different),
                "target_diffs": len(set(ks) & set(different)),
                "probe_grid_diffs": probes,
                "raw_numeric_diffs": 0,
                "raw_text_diffs": sorted(diff(f, raw)),
                "gold_grid": signature(f),
                "fault_grid": signature(g),
                "wrong_boundary_sink": z[label(t, v, "other")][sink],
            }
            if v == 2:
                assert probes["other"] > 0 and probes["alternative"] > 0, (t, probes)
            if t == "B5_027" and v == 3:
                assert probes["no_profit_floor"] > 0

        assert any(x["probe_grid_diffs"]["other"] for x in item["versions"].values())
        item["structural_rejects"] = {
            "changed_assumption": "outside:" + next(iter(changes)),
            "hardcoded_values": "constant",
        }
        item.update(native_audit(t))
        item["unique_boundary_probe_pass"] = 1
        item["joint_probe_verdicts"] = {
            q: (
                "reject"
                if any(ver["probe_grid_diffs"][q] for ver in item["versions"].values())
                else "accept"
            )
            for q in probes
        }
        assert {
            k for k, val in item["joint_probe_verdicts"].items() if val == "accept"
        } == {"gold", "resave", "equiv"}
        item["target_formulas"] = {
            k: dict(zip(["F", "G", "other"], formulas(t, k))) for k in ks
        }
        item["allowed_url_removals"] = sorted(urls(t))
    assert sum(not x["orphan_param"] for x in ev["tasks"].values()) == len(CASES)
    assert not residual()
    ev["residual_processes"] = 0
    return ev


def audit_files():
    from gates import regression

    regression()
    expected = set()

    for t in CASES:
        w = base(t)
        raw = index()[t]
        for v in reversed(range(4)):
            setv(w, t, v)
            books = []
            for m, p in enumerate(paths(t, v)):
                path = D / p
                expected.add(path)
                b = path.read_bytes()
                privacy(b)
                assert xml_names(b) == xml_names(source(t).read_bytes())
                book = loadbook(path)
                for key, values in CASES[t][3].items():
                    assert get(book, key).value == values[v]
                books.append(book)
                fill(w, t, m)
                assert b == encode(w), p
                assert len(book.sheetnames) == int(raw["sheets"]) and stealth(
                    t, book, m
                ) == int(raw["read_f"])
                if m and v < 3:
                    prompt = path.with_name("TASK.md")
                    expected.add(prompt)
                    assert digest(prompt.read_bytes()) == TASK_HASH
            assert guard(t, *books) == "ok"
            assert set(diff(mapping(books[0]), mapping(books[1]))) == set(block(t))
    assert expected == {
        p
        for sub in ["frozen_inputs", "private"]
        for p in (D / sub).rglob("*")
        if p.is_file()
    }
    return expected


def report(e):
    from reporting import render

    return render(e)


def encoded(e):
    return (
        json.dumps(e, ensure_ascii=False, allow_nan=False, sort_keys=True, indent=2)
        + "\n"
    ).encode()


def manifest(e):
    files = [
        p
        for sub in ["frozen_inputs", "private"]
        for p in (D / sub).rglob("*")
        if p.is_file()
    ]
    files += [
        D / p
        for p in [
            "build_p175.py",
            "native.py",
            "candidates.py",
            "gates.py",
            "reporting.py",
            "lo_grid.py",
            "verify_p175.py",
            "evidence.json",
            "p175_report.md",
        ]
    ]
    return {
        "sha256": {p.relative_to(D).as_posix(): digest(p.read_bytes()) for p in files},
        "tasks": list(CASES),
        "public": VER[:3],
        "private": VER[3],
        "gate": "STRICT_NATIVE_STEALTH_V4",
        "new_calls": 0,
        "prompt_sha256": TASK_HASH,
        "p173_pool_sha256": digest(
            next(P.glob("p173*/scanner_funnel.csv")).read_bytes()
        ),
        "inventory_sha256": {
            n: digest((P166 / n).read_bytes())
            for n in ["structural_leads.csv", "corpus_scan_summary.csv"]
        },
    }


def publish(e):
    (D / "evidence.json").write_bytes(encoded(e))
    (D / "p175_report.md").write_bytes(report(e))
    (D / "manifest.json").write_bytes(encoded(manifest(e)))


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Assertions must be enabled")

    create()
    audit_files()
    publish(analyze(dual(True)))
