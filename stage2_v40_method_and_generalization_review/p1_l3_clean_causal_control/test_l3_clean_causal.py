import csv, json, hashlib
from pathlib import Path

P = Path(__file__).resolve().parent


def test_static():
    assert __debug__

    def rows(name):
        with (P / name).open(newline="") as f:
            return list(csv.DictReader(f))

    for line in (P / "SHA256SUMS").read_text().splitlines():
        h, n = line.split("  ")
        assert hashlib.sha256((P / n).read_bytes()).hexdigest() == h
    scores = json.loads((P / "scores.json").read_text())
    ledger = list(map(json.loads, (P / "ledger.jsonl").read_text().splitlines()))
    assert len(scores) == len(ledger) == 9 and {r["slot"] for r in ledger} == set(
        scores
    )
    assert all(r["model_calls"] == 1 and r["retries"] == 0 for r in ledger)
    assert (
        len(
            {
                (x["family"], x["cell"])
                for x in json.loads((P / "clean_patch_manifest.json").read_text())
            }
        )
        == 19
    )
    edits = rows("cell_edit_diff.csv")
    assert len(edits) == 66 + 38 + 29
    for k, s in scores.items():
        assert s["eight"] and s["formula"] and s["exit"] == 0
        assert set(s["non_target"]) == {
            x["cell"]
            for x in edits
            if "_".join([x["group"], x["family"], x["arm"]]) == k
        }
    pairs = rows("paired_comparison.csv")
    assert len(pairs) == 9
    for group, expected in [
        ("Unclean", (3, 38, 10, 0, 1)),
        ("Historical", (6, 66, 29, 0, 2)),
    ]:
        rs = [r for r in pairs if r["comparison"] == group]
        assert (
            len(rs),
            *(
                sum(int(r[k]) for r in rs)
                for k in [
                    "before_count",
                    "after_count",
                    "before_strict",
                    "after_strict",
                ]
            ),
        ) == expected
        for r in rs:
            for prefix, g in [("before", group), ("after", "Clean")]:
                k = g + "_" + r["pair"]
                if k in scores:
                    assert scores[k]["non_target_count"] == int(r[prefix + "_count"])
                    assert scores[k]["repair"] == int(r[prefix + "_strict"])


if __name__ == "__main__":
    test_static()
    print("PASS L3 9")
