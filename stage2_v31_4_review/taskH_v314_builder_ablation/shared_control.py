"""Post-emission only. Never replace the original draw or edit its fault."""

from run_builder_ablation import *


def metadata(g, k, op, fault):
    c = cell(g.w, k)
    groups = []
    for dy, dx in [(0, 1), (1, 0)]:
        row = [k]
        for sign in (-1, 1):
            a = c
            while True:
                a = c.parent._cells.get((a.row + sign * dy, a.column + sign * dx))
                if not a or not same(c, a):
                    break
                row.insert(0 if sign < 0 else len(row), key(a))
        groups.append(row)
    scope = max(groups, key=len)
    ds = g.downstream(k)
    # Preserve even a wrong reference outside H's original dependency closure.
    extra = [
        x
        for t in Tokenizer(fault).items
        if t.subtype == "RANGE"
        for x in g.resolve(c.parent.title, t.value)
    ]
    probes = []
    for x in g.closure([k]):
        a = cell(g.w, x)
        v = a.value
        if (
            not num(v)
            or abs(v) < 10
            or 1900 <= v <= 2100
            or "%" in a.number_format
            or any(
                a.coordinate in dv for dv in a.parent.data_validations.dataValidation
            )
        ):
            continue
        probes.extend([{x: v - 1}, {x: v + 1}])
        if len(probes) == 4:
            break
    if len(probes) != 4:
        raise ValueError("two drivers unavailable")
    return dict(
        target=k,
        scope=scope,
        downstream=ds,
        closure=g.closure(scope + ds + extra),
        probes=probes,
        kind="sum" if c.value.upper().startswith("=SUM(") else "arithmetic",
        tier="easy_tier",
        operator={
            "range_truncation": "sum_range_truncation",
            "neighbor": "wrong_period_or_neighbor_ref",
        }.get(op, op),
        fault=fault,
    )


def control(folder, r):
    info = dict(
        attempted=bool(r.get("files")),
        rebuild_called=False,
        lo=[],
        lo_runs=0,
        seconds=0,
    )
    if not info["attempted"]:
        return dict(info, stage="no_emit")
    if r["method"] == CFG["methods"][3]:
        return dict(
            info,
            stage="reused_primary",
            files={s: d for s, d in r["files"].items() if s.startswith("A")},
        )
    start = time.monotonic()
    e = Engine()
    try:
        info["stage"] = "prepare"
        h, u = [(folder / (s + ".xlsx")).read_bytes() for s in "HU"]
        assert digest(h) == r["files"]["H"] and digest(u) == r["files"]["U"]
        g = Graph(read(h))
        a = r["attempts"][-1]
        k = a["target"]
        m = metadata(g, k, a["operator"], cell(read(u), k).value)
        info.update(stage="reference", probes=m["probes"])
        ref = e.run([h] + [patch(h, p) for p in m["probes"]])
        bad = e.run([u, patch(u, m["probes"][0])])
        m["witness"] = [[v[k], ref[i][k]] for i, v in enumerate(bad)]
        info.update(stage="rebuild", rebuild_called=True)
        checks, (_, states) = rebuild(g, m, ref, e)
        dest = folder / "shared"
        dest.mkdir(exist_ok=True)
        for s, (blob, _) in states.items():
            (dest / ("A" + s + ".xlsx")).write_bytes(blob)
        info.update(
            stage="emitted",
            checks=checks,
            files={"A" + s: digest(z[0]) for s, z in states.items()},
        )
    except Exception as ex:
        info["reject"] = repr(ex)[:300]
    info.update(lo=e.log, lo_runs=len(e.log), seconds=time.monotonic() - start)
    return info


def main(out):
    b = json.loads((out / "build.json").read_text())
    assert b["config"] == CFG
    for r in b["rows"]:
        folder = out / "private" / r["folder"]
        cached = folder / "control.json"
        if not cached.exists():
            save(cached, control(folder, r))
        info = json.loads(cached.read_text())
        r["shared_astar_control"] = info
        save(folder / "record.json", r)
        print(folder.name, info["stage"], info.get("reject", ""), flush=True)
    check_library()
    save(out / "build.json", b)


if __name__ == "__main__":
    main(Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT)
