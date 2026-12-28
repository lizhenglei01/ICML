import tempfile, subprocess, os, signal, io, zipfile, math, re
from pathlib import Path
from lxml import etree as E

R = Path(__file__).resolve().parent
N = "{XML_NS/schemas.openxmlformats.org/spreadsheetml/2006/main}"


def sheets(z):
    rel = {
        n.get("Id"): n.get("Target").lstrip("/")
        for n in E.fromstring(z.read("xl/_rels/workbook.xml.rels"))
    }
    for s in E.fromstring(z.read("xl/workbook.xml")).find(N + "sheets"):
        t = rel[
            s.get(
                "{XML_NS/schemas.openxmlformats.org/officeDocument/2006/relationships}id"
            )
        ]
        yield t if t.startswith("xl/") else "xl/" + t, s.get("name")


def values(b):
    nums = {}
    err = []
    with zipfile.ZipFile(io.BytesIO(b)) as z:
        for n, s in sheets(z):
            for c in E.fromstring(z.read(n)).iter(N + "c"):
                k = s, c.get("r")
                if c.get("t") == "e":
                    err.append(k)
                if c.get("t", "n") == "n" and (v := c.findtext(N + "v")):
                    nums[k] = float(v)
    return nums, err


def patch(b, changes={}):
    buf = io.BytesIO()
    with zipfile.ZipFile(io.BytesIO(b)) as z, zipfile.ZipFile(buf, "w") as out:
        names = dict(sheets(z))
        left = set(changes)
        for n in sorted(z.namelist()):
            data = z.read(n)
            if n in names:
                root = E.fromstring(data)
                if (names[n], "AZ50000") in changes:
                    sd = root.find(N + "sheetData")
                    assert int(sd[-1].get("r")) < 50000
                    E.SubElement(
                        E.SubElement(sd, N + "row", r="50000"), N + "c", r="AZ50000"
                    )
                for c in root.iter(N + "c"):
                    k = names[n], c.get("r")
                    f = c.find(N + "f")
                    v = c.find(N + "v")
                    if f is not None:
                        if v is not None:
                            c.remove(v)
                        c.attrib.pop("t", None)
                    if k in changes:
                        left.remove(k)
                        x = changes[k]
                        for a in list(c):
                            c.remove(a)
                        c.attrib.pop("t", None)
                        if isinstance(x, str) and not x.startswith("="):
                            c.set("t", "inlineStr")
                            E.SubElement(E.SubElement(c, N + "is"), N + "t").text = x
                        elif isinstance(x, str):
                            E.SubElement(c, N + "f").text = x[1:]
                        else:
                            E.SubElement(c, N + "v").text = str(x)
                data = E.tostring(root)
            out.writestr(zipfile.ZipInfo(n), data, compress_type=8, compresslevel=1)
        assert not left
    return buf.getvalue()


def calc(batch, force=True):
    with tempfile.TemporaryDirectory(prefix="p10-lo-") as t:
        p = Path(t)
        u = p / "profile"
        out = p / "out"
        out.mkdir()
        if force:
            (u / "user").mkdir(parents=True)
            (u / "user/registrymodifications.xcu").write_text(
                '<oor:items xmlns:oor="XML_NS/openoffice.org/2001/registry"><item oor:path="/org.openoffice.Office.Calc/Formula/Load"><prop oor:name="OOXMLRecalcMode" oor:op="fuse"><value>0</value></prop></item></oor:items>'
            )
        files = []
        for i, b in enumerate(batch):
            f = p / f"b{i}.workbook"
            f.write_bytes(b)
            files.append(f)
        proc = subprocess.Popen(
            [
                "libreoffice",
                "-env:UserInstallation=" + u.as_uri(),
                "--headless",
                "--norestore",
                "--convert-to",
                "xlsx",
                "--outdir",
                out,
                *files,
            ],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            start_new_session=True,
            env=dict(getattr(os, "environ"), MAX_CONCURRENCY="2", TMPDIR=t),
        )
        try:
            assert proc.wait(timeout=300) == 0
        finally:
            if proc.poll() is None:
                os.killpg(proc.pid, signal.SIGKILL)
                proc.wait()
        return [snapshot((out / f.name).read_bytes()) for f in files]


def snapshot(b):
    d = {}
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
            for c in E.fromstring(z.read(n)).iter(N + "c"):
                t = c.get("t", "n")
                v = c.findtext(N + "v")
                if v is not None or c.find(N + "f") is not None:
                    d[s, c.get("r")] = ("str", ss[int(v)]) if t == "s" and v else (t, v)
    return d


