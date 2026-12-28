import sys

sys.dont_write_bytecode = True
from audit import *


def checksum():
    return "".join(
        hashlib.sha256(p.read_bytes()).hexdigest()
        + "  "
        + p.relative_to(R).as_posix()
        + "\n"
        for p in sorted(R.rglob("*"))
        if p.is_file()
        and p.name != "SHA256SUMS"
        and "__pycache__" not in p.parts
        and not p.relative_to(R).parts[0].startswith("p8-lo-")
    )


def test_frozen():
    assert (R / "SHA256SUMS").read_text() == checksum()
    j = lambda p: json.loads((R / p).read_text())
    m = j("manifest.json")
    tasks = m["tasks"]
    a = j("latent_dial_selftest.json")
    assert len(tasks) == 24 and not any(
        m[k] for k in ["model_calls", "gemini_calls", "network_calls"]
    )
    assert m["blind_prompt"] == (R / "blind_prompt.txt").read_text()
    ledger = list(csv.DictReader((R / "screening_ledger.csv").open()))
    rows = [x for x in ledger if x["reason"].startswith("selected")]
    assert (
        len(rows) == 6 and len(ledger) == 393 and {x["id"] for x in rows} == set(spec)
    )
    for k in ["template", "source", "sha256"]:
        assert len({x[k] for x in rows}) == 6
    assert all(int(x["errors"]) + int(x["links"]) + int(x["tables"]) == 0 for x in rows)
    assert verify(a["runs"]) == a["categories"]
    assert stats(tasks) == a["heuristics"]
    assert all(
        a["heuristics"]["latent"][k] == dict(total=8, hits=0, rate=0)
        for k in ("H1", "H2", "H3")
    )
    assert collections.Counter(t["source"] for t in tasks.values()) == dict.fromkeys(
        spec, 4
    )
    for i in spec:
        assert j("restricted/" + i + "/run.json") == a["runs"][i]
    gold = {}
    for tid, t in tasks.items():
        i = t["source"]
        arm = t["arm"]
        x = a["runs"][i][str(int(arm == "healthy_default_B"))]
        assert t["input"] == "blind/" + tid + "/input.workbook" and re.fullmatch(
            "[a-f0-9]{16}", tid
        )
        assert all(t[k] == x[k] for k in ["targets", "gold", "probes"])
        b = (R / t["input"]).read_bytes()
        assert b == (R / "restricted" / i / (arm + ".workbook")).read_bytes()
        with zipfile.ZipFile(io.BytesIO(b)) as z:
            for n in z.namelist():
                assert not n.startswith(
                    ("xl/externalLinks/", "xl/queryTables/", "xl/connections.xml")
                )
                if n.endswith((".xml", ".rels")):
                    assert not re.search(
                        rb'(?:/(?:home|Users|media)/|[A-Z]:\\|LOCAL_FILE_URI|TargetMode="External")',
                        z.read(n),
                    ), (i, n)
        if t["gold"] not in gold:
            gold[t["gold"]] = cells((R / t["gold"]).read_bytes())
        db = gold[t["gold"]]
        d = cells(b)
        T = t["targets"]
        assert T == [spec[i][0] + "!" + k for k in spec[i][1].split()]
        if i == "B4_012":
            assert all(
                d["Assumptions!" + col + "11"][0] == "constant"
                and "Assumptions!" + col + "13" not in d
                for col in "GHIJK"
            )
            assert all("Assumptions!" + col + "12" not in d for col in "FL")
        if not arm.startswith("healthy"):
            assert all(db[k] != d[k] for k in T)
        if i in ("B5_006", "B8_008"):
            assert len(T) == (6 if i == "B5_006" else 288)
            assert set(t["probes"][1]) == set(spec[i][-1])
            if arm.startswith("latent"):
                for k, ref in zip(T, spec[i][-2], strict=True):
                    before, after = db[k][1].split(ref)
                    assert re.fullmatch(
                        re.escape(before) + r"[0-9]+(?:\.[0-9]+)?" + re.escape(after),
                        d[k][1],
                    )
        assert all(db.get(k) == d.get(k) for k in (db.keys() | d.keys()) - set(T))
        assert [db[k][1] for k in T] == x["formula"] and [d[k][1] for k in T] == x[
            "arms"
        ][arm]
        assert heur(b, T, x["checks"][arm]) == t["heuristics"] == a["by_task"][tid]
        assert tid in (R / "latent_dial_fairness_audit.md").read_text()
    print("24 tasks, 7 adversarial categories, H1/H2/H3, SHA256SUMS — ALL PASS")


if __name__ == "__main__":
    test_frozen()
