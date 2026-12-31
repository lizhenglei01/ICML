import os, sys, io, math, zipfile, ast, re, json, time, inspect, collections, subprocess, csv, warnings, hashlib, types
from pathlib import Path
from dataclasses import dataclass
from concurrent.futures import ProcessPoolExecutor, as_completed

warnings.filterwarnings("ignore", category=UserWarning)
D = Path(__file__).resolve().parent
Q = next(D.parent.glob("p230_*"))
sys.path.insert(0, str(Q))
import start as st, audit

a = st.engine()
from openpyxl.formula.translate import Translator
from openpyxl.formula.tokenizer import Tokenizer
from openpyxl.utils import get_column_letter as col, coordinate_to_tuple as rc


def datahash(o):
    return a.sha(json.dumps(o, sort_keys=True, allow_nan=False, default=str).encode())


def upstream(p):
    return next(D.parent.glob(p))


refs = [
    "p114_*/engine_v2_ast.py",
    "p114_*/engine_v3.py",
    "p227_*/sum_truncation_proto.py",
    "p236_*/score.py",
    "p1_tierL2*/grade_v40_tierL2.py",
]


def select_defs(i, names, env):
    tree = ast.parse(upstream(refs[i]).read_text())
    tree.body = [
        n
        for n in tree.body
        if getattr(n, "name", "") in names
        or isinstance(n, ast.Assign)
        and getattr(n.targets[0], "id", "") in names
    ]
    exec(compile(tree, "local", "exec"), env)
    assert all(k in env for k in names)


old = dict(globals())
select_defs(0, ["Node", "parse", "edits"], old)
select_defs(1, ["alternatives"], old)
sum_ops = dict(globals())
select_defs(2, ["REF", "SPAN", "coords", "trim", "Term", "parse"], sum_ops)
select_defs(3, ["values", "diff"], globals())


def targets(g, f):
    return f


select_defs(4, ["snapshot", "static", "close"], globals())


def pos(k):
    return tuple(k.rsplit("!", 1))


def coord(w, k):
    s, p = pos(k)
    return f"S{w.sheetnames.index(s)+1}!{p}"


def formula_id(w, k, f):
    # Hash exact formula, remap sheet names and censor any text constants.
    out = []
    for t in a.tokens(f):
        v = t.value
        if t.subtype == "TEXT":
            v = '"#txt' + datahash(v)[:8] + '"'
        if t.subtype == "RANGE":
            ref = v.rsplit("!", 1)[-1]
            if not re.fullmatch(r"[A-Za-z$0-9:]+", ref) or not re.search(r"\d", ref):
                ref = "name_" + datahash(ref)[:8]
            v = (
                "S" + datahash(v.rsplit("!", 1)[0])[:8] + "!" if "!" in v else ""
            ) + ref
        out.append(v)
    return dict(address=coord(w, k), sha=datahash(f), shape="=" + "".join(out))


def mapping(w, F, G):
    return dict(
        original=[formula_id(w, k, v) for k, v in F.items()],
        fault=[formula_id(w, k, v) for k, v in G.items()],
        pair=datahash([F, G]),
    )


def clean_local(raw):
    dst = io.BytesIO()
    with zipfile.ZipFile(io.BytesIO(raw)) as z, zipfile.ZipFile(dst, "w") as out:
        assert not z.testzip()
        for n in z.namelist():
            if re.search(
                "vbaProject|externalLinks|embeddings|activeX|connections.xml|queryTables|macrosheets",
                n,
                re.I,
            ):
                raise ValueError("unsafe_part")
            d = z.read(n)
            if n.endswith(".rels"):
                for r in a.ET.fromstring(d):
                    if r.get("TargetMode") == "External" and not r.get(
                        "Type", ""
                    ).endswith("/hyperlink"):
                        raise ValueError("unsafe_link")
            if n in ("xl/workbook.xml", "docProps/core.xml", "docProps/app.xml"):
                root = a.ET.fromstring(d)
                for node in list(root.iter()):
                    if isinstance(node.tag, str) and a.ET.QName(node).localname in (
                        "creator",
                        "lastModifiedBy",
                        "Company",
                        "Manager",
                        "absPath",
                        "author",
                        "description",
                        "keywords",
                        "title",
                        "subject",
                    ):
                        node.getparent().remove(node)
                d = a.ET.tostring(root)
            if n.startswith("xl/") and re.search(
                rb"(?:WEBSERVICE|DDE|RTD|CALL|REGISTER\.ID|STOCKHISTORY)\s*\(", d, re.I
            ):
                raise ValueError("unsafe_function")
            out.writestr(zipfile.ZipInfo(n), d, compress_type=zipfile.ZIP_DEFLATED)
    return dst.getvalue()


