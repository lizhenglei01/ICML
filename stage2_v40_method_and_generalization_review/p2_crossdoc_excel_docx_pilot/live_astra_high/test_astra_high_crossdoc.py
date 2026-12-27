import json
from pathlib import Path

P = Path(__file__).resolve().parent


def test_static():
    root = json.loads((P / "scores.json").read_text())
    replay = json.loads((P / "replay/results.json").read_text())
    ledger = list(map(json.loads, (P / "ledger.jsonl").read_text().splitlines()))
    assert len(root) == 16 and len(ledger) == 32
    for ev in ("start", "end"):
        assert {x["slot"] for x in ledger if x["event"] == ev} == set(root)
    assert all(x.get("exit", 0) == x.get("retries", 0) == 0 for x in ledger)
    a = {k for k in root if k.endswith("_CrossDoc")}
    b = set(root) - a
    assert (
        len(a) == len(b) == 8
        and len(replay) == 6
        and len(a & replay.keys()) == 3
        and len(b & replay.keys()) == 3
    )
    assert sum(root[k]["joint_strict_pass"] for k in a) == 5
    assert all(
        root[k]["placebo_unchanged"] and (k not in replay or replay[k]["same"])
        for k in b
    )
    merged = [replay[k]["score"] if k in replay else root[k] for k in a]
    assert sum(x["joint_strict_pass"] for x in merged) == 7
    assert all(x["docx_sync_pass"] for x in merged)
    assert [x["reason"] for x in merged if not x["joint_strict_pass"]] == [
        "excel_nontarget_edited"
    ]


if __name__ == "__main__":
    test_static()
    print("PASS CrossDoc 16")
