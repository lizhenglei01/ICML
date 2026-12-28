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


data = load("paired_results.json")
assert data["model_calls"] == 4 and launches(4) == set(data["tasks"])
for key, count in (("04_01", 806), ("01_01", 1030)):
    c, h = (data["tasks"][key + suffix] for suffix in ("_C", "_H"))
    assert c["official_pass"] and c["regression"] == 0 and not h["official_pass"]
    assert len(set(h["cache_cleared"]["value_differences"])) == count
    assert not h["cache_cleared"]["errors"]
cash = load("cash_probe.json")
assert cash == data["cash_probe"] and cash["gold"]["X28"] > cash["C"]["X28"]
