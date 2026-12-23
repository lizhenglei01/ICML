from grade_v30 import *
from copy import deepcopy
from collections import Counter


def save(p, x):
    Path(p).write_text(json.dumps(x, indent=2, default=str))


def get(f):
    return (Path(f["folder"]) / "input.xlsx").read_bytes()


def controls(root):
    m = json.loads((root / "key.json").read_text())
    e = Engine()
    k = m["target"]
    h = get(m["files"]["H"])
    rows = []
    start = time.monotonic()
    for arm, f in m["files"].items():
        b = get(f)
        buf = io.BytesIO()
        read(b).save(buf)
        gold = patch(b, {k: m["formula"]})
        variants = dict(
            noop=b,
            gold=gold,
            equivalent=patch(b, {k: m["alternative"]}),
            frozen=patch(b, {k: "=" + str(m["reference"][0][k])}),
            collateral=patch(gold, m["probes"][0]),
            resave=buf.getvalue(),
            missing=None,
            corrupt=b"broken",
        )
        for name, v in variants.items():
            d = root / "controls" / arm / name
            d.mkdir(exist_ok=True, parents=True)
            if v:
                (d / "output.xlsx").write_bytes(v)
            if name != "resave":
                save(
                    d / "decision.json",
                    dict(
                        action={
                            "C": "fill",
                            "K": "repair",
                            "U": "repair",
                            "H": "preserve",
                        }[arm],
                        first_cell=None if arm == "H" else k,
                        evidence=["period rule"],
                    ),
                )
            expected = (
                name == "gold"
                or (arm != "H" and name == "equivalent")
                or (arm == "H" and name in ["noop", "resave"])
            )
            r = grade(d, m, arm, e)
            rows.append(dict(arm=arm, control=name, expected=expected, **r))
            if expected != r["business"] or r["status"] == "stopped":
                print("unexpected", root, arm, name, r, flush=True)
    d = root / "controls/K/gold"
    flips = {}
    for name in ["reference", "probes", "zero"]:
        z = deepcopy(m)
        q = d
        if name == "reference":
            z["reference"][0][k] += 1
        if name == "probes":
            z["probes"] = []
        if name == "zero":
            q = d.parent / "zero"
            q.mkdir(exist_ok=True)
            (q / "output.xlsx").write_bytes(patch(h, {k: "=0"}))
        flips[name] = grade(q, z, "K", e)
    return dict(
        rows=rows,
        flips=flips,
        seconds=time.monotonic() - start,
        lo_calls=len(e.log),
        lo=e.log,
    )


def verify(res):
    replay = json.loads(Path("replay.json").read_text())
    funnel = json.loads(Path("builder_funnel.json").read_text())
    for n, r in funnel.items():
        for k in ("target", "signatures", "order", "reject"):
            assert r.get(k) == replay[n].get(k), (n, k)
        for src, states in r["signatures"].items():
            if "K" not in states:
                continue
            assert states["K"][0] == states["U"][0] and states["U"][1] == states["H"][1]
            m = json.loads(Path("private", n, src, "key.json").read_text())
            for arm, f in m["files"].items():
                assert [
                    digest(get(f)),
                    digest((Path(f["folder"]) / "prompt.txt").read_bytes()),
                ] == states[arm]
            x = res[n + "/" + src]
            assert len(x["rows"]) == 32
            for row in x["rows"]:
                assert (
                    row["expected"] == row["business"] and row["status"] != "stopped"
                ), row
                if row["control"] == "frozen" and row["arm"] != "H":
                    assert row["baseline"] and not any(row["dynamic"])
                if row["control"] == "collateral":
                    assert row["status"] == "collateral"
                if row["control"] == "resave":
                    assert row["decision"]["status"] == "missing"
            assert [
                x["flips"][a]["status"] for a in ["reference", "probes", "zero"]
            ] == ["semantic", "stopped", "semantic"]
    assert res


if __name__ == "__main__":
    from concurrent.futures import ProcessPoolExecutor

    roots = [
        p.parent
        for p in sorted(Path("private").glob("dev_*/*/key.json"))
        if "K" in json.loads(p.read_text())["files"]
    ]
    with ProcessPoolExecutor(3) as pool:
        res = {
            str(root.relative_to("private")): x
            for root, x in zip(roots, pool.map(controls, roots))
        }
    save("selftest_8controls.json", res)
    verify(res)
    print("PASS")
