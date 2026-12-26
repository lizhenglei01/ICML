"""Read two complete offline CSV exports. Write summary only to stdout."""

import csv, json, sys
from pathlib import Path

D = Path(__file__).resolve().parent


def read(path):
    with open(path, encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        if reader.fieldnames != ["id", "choice"]:
            raise ValueError("表头应为 id,choice")
        out = {}
        for row in reader:
            if None in row or row["id"] in out or row["choice"] not in list("ABCD"):
                raise ValueError("重复、空白或非法裁定")
            out[row["id"]] = row["choice"]
    if set(out) != set(
        r["id"]
        for r in csv.DictReader(
            (D / "l3_nontarget_blind_template.csv").read_text().splitlines()
        )
    ):
        raise ValueError("审阅编号不完整或未知")
    return out


def merge(p, q):
    a, b = read(p), read(q)
    n = len(a)
    same = sum(a[k] == b[k] for k in a)
    expected = (
        sum(list(a.values()).count(x) * list(b.values()).count(x) for x in "ABCD")
        / n**2
    )
    return dict(
        n=n,
        agreements=same,
        agreement=same / n,
        cohen_kappa=(same / n - expected) / (1 - expected) if expected != 1 else None,
        merged=[
            dict(id=k, first=a[k], second=b[k], agree=a[k] == b[k]) for k in sorted(a)
        ],
    )


if __name__ == "__main__":
    print(json.dumps(merge(*sys.argv[1:]), indent=2))