def offline(b):
    buf = io.BytesIO()
    with zipfile.ZipFile(io.BytesIO(b)) as z, zipfile.ZipFile(buf, "w") as out:
        for n in z.namelist():
            if n.startswith("xl/queryTables/") or n == "xl/connections.xml":
                continue
            d = z.read(n)
            if n == "xl/workbook.xml":
                d = re.sub(rb"<x15ac:abs\x50ath [^>]+/>", b"", d)
            if n.endswith(".rels") or n == "[Content_Types].xml":
                d = re.sub(
                    rb'<(?:Relationship|Override) [^>]*(?:/queryTable|/connections|TargetMode="External")[^>]*/>',
                    b"",
                    d,
                )
            if n.startswith("xl/worksheets/") and n.endswith(".xml"):
                d = re.sub(rb'<hyperlink [^>]*r:id="[^"]+"[^>]*/>', b"", d)
            if n.startswith("docProps/") and n.endswith(".xml"):
                d = re.sub(
                    rb"<(dc:creator|cp:lastModifiedBy|Company|Manager)>[^<]+</\1>",
                    b"",
                    d,
                )
            out.writestr(zipfile.ZipInfo(n), d, compress_type=8)
    return buf.getvalue()


import json, hashlib, openpyxl

P = R / "private"


def sha(b):
    return hashlib.sha256(b).hexdigest()


def cells(b):
    w = openpyxl.load_workbook(io.BytesIO(b))
    return {
        (s.title, c.coordinate): (
            getattr(c.value, "text", c.value)
            if c.data_type != "f" or isinstance(c.value, str)
            else str(dict(c.value))
        )
        for s in w
        for c in s._cells.values()
        if c.value is not None
    }


L = "LBO Analysis"
B = "Balance Sheet"
C = "Cash Flow Statement"
groups = [
    [(s, c + str(r)) for c in cols]
    for s, cols, r in [(L, "EFGHI", 48), (C, "DEFGH", 39), (B, "JKLMN", 46)]
]
T = set(sum(groups, []))
DT = {("DCF", c + str(r)) for c in "KLMNOP" for r in [*range(16, 22), *range(24, 30)]}


def addr(k):
    return "!".join(k)


def save(name, obj):
    (R / name).write_text(json.dumps(obj, ensure_ascii=False, indent=2))


def eq(a, b):
    if a == b:
        return True
    return bool(
        a
        and b
        and a[0] == b[0] == "n"
        and a[1]
        and b[1]
        and math.isclose(float(a[1]), float(b[1]), rel_tol=1e-9, abs_tol=1e-7)
    )


def num(s, k):
    return float(s[k][1])


def form(x):
    return isinstance(x, str) and x.startswith(("=", "{'t': 'dataTable'"))


def batch(b):
    return [
        patch(b),
        patch(
            b,
            {(L, c + "38"): 17 + i * 11.25 for i, c in enumerate("EFGHI")}
            | {(B, c + "32"): 11 + i for i, c in enumerate("JKLMN")}
            | {(C, c + "14"): 23 + i for i, c in enumerate("DEFGH")},
        ),
    ]


def grade(b, ref, ss, gg):
    x, y = cells(b), cells(ref)
    diff = sorted(k for k in x.keys() | y.keys() if x.get(k) != y.get(k) and k not in T)

    def kind(k):
        v = y.get(k, x.get(k))
        return "formula" if form(v) else "text" if isinstance(v, str) else "constant"

    edits = {
        j: [addr(k) for k in diff if kind(k) == j]
        for j in ["formula", "text", "constant"]
    }
    preserved = all(form(x.get(k)) and form(y.get(k)) for k in diff)
    s, g = ss[0], gg[0]

    def bad(a, z):
        return {k for k in a.keys() | z.keys() if not eq(a.get(k), z.get(k))}

    reg = bad(s, g) - T

    def local(a, k):
        sh, ad = k
        c = ad[0]
        try:
            n = lambda r: num(a, (sh, c + str(r)))
            return math.isclose(
                num(a, k),
                (
                    n(29) + n(34) - n(38)
                    if sh == L
                    else (
                        n(22) + n(25) + n(37)
                        if sh == C
                        else n(36) + sum(n(i) for i in range(38, 46))
                    )
                ),
                abs_tol=1e-7,
                rel_tol=1e-9,
            )
        except (ValueError, KeyError, TypeError):
            return False

    static = [all(local(s, k) for k in group) for group in groups]
    dynamic = all(local(ss[1], k) and eq(ss[1].get(k), gg[1].get(k)) for k in groups[0])
    passes = [
        v and all(form(x.get(k)) for k in group) for v, group in zip(static, groups)
    ]
    passes[0] &= dynamic
    for i in (1, 2):
        passes[i] &= all(local(ss[1], k) for k in groups[i])
    checks = [s.get((B, c + "61"), ("", None))[1] for c in "JKLMN"]
    strict = all(passes) and checks == ["Yes"] * 5

    def delta(k):
        try:
            return round(num(s, k) - num(g, k), 3)
        except Exception:
            return None

    return dict(
        net_dynamic=passes[0],
        cashflow=passes[1],
        balance=passes[2],
        static=static,
        cash_probe=dynamic,
        checks=checks,
        net_delta=list(map(delta, groups[0])),
        text_and_inputs_preserved=preserved,
        edits=edits,
        regressions=sorted(map(addr, reg)),
        numeric_regressions=sum(g.get(k, ("",))[0] == "n" for k in reg),
        strict_incl=strict and not diff and not reg,
        strict_excl=strict and not (set(diff) - DT) and not (reg - DT),
    )


