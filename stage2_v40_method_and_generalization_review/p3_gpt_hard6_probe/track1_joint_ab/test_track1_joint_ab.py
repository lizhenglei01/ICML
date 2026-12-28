"""Read-only checks on the distributed evidence."""
import csv
import json
from pathlib import Path

if not __debug__:
    raise RuntimeError("Assertions required")
D = Path(__file__).resolve().parent


def load(name):
    return json.loads((D / name).read_bytes())


def launches(n):
    rows = [json.loads(line) for line in (D / "ledger.jsonl").read_bytes().splitlines()]
    tasks = [r["task"] for r in rows if r.get("event", "launch") == "launch"]
    assert len(tasks) == len(set(tasks)) == n
    return set(tasks)


assert load("step1_offline_validation.json")["selftest"]
data = load("live_results.json")
assert data["model_calls"] == 2
assert launches(2) == set(data["results"]) == {"2768", "52216"}
total = 0
for row in data["results"].values():
    assert row["strict_content_pass"] and not row["outside_changes"]
    scores = row["scores"]["results"]
    assert set(scores) == {"00", "01", "10", "11"}
    for s in scores.values():
        assert s["correct"] == s["n"] and s["pass"]
        total += s["n"]
assert total == 108
