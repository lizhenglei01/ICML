from .run import A, C, D, sha, put, json
from collections import Counter


def read(p):
    return json.loads(p.read_bytes())


def verify():
    assert (
        sha(A / "seal.json")
        == "ce3720f30e063fae6c05bde1f8f9ef33feced1725ccc52dc968906693af8e841"
    )
    for root, name in [(A, "seal.json"), (C, "freeze.json")]:
        for n, digest in read(A / name).items():
            assert sha(root / n) == digest


def reveal():
    verify()
    key = read(A / "private/key.json")
    targets = {
        r["family"]: r["target"]
        for r in read(D / "audit40_semi/verified/private/selection.json")
        if r["family"] != "fm01"
    }
    output = {}
    for i, (f, k, p, h) in key.items():
        assert sha(D / p) == h
        family = "fm02" if f == "diagnostic" else f
        assert family in targets
        rows = read(A / "sealed" / (i + ".json"))
        (target,) = [r for r in rows if [r["sheet"], r["addr"]] == targets[family]]
        counts = Counter(r["status"] for r in rows)
        ranked = [r for r in rows if "rank" in r]
        data = dict(
            id=i,
            formulas=len(rows),
            status=counts,
            candidates=len(ranked),
            target=target,
            any_alert=bool(ranked),
        )
        for cutoff in (1, 5):
            data[str(cutoff)] = dict(
                selected=sum(r["rank"][1] <= cutoff for r in ranked),
                hit=target.get("rank", [10**9] * 2)[1] <= cutoff,
                upper=target.get("rank", [10**9] * 2)[0] <= cutoff,
            )
        output.setdefault(f, {})[k] = data
    assert len(output) == 6 and all(
        set(x) == {"error", "healthy"} for x in output.values()
    )
    return output


def summarize(pairs):
    return dict(
        n=len(pairs),
        healthy_any=sum(x["healthy"]["any_alert"] for x in pairs),
        **{
            str(k): dict(
                strict=sum(x["error"][str(k)]["hit"] for x in pairs),
                upper=sum(x["error"][str(k)]["upper"] for x in pairs),
                healthy_alert=sum(x["healthy"][str(k)]["selected"] > 0 for x in pairs),
            )
            for k in (1, 5)
        }
    )


if __name__ == "__main__":
    data = reveal()
    summary = {
        g: summarize(
            [x for f, x in data.items() if (f == "diagnostic") == (g == "diagnostic")]
        )
        for g in ["main", "diagnostic"]
    }
    put(A / "report.json", dict(summary=summary, rows=data))
    print(summary)
    for f, x in sorted(data.items()):
        for k, r in sorted(x.items()):
            t = r["target"]
            print(
                f,
                k,
                r["formulas"],
                r["candidates"],
                t["status"],
                t.get("rank"),
                t.get("score"),
                [a["n"] for a in t["axes"]],
                r["1"]["selected"],
                r["5"]["selected"],
                r["status"].get("insufficient", 0),
            )
