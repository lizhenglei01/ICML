"""Offline consistency checks. All paths are relative to this file."""

from pathlib import Path
from collections import Counter, defaultdict
from statistics import mean
import csv, hashlib, json, math, re, runpy, ast

if not __debug__:
    raise RuntimeError("Assertions required")
P = Path(__file__).resolve().parent


def read(f):
    return json.loads(f.read_bytes())


def rows(f):
    with f.open(encoding="utf-8-sig", newline="") as h:
        return list(csv.DictReader(h))


def test_static():
    sb = cd = folder = P
    lock = read(next(P.glob("*protocol_lock.json")))
    status = read(folder / "status.json")
    assert status["model_calls"] == status["network_calls"] == 0
    assert status["approved"] is False and status["public_release"] == "hold"
    assert status["human_audit_status"] == "pending"
    census = rows(sb / "sb2v_full_census.csv")
    selected = rows(sb / "hard_cascade_manifest.csv")
    deps = rows(sb / "dependency_audit.csv")
    matrix = rows(sb / "hard_cascade_adversarial_comparison.csv")
    tasks = {r["task"] for r in selected}
    assert len(census) == len({r["task"] for r in census}) == 247
    assert len(tasks) == len(selected) == len({r["cluster"] for r in selected}) == 11
    assert all(
        {k: r[k] for k in census[0]} in census and r["hard_tail"] == "1"
        for r in selected
    )
    assert len(deps) == 11 and {r["task"] for r in deps} == tasks
    assert [sum(int(r[k]) for r in selected) for k in ("targets", "active")] == [
        2239,
        962,
    ]
    assert len(matrix) == len({(r["task"], r["variant"]) for r in matrix}) == 66
    for variant, expected in zip(
        "Gold Equivalent_Formula Hardcoded_Values Partial_Fix_Miss_Subset Origin_Matched_Wrong_Formula NonTarget_Collateral_Edit".split(),
        [(11, 11, 11, 11)] * 2
        + [(10, 0, 11, 0), (0, 0, 1, 0), (10, 11, 11, 0), (9, 0, 11, 0)],
    ):
        group = [r for r in matrix if r["variant"] == variant]
        assert {r["task"] for r in group} == tasks
        assert (
            tuple(
                sum(int(r[k]) for r in group)
                for k in ("Official", "Static", "Origin", "AutoCleanDynamic")
            )
            == expected
        )
    assert sum(int(x["hard_tail"]) for x in census) == 98
    assert set(lock["tasks"]) == tasks and lock["executed_slots"] == 0


if __name__ == "__main__":
    test_static()
    print("PASS", P.name)
