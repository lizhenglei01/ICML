import json, collections
from run_dualgraph_real_corp import score, close, methods, seeds, groups


def test_ablation():
    data = json.load(open("dualgraph_real_corp_results.json"))
    assert len(data["books"]) == 4
    c = collections.Counter()
    for b in data["books"]:
        runs = {
            (r["method"], r["seed"], r["policy"], r["case"], r["k"]): r
            for r in b["runs"]
        }
        expected = {
            (m, s, p, n, k)
            for m in methods
            for s in (seeds if m in ["M0", "M4_rand", "Dual_rand"] else [None])
            for p in ("fixed", "boundary")
            for n in groups
            for k in [2, 4]
        }
        assert set(runs) == expected and len(runs) == len(b["runs"])
        for (m, s, p, n, k), r in runs.items():
            ps = r["probes"]
            c["runs"] += 1
            assert ps == runs[m, s, p, n, 4]["probes"][:k]
            assert (
                len(ps) == r["actual"] == k
                and r["unused"] == 0
                and r["effective"] + r["invalid"] == k
            )
            assert len({tuple(a["vector"][:2]) for a in ps}) == k // 2
            for j, a in enumerate(ps):
                v = a["vector"]
                assert (
                    v[:3] == ps[j // 2 * 2]["vector"][:3]
                    and (v[3] - v[2]) * (-1 if j % 2 == 0 else 1) > 0
                )
                assert not any(a["errors"]) and a["hit"] == (
                    not close(a["candidate"], a["reference"])
                )
            assert r["detected"] == score(r["baseline"], b["base"], ps)
            if n == "zero":
                assert (
                    b["forms"][n] == "=0"
                    and r["baseline"] == 0
                    and r["detected"]
                    and all(a["hit"] and a["candidate"] == 0 for a in ps)
                )
                c["zero_hits"] += 1
            elif groups[n] == "control":
                assert not r["detected"] and not r["false_positive"]
                c["controls_passed"] += 1
            elif r["detected"]:
                keep = [a for a in ps if not a["hit"]]
                assert not score(r["baseline"], b["base"], keep)
                assert not score(r["baseline"], b["base"], [])
                c["deletion_flips"] += 1
                if m == "R_only" and n == "const_hardcode":
                    c["reference_hardcode_flips"] += 1
    assert c["reference_hardcode_flips"] == 16
    result = dict(c, passed=True, control_fp=0, budget_violations=0)
    json.dump(result, open("dualgraph_selftest.json", "w"), indent=2)
    print(result)


if __name__ == "__main__":
    test_ablation()
