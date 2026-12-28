import hashlib, os, re, json, csv, zipfile
from pathlib import Path

D = Path(__file__).resolve().parent


def get(n):
    return json.loads((D / n).read_bytes())


def digest(n):
    return hashlib.sha256((D / n).read_bytes()).hexdigest()


def test_run():
    ids = set("02_01 05_01 08_01 09_01 01_08 04_07 07_02 03_10 06_01 10_01".split())
    pf = "healthy10_preflight.json"
    p = get(pf)
    a = get("healthy10_results.json")
    ledger = [json.loads(l) for l in (D / "ledger.jsonl").read_text().splitlines()]
    rows = list(csv.DictReader((D / "healthy10_summary.csv").open()))
    assert len(rows) == len(ledger) == len(a["tasks"]) == 10 and p["model_calls"] == 0
    assert (
        {r["id"] for r in rows}
        == {r["task"] for r in ledger}
        == set(p["slots"])
        == set(a["tasks"])
        == ids
    )
    assert sum(r["model_calls"] for r in ledger) == a["model_calls"] == 10
    assert (
        a["Gemini"] == a["retries"] == 0
        and a["model_identity"] == "unverified"
        and a["public_release"] == "hold"
    )
    assert "7.3.7.2" in p["lo"]
    assert (
        sum(t["raw"]["official_pass"] for t in a["tasks"].values())
        == a["official_pass"]
    )
    assert (
        sum(t["symmetric"]["official_pass"] for t in a["tasks"].values())
        == a["symmetric_pass"]
    )
    assert sum(len(t["groups"]) for t in a["tasks"].values()) == a["clusters"]
    assert sum(t["numeric"] for t in a["tasks"].values()) == a["numeric"]
    assert sum(t["edited"] == 0 for t in a["tasks"].values()) == a["no_content_change"]
    for row in rows:
        t = a["tasks"][row["id"]]
        assert all(
            int(row[k]) == t[k]
            for k in ["formula", "constant", "numeric", "all_value_changes"]
        )
        assert int(row["clusters"]) == len(t["groups"])
    times = []
    for r in ledger:
        i = r["task"]
        baseline = p["slots"][i]
        t = a["tasks"][i]
        lock = get(i + ".lock.json")
        assert all(lock[k] == v for k, v in r.items())
        assert r["preflight_sha256"] == digest(pf)
        assert (
            r["model"] == "gpt-6.3-astra"
            and r["reasoning_effort"] == "high"
            and r["model_identity"] == "unverified"
        )
        assert r["Gemini"] == r["retries"] == 0 and r["model_calls"] == 1
        assert (
            r["input_sha256"] == baseline["input_sha256"]
            and r["prompt_sha256"]
            == hashlib.sha256(p["prompt"].encode()).hexdigest()
            == baseline["prompt_sha256"]
        )
        assert (
            baseline["baseline"]["strict_pass"]
            and baseline["baseline"]["regression"] == 0
        )
        assert lock["first_sha256"] == t["first_sha256"] == digest(i + "<WORKBOOK>")
        assert t["byte_identical"] == (r["input_sha256"] == lock["first_sha256"])
        assert (
            t["edited"]
            == t["formula"] + t["constant"]
            == sum(len(c["cells"]) for c in t["groups"])
        )
        assert t["edited"] == len(set(k for c in t["groups"] for k in c["cells"]))
        assert t["numeric"] == len(set(t["numeric_cells"]))
        for g in (t["raw"], t["symmetric"]):
            assert g["official_pass"] == (
                g["correct"] == g["targets"]
                and round(
                    (g["regression_total"] - g["regression"]) / g["regression_total"], 4
                )
                >= 0.998
            )
        assert (
            lock["exit_code"] == 0
            and not lock["timeout"]
            and lock["candidates"] == 1
            and lock["turns"] == 1
        )
        times.extend([(r["start"], 1), (lock["end"], -1)])
        try:
            os.killpg(lock["pgid"], 0)
        except ProcessLookupError:
            pass
        else:
            raise AssertionError(i)
    peak = n = 0
    for _, v in sorted(times):
        n += v
        peak = max(n, peak)
    assert peak == 5 and n == 0
    sums = {
        l.split("  ", 1)[1]: l[:64] for l in (D / "SHA256SUMS").read_text().splitlines()
    }
    assert set(sums) == {
        f.name for f in D.iterdir() if f.is_file() and f.name != "SHA256SUMS"
    }
    banned = re.compile(
        rb"abs"
        + rb"Path|file:"
        + rb"///|[A-Za-z]:\\|/(?:home|tmp|Users|media/[^/]+|mnt|root|private/var)/|[\w.-]+@[\w.-]+\.[a-zA-Z]{2,}"
    )
    for name, h in sums.items():
        assert digest(name) == h
        if name.endswith("<WORKBOOK>"):
            with zipfile.ZipFile(D / name) as z:
                assert not z.testzip()
                for f in z.namelist():
                    if f.endswith((".xml", ".rels")):
                        assert not banned.search(z.read(f)), (name, f)
        else:
            assert not banned.search((D / name).read_bytes()), name
    print(
        "PASS 10 Astra high, peak 5, Gemini 0, retries 0, hashes verified, leaks 0, residual groups 0"
    )


if __name__ == "__main__":
    test_run()
