import sys

sys.dont_write_bytecode = True


def offline(event, args):
    if event.startswith("socket.") or event in (
        "subprocess.Popen",
        "os.system",
        "os.exec",
    ):
        raise RuntimeError(event)


sys.addaudithook(offline)
from audit import *
from build import raw, js
import csv, ast


def check(root):
    sums = {v[66:]: v[:64] for v in (root / "SHA256SUMS").read_text().splitlines()}
    assert set(sums) == {f.name for f in root.iterdir() if f.name != "SHA256SUMS"}
    for n, h in sums.items():
        f = root / n
        assert f.is_file() and not f.is_symlink() and sha(f.read_bytes()) == h, n


def test_all():
    check(P)
    check(D)
    q = json.loads((D / "isolated_recalc.json").read_text())
    assert q["paired_manifest"] == sha((P / "SHA256SUMS").read_bytes())
    assert (
        q["model_calls"] == q["network_calls"] == 0
        and q["human_audit_status"] == "pending"
        and q["public_release"] == "hold"
    )
    assert q["engine"] == "LibreOffice 7.3.7.2"
    for f in D.iterdir():
        assert not re.search(
            r"abs"
            + "Path"
            + r"|[/](?:home|Users|media|tmp|mnt|root|var|private|opt|data)/|file[:][/]|[A-Za-z]:[\\]|[\w.+-]+@[\w.-]+[.]\w+",
            f.read_text(),
            re.I,
        ), f.name
    for n in ["audit.py", "joint.py", "build.py"]:
        for node in ast.walk(ast.parse((D / n).read_text())):
            if isinstance(node, ast.Import):
                assert all(
                    t.name.split(".")[0] in {"sys", "math", "copy", "csv"}
                    for t in node.names
                )
            if isinstance(node, ast.ImportFrom):
                assert node.module.split(".")[0] in {
                    "pathlib",
                    "pairlib",
                    "collections",
                    "openpyxl",
                    "concurrent",
                    "audit",
                }
    rows = list(
        csv.DictReader((D / "healthy2_clusters.csv").open(encoding="utf-8-sig"))
    )
    index = {r["id"]: r for r in rows}
    assert len(rows) == len(index) == 146
    for i, (_, _, g) in pairs().items():
        a, b, z, x, y = load(i, g)
        d = q["books"][i]
        assert [sha(g), sha(a), sha(b)] == [
            d["gold_sha"],
            d["input_sha"],
            d["first_sha"],
        ]
        assert d["control_diffs"] == [0, 0] and len(d["joint"]) == 4

        def contents(w):
            return {
                s.title + "!" + c.coordinate: (c.data_type, raw(c))
                for s in w
                for c in s._cells.values()
                if c.value is not None
            }

        old, new = contents(x), contents(y)
        edited = {k for k in old.keys() | new.keys() if old.get(k) != new.get(k)}
        assert edited == set(z["edits"]["content"])
        full = d["full"]
        assert sorted(full["changes"]) == z["value_differences_vs_gold"]
        assert (len(edited), full["count"], len(d["clusters"])) == (
            (589, 806, 80) if i == "04_01" else (788, 1030, 66)
        )
        seen = []
        categories = Counter()
        for h in d["clusters"]:
            r = index[h["id"]]
            s = h["sheet"]
            cs = h["cells"]
            keys = [s + "!" + c for c in cs]
            seen.extend(keys)
            assert (
                r["category"] == h["category"] in "ABCDE"
                and r["cells"].split() == cs
                and int(r["size"]) == len(cs)
            )
            categories[h["category"]] += 1
            for n, w in [("gold", x), ("submission", y)]:
                assert js({c: raw(w[s][c]) for c in cs}) == r[n]
            diff = h["changes"]
            both = diff.keys() & full["changes"].keys()
            assert (
                h["overlap"] == len(both)
                and h["count"] == len(diff)
                and h["direct"] == len(set(keys) & diff.keys())
            )
            assert h["matched"] == len(both) - len(
                delta(
                    {k: diff[k][1] for k in both},
                    {k: full["changes"][k][1] for k in both},
                )
            )
            assert h["numeric"] == sum(
                all(type(t) in [int, float] for t in pair) for pair in diff.values()
            )
            assert (
                h["ratio"] == len(diff) / full["count"]
                and h["overlap_ratio"] == len(both) / full["count"]
            )
            assert h["category"] != "B" or not diff
            assert h["metrics"].keys() == d["gold"].keys()
        assert sorted(seen) == sorted(edited) and categories == d["categories"]
        print(i, "PASS", len(edited), len(d["clusters"]), full["count"])
    for f in Path(chr(47) + "proc").glob("[0-9]*/cmdline"):
        try:
            b = f.read_bytes()
        except OSError:
            continue
        if b"soffice" in b.split(b"\0")[0]:
            assert b"pairlo_" not in b and bytes(D) not in b
    print(
        "PASS hashes, originals, offline audit, privacy, no remaining audit office process"
    )


if __name__ == "__main__":
    test_all()
