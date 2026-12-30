import os, sys, tempfile, collections, json, hashlib, io, itertools, math, re, time, csv, concurrent.futures as cf
from pathlib import Path

sys.dont_write_bytecode = True
D = Path(__file__).resolve().parent
V = D.parent
tempfile.tempdir = str(D)
sys.path.insert(0, str(V))
import universal_visibility_scanner as u
from universal_visibility_scanner import (
    src,
    sc,
    xl,
    coord,
    sheet,
    rc,
    col,
    number,
    refs,
    sig,
    key,
    REF,
    translate,
)

sha = src.sha


def digest(v):
    return sha(json.dumps(v, sort_keys=True).encode())


W = D / ".work"


def tasks():
    for (s, i, p, ts), g, m in zip(
        u.tasks(),
        src.groups(),
        src.rows(src.D / "p96_legacy59_mapping.csv"),
        strict=True,
    ):
        q = g[-1][0]
        assert sha(q.read_bytes()) == m["old_U_sha256"] and g[1] == m["legacy_group_id"]
        yield s, i, p, ts, q
    for row in src.rows(sc.D / "p146_harvest_inventory.csv"):
        i = row["new_id"]
        p = sc.D / "harvested_raw" / (i + sc.book_suffix)
        assert sha(p.read_bytes()) == row["sha256"]
        yield {
            "SpreadsheetBench": "SB2V_Unseen",
            "GitHub": "GitHub_Finance",
            "WTM": "WTM_Unseen",
        }[row["source_category"].split("_")[0]], i, p, [], None


def ranges(keys):
    by = collections.defaultdict(list)
    for k in keys:
        by[sheet(k)].append(rc(coord(k)))
    return {
        s: [col(min(j)) + str(min(r)) + ":" + col(max(j)) + str(max(r))]
        for s, a in by.items()
        for r, j in [zip(*a)]
    }


def dual(files, jobs, keys, full=None):
    return sc.run_lo_dual_process(
        files, jobs, full or ranges(keys), sorted(keys), [], timeout=900
    )[0]["rows"]


def numeric_keys(c):
    return sorted(k for k, v in c.items() if v.data_type == "f" or number(v.value))


def base(t):
    s, i, p, ts, q = t
    out = W / (i + ".base")
    if out.exists():
        return
    w, c = u.load(p)
    keys = numeric_keys(c)
    raw = p.read_bytes()
    try:
        r = dual({"x": raw}, [("x", {})], keys)[0]
        z = [
            sha(raw),
            any(r[1].values()),
            [r[0][k] if number(r[0][k]) else None for k in keys],
        ]
        out.write_text(json.dumps(z))
        print(i, len(keys), z[1], flush=True)
    except RuntimeError as e:
        if "dual-process non-determinism" not in str(e):
            raise
        print(i, "NONDETERMINISTIC", flush=True)


def pool(fn, items, n=4):
    with cf.ProcessPoolExecutor(n) as ex:
        list(ex.map(fn, items))


if __name__ == "__main__":
    W.mkdir(exist_ok=True)
    sc.assert_lo_version()
    pool(base, list(tasks()))

import subprocess


class Twin:
    def __init__(self):
        self.tmp = tempfile.TemporaryDirectory(dir=D)
        self.folder = Path(self.tmp.name)
        self.readers = []
        def start():
            read_fd, write_fd = os.pipe()
            self.readers.append(os.fdopen(read_fd))
            with os.fdopen(write_fd, "w") as output:
                return subprocess.Popen(["python3", "-B", str(D / "lo_stream.py")],
                                        -1, None, subprocess.PIPE, output, text=True)
        self.workers = [start() for _ in range(2)]
    def request(self, x):
        line = json.dumps(x) + "\n"
        for idx, w in enumerate(self.workers):
            w.stdin.write(
                line.replace(
                    str(self.folder) + "/", str(self.folder) + "/" + str(idx) + "/"
                )
            )
            w.stdin.flush()
        a, b = [json.loads(reader.readline()) for reader in self.readers]
        if a != b:
            raise ValueError("dual mismatch")
        return a

    def load(self, files):
        self.request("clear")
        self.files = {}
        for name, raw in files.items():
            p = self.folder / (name + sc.book_suffix)
            self.files[name] = str(p)
            for idx in range(2):
                f = self.folder / str(idx) / p.name
                f.parent.mkdir(exist_ok=True)
                f.write_bytes(raw)

    def run(self, jobs, keys):
        return self.request(
            dict(
                jobs=[(self.files[k], x) for k, x in jobs],
                read=sorted(keys),
                ranges=ranges(keys),
                targets=[],
            )
        )

    def close(self):
        for w in self.workers:
            w.stdin.close()
        for w in self.workers:
            assert w.wait(30) == 0
        for reader in self.readers:
            reader.close()
        self.tmp.cleanup()

    def __enter__(self):
        return self

    def __exit__(self, *e):
        self.close()
