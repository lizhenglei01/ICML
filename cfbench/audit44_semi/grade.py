from .history import *
from cfbench.audit34.common import book, convert, hb, same
from cfbench.audit34.protect import semantic, delta
from openpyxl import load_workbook
from openpyxl.formula.tokenizer import Tokenizer
import re, tempfile, threading, zipfile, functools

TARGET = ("Ex 3 - PF P&L", "D16")
DRIVER = (TARGET[0], "D15")
G = ROOT / "private/gold.xlsx"


def norm(v):
    if not isinstance(v, str) or not v.startswith("="):
        return v
    try:
        tokens = Tokenizer(v).items
    except Exception:
        return v
    result = []
    for t in tokens:
        x = t.value
        if t.subtype == "RANGE":
            x = re.sub(r"^'([a-zA-Z_][a-zA-Z_0-9.]*)'!", r"\1!", x)
            if re.fullmatch(r"([^!]+!)?\$?[A-Z]{1,3}\$?[1-9]\d*", x):
                a, sep, b = x.rpartition("!")
                x = a + sep + b.replace("$", "")
        result.append(x)
    if len(tokens) == 2 and result[0] == "+" and tokens[1].subtype == "RANGE":
        result.pop(0)
    return "=" + "".join(result)


def signature(p):
    a, attrs, parts = semantic(p)
    with zipfile.ZipFile(p) as z:
        for name in z.namelist():
            if (
                name.startswith("xl/worksheets/")
                and name.endswith(".xml")
                and b"#REF!" in z.read(name)
            ):
                attrs["broken", name] = True
    with zipfile.ZipFile(p) as z:
        from lxml import etree as E

        wb = E.fromstring(z.read("xl/workbook.xml"))
        attrs["order",] = [e.get("name") for e in wb.find("{*}sheets")]
        attrs["names",] = [
            (dict(e.attrib), e.text) for e in wb.findall(".//{*}definedName")
        ]
        for n in z.namelist():
            if n.startswith(("xl/media/", "xl/drawings/", "xl/charts/")):
                attrs["object", n] = parts[n]
    return a, attrs, parts


def compare(ref, p, allowed=None):
    a, u, m = ref
    b, v, n = signature(p)
    edits = delta(a, b)
    props = delta(u, v)
    parts = delta(m, n)
    changes = [x for x in edits if x != allowed and norm(a.get(x)) != norm(b.get(x))]
    target = allowed is None or norm(a.get(allowed)) == norm(b.get(allowed))

    def uncertain(x):
        v, w = a.get(x), b.get(x)
        return all(
            isinstance(i, str)
            and i.startswith("=")
            and "#REF!" not in i
            and '"' not in i
            for i in (v, w)
        )

    review = [x for x in changes if uncertain(x)]
    changes = [x for x in changes if x not in review]
    if props or changes:
        status = "PROTECTED"
    elif not target:
        status = "TARGET"
    elif parts or review:
        status = "REVIEW"
    else:
        status = "PASS"
    return dict(
        code=status,
        edits=edits,
        properties=props,
        parts=parts,
        violations=changes,
        review=review,
        target=target,
    )


def calc(p):
    with tempfile.TemporaryDirectory(dir="/dev/shm", prefix="audit44_") as t:
        t = Path(t)
        files = []
        formula = book(p)[DRIVER]
        for i in range(2):
            q = t / f"w{i}.xlsx"
            files.append(q)
            convert(p, q, {DRIVER: "=(" + formula[1:] + ")*1.01"} if i else {}, True)
        out = hb.recalc(t, files)
        return [book(out / q.name, True)[TARGET] for q in files]


lock = threading.Lock()


@functools.lru_cache(None)
def baseline():
    return signature(G)


def values(p):
    # De-duplicate identical uncompressed XML payloads, independent of ZIP timestamps.
    with zipfile.ZipFile(p) as z:
        key = hashlib.sha256(
            json.dumps(
                [
                    (n, hashlib.sha256(z.read(n)).hexdigest())
                    for n in sorted(z.namelist())
                ]
            ).encode()
        ).hexdigest()
    cache = ROOT / "private" / (key + ".json")
    with lock:
        if not cache.exists():
            save(cache, calc(p))
    return key, json.loads(cache.read_text())


def grade(p, arm):
    if not p.is_file() or p.is_symlink():
        return dict(code="PATH")
    if not zipfile.is_zipfile(p):
        return dict(code="PACKAGE")
    with zipfile.ZipFile(p) as z:
        if "xl/workbook.xml" not in z.namelist() or len(set(z.namelist())) != len(
            z.namelist()
        ):
            return dict(code="PACKAGE")
    ans = compare(baseline(), p, None if arm == "H" else TARGET)
    if ans["code"] in ("PROTECTED", "REVIEW"):
        return ans
    ans["key"], ans["lo"] = values(p)
    _, gold = values(G)
    assert not same(*gold)
    ans["response"] = all(same(a, b) for a, b in zip(gold, ans["lo"]))
    if ans["code"] == "PASS" and not ans["response"]:
        ans["code"] = "DEPENDENCY"
    return ans
