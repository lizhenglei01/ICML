"""Read-only checks on the distributed evidence."""
import csv
import json
from pathlib import Path

if not __debug__:
    raise RuntimeError("Assertions required")
D = Path(__file__).resolve().parent


def load(name):
    return json.loads((D / name).read_bytes())


data = load("evidence.json")
assert data["model_calls"] == 0
with (D / "debugging10_audit.csv").open(encoding="utf-8-sig") as f:
    rows = list(csv.DictReader(f))
assert len(rows) == len(set(r["id"] for r in rows)) == len(data["tasks"]) == 10
for row in rows:
    task = data["tasks"][row["id"]]
    assert task["official_pass"]
    for field in ("input_sha256", "gold_sha256", "correct", "targets", "regression"):
        assert row[field] == str(task[field])
