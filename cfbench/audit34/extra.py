from .search import *


def checkpoint():
    a = read(O / "plan.json")
    ph = sha(O / "plan.json")
    # Simulated process restart after one reservation in every wave, bound to plan hash.
    with tempfile.TemporaryDirectory() as td:
        d = P(td)
        trace = []
        for wave in a["dry_batches"]:
            assert len(wave) <= 9 and len(
                {a["slots"][i - 1]["family"] for i in wave}
            ) == len(wave)
            for i in wave:
                job = a["slots"][i - 1]
                p = d / job["key"]
                with p.open("x") as h:
                    json.dump([ph, i, "simulated-reservation"], h)
                    h.flush()
                    os.fsync(h.fileno())
                try:
                    p.open("x")
                except FileExistsError:
                    pass
                else:
                    raise AssertionError("replay accepted")
            replay = [read(p)[1] for p in d.iterdir()]
            assert set(replay) == set(trace + wave)
            trace += wave
        assert sorted(trace) == list(range(1, 190))
    return dict(plan=ph, sequence=trace, replays_blocked=len(trace), formal=False)


def diagnostic(f):
    st = read(O / (f + ".search.json"))
    u = spec()["families"][f]
    _, key, cells, paths, roots, _, _ = dep.prepare("old" + f)
    assert u["key"] == list(key)
    active = []
    for k in set(sum([paths[x] for x in roots], [])):
        if re.search(r"\b(CHOOSE|IF|MIN|MAX|IFS)\(", str(cells[k]), re.I):
            m = re.match(r"=\+?CHOOSE\((\$?\w+\$?\d+),", cells[k], re.I)
            sw = (k[0], m[1].replace("$", "")) if m else None
            active.append([k, cells[k], sw, sw not in roots if sw else None])
    # Branch trace. Conditional masks are defined only from locked TRAIN formulas.
    profiles = {}
    for name, z in st["strategies"].items():
        switches = []
        for j in z["idx"]:
            v = st["vectors"][j]
            assert len(v) == len(roots) and all(x in {-1, 0, 1} for x in v)
            changed = [2 * i + int(x < 0) for i, x in enumerate(v) if x]
            hits = [
                i
                for i, r in enumerate(st["train"])
                if not same(r["values"][j][0], st["ref"]["values"][j][0])
            ]
            assert set(hits) <= set(changed)
            switches.append(dict(index=j, changed=changed, observed=hits))
        profiles[name] = switches
    a = read(O / (f + ".test.json"))
    b = read(O / (f + ".baseline.json"))
    for row in a["rows"]:
        if row["group"] == "real":
            assert same(b["outputs"][row["sha"]]["values"][0][0], row["values"][0][0])
    assert all(same(st["ref"]["values"][0][0], r["values"][0][0]) for r in st["train"])
    # Isolate per-generator CPU latency and graph preprocessing from actual calibration wall.
    t = time.monotonic()
    blind(len(roots), 34000)
    blind_sec = time.monotonic() - t
    t = time.monotonic()
    s, p, e = pools(f)
    total = time.monotonic() - t
    assert all(
        [list(v) for v in s[m]] == [st["vectors"][j] for j in z["idx"]]
        for m, z in st["strategies"].items()
    )
    return dict(
        natural_branches=sorted(active),
        trace=profiles,
        blind_generation_only=blind_sec,
        shared_generation_repeat=total,
    )


if __name__ == "__main__":
    dump(
        O / "diagnostics.json",
        dict(restart=checkpoint(), branches={f: diagnostic(f) for f in F}),
    )
    print("restart and independent target values checked")
