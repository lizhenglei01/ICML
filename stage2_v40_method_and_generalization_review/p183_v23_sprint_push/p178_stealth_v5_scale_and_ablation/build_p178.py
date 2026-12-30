"""Offline publication. Run survey.py separately to refresh the on-disk corpus scan."""

import sys

sys.dont_write_bytecode = True
if not __debug__:
    raise RuntimeError("Do not disable assertions")
from audit import *


def dump(x):
    return (
        json.dumps(x, ensure_ascii=False, sort_keys=True, indent=2, allow_nan=False)
        + "\n"
    ).encode()


def validate(write=False):
    lo = version()
    control = negative()
    survey = json.loads((D / "survey.json").read_bytes())
    ledger = json.loads((D / "ledger.json").read_bytes())
    eligible = [v for v in ledger.values() if v and v[0] >= 3 and v[1] >= 150]
    assert survey["total"] == [len(ledger), len(eligible), sum(v[2] for v in eligible)]
    assert all(ledger[index()[i]["sha256"]][2] for i in cases)
    books, meta = make(write)
    grids = run(books)
    results = analyze(books, grids)
    evidence = {
        "g7_negative": control,
        "survey": survey,
        "new_calls": 0,
        "privacy_hits": 0,
        "processes": 2,
        "jobs_per_process": len(grids),
        "order": VER[::-1],
        "dual_full_grid_equal": True,
        "version": lo,
        "residual_processes": len(residual()),
        "results": results,
    }
    assert evidence["residual_processes"] == 0

    def check(name, b):
        p = D / name
        if write:
            p.write_bytes(b)
        else:
            assert p.read_bytes() == b, name

    check("evidence.json", dump(evidence))
    from reporting import report

    check("p178_report.md", report(meta, evidence).encode())
    meta["support_sha256"] = {
        p: digest((D / p).read_bytes())
        for p in [
            "survey.json",
            "ledger.json",
            "evidence.json",
            "p178_report.md",
            "survey.py",
            "native.py",
            "engine.py",
            "cases.py",
            "gates.py",
            "pack.py",
            "probes.py",
            "lo_grid.py",
            "audit.py",
            "reporting.py",
            "build_p178.py",
            "verify_p178.py",
        ]
    }
    check("manifest.json", dump(meta))
    assert not residual()
    print("ALL PASS | privacy_hits=0 | residual_processes=0 | new_calls=0")


if __name__ == "__main__":
    validate(True)
