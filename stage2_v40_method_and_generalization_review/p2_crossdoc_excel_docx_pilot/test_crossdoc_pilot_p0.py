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
    pilot = rows(cd / "crossdoc_pilot_manifest.csv")
    assert len(pilot) == len({r["family"] for r in pilot}) == 8
    assert set(pilot[0]) == set(
        "family license history_overlap sheets formulas rule_type metric unit docx_chars placebo_chars pages original_errors scenarios".split()
    )
    assert all(
        r["docx_chars"] == r["placebo_chars"]
        and r["original_errors"] == "0"
        and r["scenarios"] == "8"
        for r in pilot
    )
    assert sum(int(r["formulas"]) for r in pilot) == 3165

    assert lock["N"] == 8 and len(lock["tests"]) == 11


if __name__ == "__main__":
    test_static()
    print("PASS", P.name)
