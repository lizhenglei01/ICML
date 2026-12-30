"""Offline corpus census. Store content hashes rather than filesystem locations."""

from cases import *
from native import rows
from threading import Lock
from collections import defaultdict

lock = Lock()
counts = Counter()
seen = {}
pools = defaultdict(set)


def add(k, n=1):
    with lock:
        counts[k] += n


def observe(name, b):
    h = digest(b)
    label = next(
        (
            k
            for k in (
                "fmwc",
                "wtm",
                "euses",
                "spreadsheetbench",
                "raw_verified",
                "sealed_",
                "mit",
                "github",
                "officeagent",
                "private_raw",
                "harvested_raw",
            )
            if k in name.lower()
        ),
        "other",
    )
    with lock:
        pools[label].add(h)
        if h in seen:
            return
        seen[h] = None
    try:
        with zipfile.ZipFile(io.BytesIO(b)) as z:
            ss = [p for p in z.namelist() if re.search("^xl/worksheets/[^/]+.xml$", p)]
            n = 0
            bound = False
            if len(ss) >= 3:
                if sum(z.getinfo(s).file_size for s in ss) > 256 * 1024**2:
                    raise ValueError()
                for s in ss:
                    x = z.read(s)
                    n += len(re.findall(rb"<(?:\w+:)?f(?=[ />])", x))
                    if not bound:
                        bound = bool(
                            re.search(
                                rb"<(?:\w+:)?f(?: [^>]*)?>[^<]*?\b(?:MAX|MIN|IF)\(",
                                x,
                                re.I,
                            )
                        )
            seen[h] = [len(ss), n, int(bound)]
    except Exception:
        add("xml_unreadable_or_large")


def file(p):
    l = p.lower()
    try:
        if l.endswith((".xlsx", ".xlsm", ".xltx", ".xltm")):
            if re.search(
                r"/(?:output|gold|review|yield_audit|settlement|access|port_history|pump_budget|[ukhc]|upstream_xml_counterfactual|output_for_lo|before|after|probe)\.xlsx$|/(?:frozen_inputs|model_outputs|runs|rollouts|ablation_beacons)/",
                l,
            ) and not re.search("raw|workbooks|dataset|external_source_cache", l):
                add("derived_excluded")
                return
            if os.stat(p).st_size > 64 * 1024**2:
                add("large")
                return
            add("direct")
            observe(p, Path(p).read_bytes())
        elif l.endswith(".zip"):
            add("zip")
            with zipfile.ZipFile(p) as z:
                for m in z.infolist():
                    if m.filename.lower().endswith(
                        (".xlsx", ".xlsm", ".xltx", ".xltm")
                    ):
                        if m.file_size > 64 * 1024**2:
                            add("large")
                            continue
                        try:
                            add("members")
                            observe(p + "/" + m.filename, z.read(m))
                        except Exception:
                            add("bad_member")
        else:
            add("unsupported")
    except Exception:
        add("unreadable")


def census(names, errors):
    for root in ["<MEDIA>/", "<MNT>/"]:
        add(root.split("/")[1], sum(x.startswith(root) for x in names))
    add("find_errors", errors)
    add("fmwc_paths", sum("fmwc" in p.lower() for p in names))
    with ThreadPoolExecutor(10) as pool:
        for n, _ in enumerate(pool.map(file, names)):
            if n % 5000 == 0:
                print(n, counts, flush=True)

    def stats(hs):
        ok = [seen[h] for h in hs if seen[h] and seen[h][0] >= 3 and seen[h][1] >= 150]
        return [len(hs), len(ok), sum(x[2] for x in ok)]

    r = rows(P166 / "corpus_scan_summary.csv")
    for i in cases:
        assert index()[i]["sha256"] in seen, i
    result = {
        "counts": counts,
        "pools": {k: stats(v) for k, v in pools.items()},
        "total": stats(seen),
        "catalog": Counter(x["stage"] for x in r),
        "catalog_match": sum(x["sha256"] in seen for x in r),
        "clean": stats(
            [x["sha256"] for x in r if x["stage"] == "scanned" and x["sha256"] in seen]
        ),
    }
    for p, v in [("survey.json", result), ("ledger.json", seen)]:
        (D / p).write_text(
            json.dumps(v, indent=1 if p == "survey.json" else None, sort_keys=True)
            + "\n"
        )


if __name__ == "__main__":
    if "--snapshot" in sys.argv:
        census(
            (D / "inventory.raw").read_text().splitlines(),
            len((D / "find_errors").read_text().splitlines()),
        )
    else:
        q = subprocess.run(
            ["find", "<DATA>", "<POOL_ROOT>", "-type", "f", "("]
            + sum(
                [
                    ["-iname", ext, "-o"]
                    for ext in ["*.xls*", "*.ods", "*.zip", "*.7z", "*.tar*"]
                ],
                [],
            )
            + ["-iname", "*.rar", ")", "-print0"],
            capture_output=True,
        )
        census(
            [
                os.fsdecode(p)
                for p in q.stdout.split(b"\0")
                if p and not os.fsdecode(p).startswith(str(D) + "/")
            ],
            len(q.stderr.splitlines()),
        )