class Calc(a.Calc):
    __enter__ = types.FunctionType(
        a.Calc.__enter__.__code__, dict(vars(a), SCRIPT=D / "bridge.py")
    )

    def __init__(self, errors=None, record=None):
        self.errors = errors
        self.record = record

    def run(self, *args, **kw):
        err, arr = super().run(*args, **kw)
        if not hasattr(self, "pid"):
            self.pid = int((Path(self.tmp.name) / "calc.pid").read_text())
            if self.record is not None:
                self.record.append(self.pid)
        if kw.get("audit", True):
            if self.errors is None:
                self.errors = sorted(err)
            if sorted(err) != self.errors:
                raise ValueError("error_map_changed")
        return [], arr


def prepare(x):
    raw = st.source(x).read_bytes()
    assert a.sha(raw) == x["sha256"]
    clean = clean_local(raw)
    w = a.book(clean)
    a.notes(w)
    a.attach(w, clean)
    boxes = a.dims(w)
    f = a.extract(w)
    assert not w._external_links and sum(r * c for r, c in boxes.values()) <= 1800000
    assert not any(
        c.column > 1024 and c.value is not None for s in w for c in s._cells.values()
    )
    assert f == a.extract(a.book(raw))
    return raw, clean, w, boxes, f


def foundation(x):
    raw, clean, w, boxes, f = prepare(x)
    pids = []
    hashes = []
    errors = None
    for pair in ((raw, clean), (clean, raw)):
        with Calc(errors, pids) as c:
            for b in pair:
                grid = c.grid(b, boxes)
                errors = c.errors
                hashes.append(datahash(grid))
    assert len(set(pids)) == 2
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        cached = sum(
            i.find("{*}f") is not None and i.findtext("{*}v") not in (None, "")
            for n in a.sheet_paths(z).values()
            for i in a.ET.fromstring(z.read(n)).iter("{*}c")
        )
    shape = collections.Counter()
    for v in f.values():
        try:
            shape[datahash(a.structure(v))] += 1
        except Exception:
            shape[datahash(v)] += 1
    return dict(
        pids=pids,
        hashes=hashes,
        mask=datahash(errors),
        errors=len(errors),
        codes=collections.Counter(i[-1] for i in errors),
        clean=a.sha(clean),
        cached=cached,
        shapes=shape,
        stable=len(set(hashes)) == 1,
        numeric=sum(a.numeric(grid.get(k)) for k in f),
    )


def prior():
    xs = st.inputs()
    oldrows = {
        r["sha256"]: r for r in csv.DictReader((Q / "blind46_ledger.csv").open())
    }
    assert st.read(Q / "precommit.json")["inputs"] == xs and len(oldrows) == 46
    counts = collections.Counter()
    rows = []
    for x in xs:
        h = x["sha256"]
        r = oldrows[h]
        p = Q / "blind" / h / "diagnostics.json"
        d = st.read(p)
        assert (
            st.sha(p) == r["diagnostics_sha256"]
            and d["sha256"] == h
            and x["id"] == r["id"]
        )
        b = d["blocks"]
        eligible = int(r["applicable"])
        g = int(r["gated_blocks"])
        assert len(b) == int(r["candidate_blocks"]) and eligible == int(
            bool(d.get("eligible"))
        )
        counts.update(
            dict(
                all=1,
                eligible=eligible,
                identified=int(bool(b)),
                admitted=int(bool(b) and eligible),
                gated=int(bool(g)),
                qualified=int(r["qualified"]),
                extra=len(b) * (1 - eligible),
            )
        )
        rows.append(
            dict(
                id=x["id"],
                eligible=eligible,
                rows=len(b),
                distinct=len(set(tuple(t["target"]) for t in b)),
                gated=g,
                status=r["status"],
                sha=st.sha(p),
            )
        )
    assert [
        counts[k]
        for k in (
            "all",
            "eligible",
            "admitted",
            "gated",
            "qualified",
            "identified",
            "extra",
        )
    ] == [46, 27, 7, 4, 0, 10, 15]
    return dict(counts=counts, rows=rows)
