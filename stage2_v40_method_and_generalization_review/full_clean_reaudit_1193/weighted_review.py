"""Private reviewers supply a separate mapping of anonymous IDs to UIDs."""

import csv, json
from pathlib import Path

R = Path(__file__).resolve().parent


def rows(p):
    with p.open(encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def design(mapping):
    d = json.loads((R / "sampling.json").read_text())
    key = json.loads(Path(mapping).read_text())
    if key.keys() != d["weights"].keys() or len(set(key.values())) != len(key):
        raise ValueError("Invalid mapping")
    return key, d["weights"], d["population"], d["sample"]


def compute(a, b, mapping):
    key, w, N, n = design(mapping)

    def ratings(p):
        z = rows(Path(p))
        x = {r["编号"]: r["结论"].strip() for r in z}
        if (
            len(z) != len(x)
            or x.keys() != key.keys()
            or not set(x.values()) <= {"合格", "不合格", "信息不足"}
        ):
            raise ValueError(
                "需逐一填写全部 抽样卡片，编号唯一，结论限合格、不合格、信息不足"
            )
        return x

    x, y = ratings(a), ratings(b)
    z = {r["uid"]: r for r in rows(R / "five_way_ablation.csv")}

    def mass(pred):
        return sum(w[c] for c in key if pred(c))

    total = sum(w.values())
    agree = mass(lambda c: x[c] == y[c]) / total
    chance = (
        sum(
            mass(lambda c: x[c] == v) * mass(lambda c: y[c] == v)
            for v in set(x.values())
        )
        / total**2
    )
    metrics = {}
    for mode in [
        "official",
        "static",
        "origin_no_probe",
        "dynamic",
        "clean_dynamic",
        "literal",
        "official_adapted",
    ]:
        metrics[mode] = {}
        for truth, label, wrong in [("合格", "误杀", "0"), ("不合格", "放过", "1")]:
            codes = [
                c for c, u in key.items() if x[c] == y[c] == truth and z[u][mode] != ""
            ]
            denom = sum(w[c] for c in codes)
            bad = sum(w[c] for c in codes if z[key[c]][mode] == wrong)
            metrics[mode][label] = dict(
                n=len(codes),
                weighted_denominator=denom,
                weighted_errors=bad,
                rate=bad / denom if denom else None,
            )
    return dict(
        population=N,
        sampled=n,
        weighted_covered=total,
        agreement=agree,
        kappa=(agree - chance) / (1 - chance) if chance < 1 - 1e-12 else None,
        metrics=metrics,
    )


if __name__ == "__main__":
    import argparse

    p = argparse.ArgumentParser()
    p.add_argument("first")
    p.add_argument("second")
    p.add_argument("mapping")
    args = p.parse_args()
    print(
        json.dumps(
            compute(args.first, args.second, args.mapping), ensure_ascii=False, indent=2
        )
    )
