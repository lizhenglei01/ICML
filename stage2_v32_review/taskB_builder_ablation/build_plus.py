import sys, locklo, shutil
from pathlib import Path

ROOT32 = Path(__file__).resolve().parent
HIST = ROOT32.parents[1] / "v31_3_taskH_builder_ablation"
sys.path.insert(0, str(HIST))
from shared_control import *
import engine

engine.cold = locklo.locked(engine.cold)
Engine.__init__ = locklo.locked(Engine.__init__)


def now():
    return time.monotonic() - locklo.wait


def main():
    old = json.loads((HIST / "build.json").read_text())["rows"]
    cache = {
        x["files"]["U"]: (HIST / "private" / x["folder"], x["shared_astar_control"])
        for x in old
        if x["method"][:2] == "M2"
    }
    rows = []
    for book, sha in CFG["dev_sha256"].items():
        b = (DEV / (book + ".xlsx")).read_bytes()
        assert digest(b) == sha
        t = now()
        e = Engine()
        h = patch(b, {}, True)
        orig, base = e.run([b, h], True)
        dt = now() - t
        drift = {k for k in base.keys() | orig.keys() if base.get(k) != orig.get(k)}
        for seed in CFG["seeds"]:
            start = now()
            g = Graph(read(b))
            s = {}
            pool = static(g, base, drift, random.Random(seed), s)[:8]
            first = next(
                x
                for x in old
                if x["method"][:2] == "M2" and x["book"] == book and x["seed"] == seed
            )
            assert first["files"]["U"] == digest(
                patch(h, {pool[0]["target"]: pool[0]["fault"]})
            )
            common = now() - start
            for method in ["M2+", "M2++"]:
                t = now()
                folder = ROOT32 / "private" / f"{book}_{seed}_{method}"
                folder.mkdir(exist_ok=True, parents=True)
                r = dict(
                    book=book,
                    method=method,
                    seed=seed,
                    folder=folder.name,
                    attempts=[],
                    sequence=[m["target"] for m in pool],
                    lo_runs=2,
                    lo=e.log,
                    physical_lo=2 if seed == 731 and method == "M2+" else 0,
                    **s,
                )
                if method == "M2++":
                    pre = audit(read(h))["h_preexisting_violations"]
                for m in pool:
                    k = m["target"]
                    a = dict(target=k, operator=m["operator"])
                    r["attempts"].append(a)
                    if k not in m["scope"][1:-1]:
                        a["reject"] = "endpoint"
                        continue
                    u = patch(h, {k: m["fault"]})
                    if method == "M2++" and (
                        pre or audit(read(u))["h_preexisting_violations"] != [k]
                    ):
                        a["reject"] = "health_or_unique"
                        continue
                    states = dict(C=patch(h, {k: None}), K=u, U=u, H=h)
                    for tag, z in states.items():
                        (folder / (tag + ".xlsx")).write_bytes(z)
                    r["files"] = {tag: digest(z) for tag, z in states.items()}
                    break
                r["seconds"] = dt + common + now() - t
                keyU = r.get("files", {}).get("U")
                if keyU in cache:
                    source, c = cache[keyU]
                    if (source / "shared").exists():
                        shutil.copytree(
                            source / "shared", folder / "shared", dirs_exist_ok=True
                        )
                    r["reuse"] = source.name
                else:
                    wait = locklo.wait
                    c = control(folder, r)
                    c["seconds"] -= locklo.wait - wait
                    if keyU:
                        cache[keyU] = (folder, c)
                r["shared_astar_control"] = c
                rows.append(r)
                save(ROOT32 / "plus.json", rows)
                print(folder.name, r["attempts"], c["stage"], flush=True)


if __name__ == "__main__":
    main()
