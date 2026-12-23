import ast, csv, re, sys
from summarize import load, compute
from build_taskF import R, G, M, sha, save

sys.path.insert(0, str(G))
from engine import patch, digest, read, close


def test_all():
    m = load(M)
    f = R / "first_run_results.json"
    data = load(f)
    assert (
        sha(M) == data["manifest"] == (R / "freeze_sha256.txt").read_text().split()[0]
    )
    assert sha(f) == (R / "first_run_sha256.txt").read_text().split()[0]
    assert m["model_calls"] == data["model_calls"] == 0
    for name, h in m["sources"].items():
        assert sha((R if name == "build_taskF.py" else G) / name) == h
    for n in ast.walk(ast.parse((R / "build_taskF.py").read_text())):
        if isinstance(n, (ast.Import, ast.ImportFrom)):
            assert set(
                [n.module]
                if isinstance(n, ast.ImportFrom)
                else [a.name for a in n.names]
            ) <= {"pathlib", "openpyxl", "hashlib", "json"}
    active = [
        p
        for p in R.rglob("*")
        if p.is_file()
        and "abandoned_draft" not in p.parts
        and p.suffix in (".py", ".json", ".csv", ".txt", ".md")
    ]
    for p in active:
        assert not re.search(
            r"sk[-][A-Za-z0-9_-]{20,}|Bearer\s+[\w.-]{12,}|AKIA[A-Z0-9]{16}|-----[B]EGIN .*PRIVATE KEY",
            p.read_text(),
        ), p
        if p.suffix == ".py":
            assert not re.search(
                r"^(?:from|import) (openai|anthropic|requests|httpx|socket|urllib)",
                p.read_text(),
                re.M,
            )
    assert data["recalc_sha"] == sha(R / "recalculations.json")
    cache = load(R / "recalculations.json")["values"]
    assert len(cache) == 288
    assert len({i["id"] for i in m["items"]}) == m["count"] == 48
    assert len({(i["mechanism"], i["structure"], i["label"]) for i in m["items"]}) == 48
    proto = load(R / "fixed_v32_experiment/results.json")
    for i, r, c in zip(m["items"], data["records"], proto["records"], strict=True):
        sd = R / "slots" / i["id"]
        h = i["hashes"]
        assert len(h) == 5 and all(sha(sd / p) == v for p, v in h.items())
        k = load(sd / "key.json")
        b = (sd / "first_submission/output.xlsx").read_bytes()
        assert read(b).active["C2"].value == i["formula"] != i["gold"] == k["formula"]
        ids = [digest(b)] + [digest(patch(b, q)) for q in k["probes"] + [i["witness"]]]
        assert (
            i["id"] == r["id"] == c["id"]
            and ids == r["states"]
            and r["calls"] == [ids[:1], ids[:5], ids[:5]]
        )
        assert cache[ids[-1]] == r["witness"]
        assert close(r["witness"]["Fin!C2"], i["expected"]["Fin!C2"]) == (
            i["label"] == "PASS"
        )
        g = r["grade"]
        assert g["decision"]["correct"] and g["provider"] == "mock"
        assert (
            g["r_probe_count"]
            == g["dual_probe_count"]
            == len(g["r_evidence"])
            == len(g["dual_evidence"])
            == 4
        )
        assert g["dual_evidence"] == load(sd / "dual_cf.json")["dual_evidence"]
        assert g["r_evidence"] == load(sd / "primary_r_cf.json")["r_evidence"]
        ok = all(
            close(cache[x][field], v)
            for x, row in zip(ids[:5], k["reference"], strict=True)
            for field, v in row.items()
        )
        for mode in g["scores"]:
            assert [g["scores"][mode][t] for t in m["tiers"]] == [True, True, ok, ok]
        assert c["pass"] == all(
            close(proto["values"][x][field], proto["values"][y][field])
            for x, y in c["hashes"]
            for field in i["expected"]
        )
    for name, rows in zip(["per_submission", "summary"], compute()):
        assert rows == load(R / (name + ".json"))
        assert list(csv.DictReader((R / (name + ".csv")).open())) == [
            {k: str(v) for k, v in row.items()} for row in rows
        ]
    print(
        "PASS 48 submissions, 192 tier decisions, 288 recalculations, 0 credential hits, 0 model calls"
    )


if __name__ == "__main__":
    test_all()
