from engine import *
from grade_dynamic import verify

root = Path(__file__).resolve().parent


def run(i, small=False):
    x = xs[i]
    out = dict(
        i=i, sha=x["sha256"], domain=x["domain"], sheets=x["sheets"], new_calls=0
    )
    _, clean, w, boxes, F = prepare(x)
    dd, counts, dep, ts, refs = discover(w, F)
    out.update(scan=counts, drivers=dd, status="no_input")
    if not dd:
        return out
    basis = next(
        (D / z / (x["id"] + ".json"))
        for z in ["clock_basis", "basis"]
        if (D / z / (x["id"] + ".json")).exists()
    )
    base = json.loads(basis.read_text())
    assert base["stable"] and len(set(base["hashes"])) == 1
    pids = []
    with Calc(record=pids) as c:
        grid = c.grid(clean, boxes)
        assert datahash(c.errors) == base["mask"]
        out.update(status="no_triplet", pids=pids, reject=[])
        for r in search(c, clean, boxes, F, dd, dep, ts, refs, grid, out):
            try:
                if not synchronize(c, clean, w, boxes, dd, dep, r, out, grid):
                    out["reject"].append(
                        [r["op"], r["driver"]["key"], "partial_exposure_anchoring"]
                    )
                    if len(out["reject"]) >= 4:
                        break
                    continue
                checked = verify(c, clean, w, boxes, F, r, pids)
                out.update(status="PASS", result=r, checks=checked)
                break
            except Exception as e:
                import traceback

                out["reject"].append(
                    [r["op"], r["driver"]["key"], traceback.format_exc()[-350:]]
                )
                if len(out["reject"]) >= 4:
                    break
        if out["reject"] and out["status"] != "PASS":
            out["status"] = (
                "partial_exposure_anchoring"
                if out.get("partial")
                else "verification_reject"
            )
        if small and out["status"] != "PASS":
            for p in dd:
                k = next(
                    (
                        k
                        for k in trace(p["key"], dep)
                        if k in ts
                        and num(grid.get(k))
                        and any(t.subtype == "RANGE" for t in ts[k])
                    ),
                    None,
                )
                if k:
                    r = dict(
                        driver=p,
                        points=[p["original"], *p["options"][:3]],
                        bad={k: "=(" + F[k][1:] + ")+1"},
                        op="CONTROL_ONLY",
                    )
                    r["vectors"] = [{p["key"]: x} for x in r["points"]]
                    out["control_checks"] = verify(
                        c, clean, w, boxes, F, r, pids, control=True
                    )
                    out["control"] = r
                    break
            assert "control" in out
    return out