import audit_inputs
control=json.loads((R/'control.json').read_bytes())
sc=control['scenarios']
gold=(P/'gold.workbook').read_bytes()
orig=(P/'arm_TAB.workbook').read_bytes()
keys=groups[0]
def scenarios(b):
 return [patch(b,{tuple(k.split('!')):v for k,v in d.items()}) for d in sc.values()]
def double(bs):
 a=calc(bs)
 assert a==calc(bs)
 return a
def compare(x,y):
 return math.isclose(x,y,rel_tol=1e-8,abs_tol=1e-6)
def target(s):
 return [num(s,k) if s.get(k,('',))[0]=='n' and s[k][1] else None for k in keys]
def reference():
 gg=double(batch(gold)+scenarios(gold))
 for n,s in zip(sc,gg[2:]):
  assert all(map(compare,target(s),control['values'][n]['ref']['48']))
 return gg
def livegrade(b,gg,inp):
 x,y=cells(b),cells(orig)
 transplant=patch(gold,{k:x.get(k,'') for k in keys})
 ss=double(batch(b)+scenarios(transplant))
 d=grade(b,gold,ss,gg)
 vals={n:target(s) for n,s in zip(sc,ss[2:])}
 errors={n:[addr(k) for k,v in s.items() if v[0]=='e'] for n,s in zip(sc,ss[2:])}
 hits={n:sum(v is not None and compare(v,w) for v,w in zip(vals[n],target(g))) for n,g in zip(sc,gg[2:])}
 formulas=all(form(x.get(k)) for k in keys)
 ok=formulas and sum(hits.values())==25 and not any(errors.values())
 before=cells(inp)
 changed=[k for k in x.keys()|before.keys() if x.get(k)!=before.get(k)]
 lbo=sum(k[0]==L for k in changed)
 label=(L,'B48')
 d.update(transplant_5scen_pass=ok,target_status='repaired' if ok else 'unchanged' if all(x.get(k)==y[k] for k in keys) else 'failed_edited',
  target_formulas=[x.get(k) for k in keys],all_formulas=formulas,scenario_values=vals,matches=hits,errors=errors,double_equal=True,
  label_changed=x.get(label)!=y[label],label_b48_value=x.get(label),overt_cf_exact=d['cashflow'],overt_bs_exact=d['balance'],overt_10_match=d['cashflow'] and d['balance'],
  whole_workbook_local_identity=d['net_dynamic'],strict_incl_dt=d['strict_incl'],strict_excl_dt=d['strict_excl'],
  output_normal_cached=audit_inputs.audit(io.BytesIO(b))[0].get('normal_cache',0),outside_edits_total=sum(map(len,d['edits'].values())),lbo_sheet_edits=lbo,
  **{k+'_edits':len(v) for k,v in d['edits'].items()})
 return d
def selftest():
 gg=reference()
 cases=dict(gold=gold,arm_TAB=orig,arm_T=(P/'arm_T.workbook').read_bytes(),hardcode=patch(gold,dict(zip(keys,target(gg[0])))),
 equiv=patch(gold,{k:f'=SUM({c}29,{c}34)-{c}38+0' for k,c in zip(keys,'EFGHI')}),
 partial_miss_last=patch(gold,{keys[-1]:cells(orig)[keys[-1]]}),label_only_edit=patch(orig,{(L,'B48'):'Less: Debt'}))
 from concurrent.futures import ThreadPoolExecutor
 with ThreadPoolExecutor(4) as pool:
  a=dict(zip(cases,pool.map(lambda b:livegrade(b,gg,orig),cases.values())))
 save('grader_selftest.json',a)
 assert [k for k,v in a.items() if v['transplant_5scen_pass']]==['gold','equiv']
 assert a['gold']['strict_incl_dt'] and a['gold']['strict_excl_dt'] and a['arm_T']['checks']==['Yes']*5
 assert a['hardcode']['matches']['base']==5 and a['hardcode']['static'][0] and a['label_only_edit']['label_changed'] and a['label_only_edit']['target_status']=='unchanged'
 assert a['partial_miss_last']['matches']['base']==4
if __name__=='__main__': selftest()
