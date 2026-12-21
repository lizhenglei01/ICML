from pathlib import Path as P
from cfbench import (
    v33_holdout_bench as hb,
    v33_dep_verifier as dep,
    v31_confirmatory_6x3 as old,
)
from cfbench.v33_holdout_bench import read, sha, dump, book, NS, sheets
from lxml import etree as E
import json, zipfile, re, collections, itertools, random, time, hashlib, math, sys, os

R = P(__file__).resolve().parents[2]
assert all(P(m.__file__).parent.resolve() == R / "cfbench" for m in (hb, dep, old))
D = R / "artifacts_research_archive/phase3_mechanism_local"
O = D / "audit34"
V = D / "data_v31"
F = (
    sorted(x.name for x in (V / "families").iterdir() if x.is_dir())
    if (V / "families").is_dir()
    else []
)
arms = ["double", "crossref", "hardcode"]


def gold(f):
    return V / "families" / f / "gold.xlsx"


def target(f):
    x = read(V / (f + "_double/private/target.json"))
    return x["sheet"], x["cell"]


def history():
    final = "pilot_v32_loc_decomp_fill7"
    rows = read(D / final / (final + "_report.json"))["rows"]
    for r in rows:
        k = r["condition"]
        f = r["family"]
        case = (
            f + "_" + r["kind"] if k == "A" else "_".join([r["model"], f, k, r["kind"]])
        )
        dirs = (
            [{"luna": "pilot_v31_luna18", "astra": "pilot_v31_model2_18"}[r["model"]]]
            if k == "A"
            else ["pilot_v32_loc_decomp", final]
        )
        paths = [
            D / d / "attempts" / case / "attempt_1/work/output/model.xlsx" for d in dirs
        ]
        (sub,) = [p for p in paths if p.exists()]
        assert sha(sub) == r["submission_sha"]["model.xlsx"]
        yield r, sub


def convert(src, dest, changes=None, clear=False):
    with zipfile.ZipFile(src) as z, zipfile.ZipFile(
        dest, "w", zipfile.ZIP_DEFLATED, compresslevel=1
    ) as out:
        names = {v: k for k, v in sheets(z).items()}
        pending = set(changes or {})
        for n in z.namelist():
            b = z.read(n)
            if n in names and (clear or any(k[0] == names[n] for k in pending)):
                t = E.fromstring(b)
                for c in t.iter(NS + "c"):
                    k = names[n], c.get("r")
                    if k in pending:
                        val = changes[k]
                        pending.remove(k)
                        for x in list(c):
                            c.remove(x)
                        c.attrib.pop("t", None)
                        if isinstance(val, str) and val.startswith("="):
                            E.SubElement(c, NS + "f").text = val[1:]
                        elif isinstance(val, str):
                            c.set("t", "inlineStr")
                            E.SubElement(E.SubElement(c, NS + "is"), NS + "t").text = (
                                val
                            )
                        else:
                            E.SubElement(c, NS + "v").text = str(val)
                    if clear and c.find(NS + "f") is not None:
                        for v in c.findall(NS + "v"):
                            c.remove(v)
                b = E.tostring(t)
            out.writestr(n, b)
        assert not pending


def same(a, b):
    return (
        a == b
        or type(a) in (float, int)
        and type(b) in (float, int)
        and math.isclose(a, b, rel_tol=1e-8, abs_tol=1e-10)
    )


import tempfile, subprocess, contextlib, select


@contextlib.contextmanager
def engine():
    with tempfile.TemporaryDirectory(dir="/dev/shm") as td:
        proc = subprocess.Popen(
            ["/usr/bin/python3", "-IB", str(P(__file__).with_name("calc.py"))],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            text=True,
        )

        def calc(src, keys, roots=(), probes=((),), changes=None):
            t = time.monotonic()
            path = P(td) / "copy.xlsx"
            convert(src, path, changes, True)
            a = time.monotonic()
            print(
                json.dumps(dict(src=str(path), keys=keys, roots=roots, probes=probes)),
                file=proc.stdin,
                flush=True,
            )
            if not select.select([proc.stdout], [], [], 180)[0]:
                raise TimeoutError(src)
            out = json.loads(proc.stdout.readline())
            out["copy_time"] = a - t
            out["wall"] = time.monotonic() - t
            return out

        try:
            yield calc
        finally:
            proc.stdin.close()
            proc.wait(timeout=30)
            if proc.returncode:
                raise RuntimeError(proc.returncode)
