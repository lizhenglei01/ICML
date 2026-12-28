# Static review snapshot. Paths, extensions, namespaces and environment references may be placeholders.
import tempfile, subprocess, os, signal, io, zipfile, math, re
from pathlib import Path
from lxml import etree as E

R = Path(__file__).resolve().parent
N = "{urn:archive:schemas.openxmlformats.org/spreadsheetml/2006/main}"


def sheets(z):
    rel = {
        n.get("Id"): n.get("Target").lstrip("/")
        for n in E.fromstring(z.read("xl/_rels/workbook.xml.rels"))
    }
    for s in E.fromstring(z.read("xl/workbook.xml")).find(N + "sheets"):
        t = rel[
            s.get(
                "{urn:archive:schemas.openxmlformats.org/officeDocument/2006/relationships}id"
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
                        if isinstance(x, str):
                            E.SubElement(c, N + "f").text = x[1:]
                        else:
                            E.SubElement(c, N + "v").text = str(x)
                data = E.tostring(root)
            out.writestr(zipfile.ZipInfo(n), data, compress_type=8, compresslevel=1)
        assert not left
    return buf.getvalue()


def calc(batch, force=True):
    with tempfile.TemporaryDirectory(dir=R, prefix="p7-lo-") as t:
        p = Path(t)
        u = p / "profile"
        out = p / "out"
        out.mkdir()
        if force:
            (u / "user").mkdir(parents=True)
            (u / "user/registrymodifications.xcu").write_text(
                '<oor:items xmlns:oor="urn:archive:openoffice.org/2001/registry"><item oor:path="/org.openoffice.Office.Calc/Formula/Load"><prop oor:name="OOXMLRecalcMode" oor:op="fuse"><value>0</value></prop></item></oor:items>'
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
            env=dict({}, MAX_CONCURRENCY="2"),
        )
        try:
            assert proc.wait(timeout=120) == 0
        finally:
            if proc.poll() is None:
                os.killpg(proc.pid, signal.SIGKILL)
                proc.wait()
        return [snapshot((out / f.name).read_bytes()) for f in files]


import csv, json, hashlib, time, concurrent.futures

V = R.parent
S = V.parents[1]
Z = Path("inputs/新大表漏项实验包.archive")


def sources():
    ledger = {
        x["file_sha256"]: x
        for x in csv.DictReader(
            next(V.parent.glob("v37*/taskO*/taskO_screening_ledger.csv")).open()
        )
    }
    for i, _, _, count, h, _ in list(
        csv.reader(
            io.StringIO(zipfile.ZipFile(Z).read("开源大表待筛.csv").decode("utf-8-sig"))
        )
    )[1:]:
        x = ledger[h]
        p = S / x["local_file"]
        assert hashlib.sha256(p.read_bytes()).hexdigest() == h and x["family"] == i
        yield dict(
            id=i,
            sha256=h,
            license=x["spdx_license"],
            commit=x["commit_sha"],
            listed=int(count),
        ), p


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


def delta(a, b):
    return sum(a.get(k) != b.get(k) for k in a.keys() | b.keys())


def screen(pair):
    x, p = pair
    b = p.read_bytes()
    with zipfile.ZipFile(p) as z:
        x.update(
            links=sum(
                bool(re.fullmatch("xl/externalLinks/externalLink[0-9]+.xml", n))
                for n in z.namelist()
            ),
            sheets=0,
            formula_sheets=0,
            formulas=0,
            cross=0,
            cached_errors=0,
        )
        for n, s in sheets(z):
            root = E.fromstring(z.read(n))
            fs = list(root.iter(N + "f"))
            x["sheets"] += 1
            x["formula_sheets"] += bool(fs)
            x["formulas"] += len(fs)
            shared = {f.get("si") for f in fs if f.get("si") and "!" in (f.text or "")}
            x["cross"] += sum(
                "!" in (f.text or "") or f.get("si") in shared for f in fs
            )
            x["cached_errors"] += sum(c.get("t") == "e" for c in root.iter(N + "c"))
    x["status"] = "external" if x["links"] else "pending"
    if not x["links"]:
        try:
            clean = patch(b)
            for name in ["force1", "force2", "default"]:
                t = time.monotonic()
                d = calc([b if name == "default" else clean], name != "default")[0]
                x[name + "_s"] = round(time.monotonic() - t, 3)
                x[name + "_errors"] = sum(v[0] == "e" for v in d.values())
                if name == "force1":
                    base = d
                else:
                    x[name + "_diff"] = delta(base, d)
            x["status"] = (
                "stable"
                if not (x["force2_diff"] or x["force1_errors"] or x["force2_errors"])
                else "reject"
            )
        except subprocess.TimeoutExpired:
            x["status"] = "timeout"
        except Exception as e:
            x["status"] = type(e).__name__
    print(x, flush=True)
    return x


def publish(results, hits, probes, verified):
    from collections import Counter

    ledger = list(
        csv.DictReader(
            next(V.parent.glob("v37*/laneC*/tier2_ablation_per_template.csv")).open()
        )
    )
    for x in results:
        i = x["id"]
        paths = hits[i]
        prior = [r for r in ledger if x["sha256"][:12] in r["template"]]
        assert prior and not any(int(r["valid"]) for r in prior)
        live = [
            s
            for s in paths
            if re.search(
                r"/live[^/]*?/|/(?:ledger|scores|.*_results)\.(?:csv|jsonl?)$", s, re.I
            )
        ]
        x.update(
            history_files=len(paths),
            history_index=sorted(
                hashlib.sha256(s.encode()).hexdigest()[:16] for s in paths
            ),
            prior_offline=sorted(set(r["status"] for r in prior)),
            p1_R3=any(s.endswith("/R3.json") for s in paths),
            live_matches=len(live),
            unseen=not bool(live),
            never_screened=False,
            blocks=probes.get(i, []),
        )
        for z, e in zip(x["blocks"], verified.get(i, [])):
            z.update(witness=e)
        x["rank"] = {
            "B8_008": 1,
            "B4_013": 2,
            "B8_060": 3,
            "B10_016": 4,
            "B10_054": 5,
        }.get(i)
        if x["rank"]:
            assert x["status"] == "stable" and x["unseen"] and x["license"] == "MIT"
    info = dict(
        model_calls=0,
        gemini_calls=0,
        network_calls=0,
        version=subprocess.check_output(["libreoffice", "--version"]).decode().strip(),
        unseen_scope="No identified historical live-ledger match through p6, excluding offline screens. Not proof of no exposure.",
        summary=Counter(x["status"] for x in results),
        rows=results,
    )
    (R / "mega_mit_screening.json").write_text(
        json.dumps(info, ensure_ascii=False, indent=2)
    )
    fields = sorted(set().union(*(x.keys() for x in results)) - {"history_index"})
    fields = ["id", "rank", "status"] + sorted(set(fields) - {"id", "rank", "status"})
    with (R / "mega_mit_candidates.csv").open("w", encoding="utf-8-sig") as o:
        w = csv.DictWriter(o, fieldnames=fields)
        w.writeheader()
        for x in results:
            w.writerow(
                {
                    k: (
                        json.dumps(x[k], ensure_ascii=False)
                        if isinstance(x.get(k), list)
                        else x.get(k)
                    )
                    for k in fields
                }
            )


if __name__ == "__main__":
    from history import history
    from blocks import probe, witness

    with concurrent.futures.ThreadPoolExecutor(2) as pool:
        results = list(pool.map(screen, list(sources())))
    hits = history()
    probes = {}
    verified = {}
    for x, (_, p) in zip(results, sources()):
        if x["status"] != "stable":
            continue
        i = x["id"]
        z = probes[i] = probe(p)
        verified[i] = [witness(p, k) for k in (z if i == "B4_013" else z[:1])]
    publish(results, hits, probes, verified)
