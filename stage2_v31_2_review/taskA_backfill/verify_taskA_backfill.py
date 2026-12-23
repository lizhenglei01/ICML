"""Run with --build on the source host, or without arguments on the review package."""

import gzip, hashlib, json, sys, itertools
from pathlib import Path

H = Path(__file__).resolve().parent
A = H.parents[1] / "v30_taskA_runcheck_and_dualgraph"
V = H.parents[1] / "v28_a3_real_corporate_stress"
N = "dualgraph_real_corp_results.json"
Z = H / (N + ".gz")
M = H / "dualgraph_backfill_manifest.json"


def meta(data):
    return dict(bytes=len(data), sha256=hashlib.sha256(data).hexdigest())


def verify(ok, reason):
    if not ok:
        raise ValueError(reason)


def main(build):
    if build:
        raw = (A / N).read_bytes()
        verify(
            meta(raw)
            == dict(
                bytes=2413875,
                sha256="d893781441347268f71c2451f04efce0e60be9607f2ec71657d07e0ac4ce2c01",
            ),
            N,
        )
        Z.write_bytes(gzip.compress(raw, compresslevel=9, mtime=0))
        files = {}
        hashes = {
            p: h
            for h, p in (
                line.split(maxsplit=1)
                for line in (A / "archive.sha256").read_text().splitlines()
            )
        }
        for name in (
            "sources.json",
            "real_corp_selftest.json",
            "real_corp_stress_results.json",
        ):
            record = files[name] = dict(
                expected=hashes[name], locations={}, status="missing"
            )
            for root in (A / "archive", V):
                path = root / name
                if path.is_file():
                    data = path.read_bytes()
                    record["locations"][str(path.relative_to(A.parent))] = meta(data)
                    if (
                        meta(data)["sha256"] == hashes[name]
                        and len(data) < 2000000
                        and record["status"] == "missing"
                    ):
                        (H / "archive_json" / name).write_bytes(data)
                        record.update(
                            status="copied",
                            source=str(path.relative_to(A.parent)),
                            **meta(data)
                        )
    else:
        files = json.loads(M.read_text())["archive_json"]
    for name, r in files.items():
        if r["status"] == "copied":
            b = (H / "archive_json" / name).read_bytes()
            verify(
                len(b) == r["bytes"] < 2000000
                and meta(b)["sha256"] == r["expected"] == r["sha256"],
                name,
            )
    blob = Z.read_bytes()
    data = gzip.decompress(blob)
    verify(
        len(blob) < 2000000
        and len(data) == 2413875
        and meta(data)["sha256"]
        == "d893781441347268f71c2451f04efce0e60be9607f2ec71657d07e0ac4ce2c01",
        "gzip round trip",
    )
    books = json.loads(data)["books"]
    methods = [
        (m, s) for m in ("M0", "M4_rand", "Dual_rand") for s in (11, 23, 37, 51, 67)
    ] + [
        (m, None)
        for m in ("M4_doc", "SingleHopRow", "C_only", "R_only", "Dual_priority")
    ]
    verify(len({b["company"] for b in books}) == len(books) == 4, "books")
    for b in books:
        runs = b["runs"]
        verify(
            len(runs) == 720
            and {
                (r["case"], r["policy"], r["k"], (r["method"], r["seed"])) for r in runs
            }
            == set(
                itertools.product(b["forms"], ["fixed", "boundary"], [2, 4], methods)
            )
            and len(b["forms"]) == 9,
            "runs",
        )
        verify(all(len(r["probes"]) == r["actual"] == r["k"] for r in runs), "probes")
    manifest = dict(
        original=dict(name=N, **meta(data)),
        gzip=dict(name=Z.name, **meta(blob)),
        runs=2880,
        probes=8640,
        dimensions=dict(
            books=4, cases=9, policies=2, budgets=[2, 4], method_seed_pairs=20
        ),
        archive_json=files,
    )
    if build:
        M.write_text(json.dumps(manifest, indent=2) + "\n")
    verify(json.loads(M.read_text()) == manifest and len(files) == 3, "manifest")
    print("OK", meta(blob), manifest["runs"], manifest["probes"])


if __name__ == "__main__":
    main(sys.argv[1:] == ["--build"])
