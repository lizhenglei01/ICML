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


data = load("live_results.json")
tasks = data["tasks"]
assert set(tasks) == set(load("sb2v4_task_audit.json")["tasks"])
held = tasks["Debugging/05_02"]
assert held["status"] == "hold" and held["model_calls"] == 0
assert data["model_calls"] == 3 and launches(3) == set(tasks) - {"Debugging/05_02"}
for key in launches(3):
    assert tasks[key]["status"] == "scored" and not tasks[key]["official_pass"]
