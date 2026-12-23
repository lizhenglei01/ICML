"""Build only. Never consume judge feedback."""

import argparse, sys, os, random, subprocess
from pathlib import Path

os.environ["MAX_CONCURRENCY"] = "1"

ROOT = Path(__file__).resolve().parent
LIB = ROOT.parent / "v31_3_frozen_dev24"
sys.path.insert(0, str(LIB))
from auto_discover import *


CFG = json.loads((ROOT / "ablation_frozen_config.json").read_text())
DEV = ROOT.parent / "v31_unknown_builder_upgraded" / "private"


def check_library():
    assert {f: digest((LIB / f).read_bytes()) for f in CFG["modules"]} == CFG["modules"]
    for f in CFG["modules"]:
        assert Path(sys.modules[f[:-3]].__file__).resolve() == (LIB / f).resolve()


check_library()


def save(p, x):
    p.write_text(json.dumps(x, ensure_ascii=False, indent=2, default=str))


def surface(c):
    s = c.parent
    for dr, dc in [(1, 0), (0, 1)]:
        if any(
            all(
                (a := s._cells.get((c.row + j * dr, c.column + j * dc)))
                and a.data_type == "f"
                for j in range(i, i + 3)
            )
            for i in [-2, -1, 0]
        ):
            return True
    return False


def mutate(c, v, rng, rule):
    options = []
    if num(v):
        options.append(("freeze_const", "=" + str(v)))
    ts = Tokenizer(c.value).items
    for t in ts:
        if t.subtype != "RANGE":
            continue
        raw = t.value
        try:
            rr = refs(c.parent.title, raw)
        except ValueError:
            continue
        if len(rr) > 1:
            a, b = raw.rsplit("!", 1)[-1].split(":")
            x, y, z, q = range_boundaries(a + ":" + b)
            t.value = (
                raw[: -len(b)]
                + get_column_letter(z - int(z > x))
                + str(q - int(x == z and q > y))
            )
            options.append(("range_truncation", "=" + "".join(u.value for u in ts)))
        elif rule:
            x, y, _, _ = range_boundaries(raw.rsplit("!", 1)[-1])
            t.value = re.sub(
                r"\$?[A-Z]+\$?\d+$",
                get_column_letter(x - 1 if x > 1 else 2) + str(y),
                raw,
            )
            options.append(("neighbor", "=" + "".join(u.value for u in ts)))
        t.value = raw
    options = [p for p in options if p[1] != c.value]
    if not options:
        raise ValueError("no applicable mutation")
    return rng.choice(options)


def static(g, base, drift, rng, r):
    pool = []
    rejects = collections.Counter()
    for k in g.nodes:
        try:
            m = g.candidate(k, base)
            c = cell(g.w, k)
            if any(
                re.search(
                    r"/\$?" + c.column_letter + r"\$?" + str(c.row) + r"\b",
                    cell(g.w, t).value,
                )
                for t in g.rev[k]
                if not cell(g.w, t).value.startswith("=IF(" + c.coordinate + "=0,")
            ):
                raise ValueError("blank denominator")
            m["closure"] = g.closure(m["scope"] + m["downstream"])
            if set(g.closure(m["scope"]) + m["downstream"]) & drift:
                raise ValueError("core drift")
            assign(g, m, base)
            pool.append(m)
        except Exception as ex:
            rejects[str(ex)] += 1
    rng.shuffle(pool)
    pool.sort(key=lambda m: (m["kind"] != "sum", len(m["closure"])))
    r.update(static_rejections=dict(rejects), unsupported=len(g.bad))
    return pool


def build_run(job):
    p, folder, idx, seed, sha = job
    t = time.monotonic()
    b = p.read_bytes()
    assert digest(b) == sha
    rng = random.Random(seed)
    e = Engine()
    r = dict(
        book=p.stem,
        method=CFG["methods"][idx],
        seed=seed,
        sha=sha,
        attempts=[],
        folder=folder.name,
    )
    if idx == 3:
        res, products = discover_and_build(
            p, {"local_development_authorized": True}, seed
        )
        folder.mkdir(parents=True, exist_ok=True)
        save(folder / "discovery.json", res)
        r.update(
            attempts=[dict(a, target=a["cell"]) for a in res["attempts"]],
            lo=res["lo"],
            lo_runs=res["lo_calls"],
            pool=res.get("static", 0),
            static_rejections=res.get("counts", {}),
            drift_count=len(res.get("drift", {})),
        )
        if products:
            r["files"] = {}
            for name, (_, states) in products.items():
                for state, (blob, _) in states.items():
                    tag = ("A" if name == "Astar" else "") + state
                    (folder / (tag + ".xlsx")).write_bytes(blob)
                    r["files"][tag] = digest(blob)
        else:
            r["reject"] = res["reject"]
        r["seconds"] = time.monotonic() - t
        save(folder / "record.json", r)
        print(folder.name, r.get("reject", "ok"), round(r["seconds"], 1), flush=True)
        return r
    try:
        w = read(b)
        h = patch(b, {}, True)
        if idx >= 2:
            orig = e.run([b], True)
            if orig[0] != orig[-1]:
                raise ValueError("unstable original")
        base = e.run([h])[0]
        if idx >= 2:
            drift = {
                k for k in base.keys() | orig[0].keys() if base.get(k) != orig[0].get(k)
            }
            r["drift_count"] = len(drift)
            g = Graph(w)
            pool = static(g, base, drift, rng, r)
        else:
            pool = []
            for c in cells(w):
                if c.data_type != "f":
                    continue
                try:
                    Tokenizer(c.value)
                except Exception:
                    continue
                v = base.get(key(c))
                if idx == 0 or (num(v) and v and label(c) and surface(c)):
                    pool.append(dict(target=key(c)))
            rng.shuffle(pool)
        r["pool"] = len(pool)
        for m in pool[: CFG["max_trials"]]:
            k = m["target"]
            a = dict(target=k)
            r["attempts"].append(a)
            try:
                if idx < 2:
                    m["operator"], m["fault"] = mutate(
                        cell(w, k), base.get(k), rng, idx
                    )
                a["operator"] = m["operator"]
                u = patch(h, {k: m["fault"]})
                states = dict(C=patch(h, {k: None}), K=u, U=u, H=h)
                folder.mkdir(parents=True, exist_ok=True)
                for s, z in states.items():
                    (folder / (s + ".xlsx")).write_bytes(z)
                r.update(files={s: digest(z) for s, z in states.items()})
                break
            except Exception as ex:
                a["reject"] = str(ex)[:200]
        if "files" not in r:
            r["reject"] = "budget exhausted" if len(pool) >= 8 else "pool exhausted"
    except Exception as ex:
        r["reject"] = repr(ex)[:220]
    r.update(seconds=time.monotonic() - t, lo_runs=len(e.log), lo=e.log)
    folder.mkdir(parents=True, exist_ok=True)
    save(folder / "record.json", r)
    print(folder.name, r.get("reject", "ok"), round(r["seconds"], 1), flush=True)
    return r


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--input-dir", type=Path, default=DEV)
    ap.add_argument("--out", type=Path)
    ap.add_argument("--jobs", type=int, default=1, choices=[1])
    ap.add_argument("--build-only", action="store_true")
    a = ap.parse_args()
    d = a.input_dir.resolve()
    dev = d == DEV.resolve()
    paths = (
        [d / f"dev_{i:02}.xlsx" for i in range(1, 5)]
        if dev
        else sorted(d.glob("*.xlsx"))
    )
    if not paths or any(p.is_symlink() or not p.is_file() for p in paths):
        raise ValueError("Expected authorized flat XLSX directory")
    out = (
        a.out or (ROOT if dev else ROOT / "runs" / time.strftime("%Y%m%d-%H%M%S"))
    ).resolve()
    # Never combine a previous run's files with an unsuccessful new draw.
    if (out / "private").exists():
        if a.out:
            raise FileExistsError("Use a fresh output directory")
        out = ROOT / "runs" / time.strftime("%Y%m%d-%H%M%S")
        if (out / "private").exists():
            raise FileExistsError(out)
    out.mkdir(parents=True, exist_ok=True)
    print("Run directory", out, flush=True)
    if out != ROOT:
        save(out / "ablation_frozen_config.json", CFG)
    hashes = lambda: {p.stem: digest(p.read_bytes()) for p in paths}
    before = hashes()
    jobs = [
        (p, out / "private" / f"{j:03}_{seed}_{idx}", idx, seed, before[p.stem])
        for seed in CFG["seeds"]
        for idx in [3, 2, 1, 0]
        for j, p in enumerate(paths)
    ]
    if dev:
        assert before == CFG["dev_sha256"]
    rows = list(map(build_run, jobs))
    check_library()
    after = hashes()
    assert before == after
    save(
        out / "build.json",
        dict(before=before, after=after, dev=dev, config=CFG, rows=rows, jobs=a.jobs),
    )
    if not a.build_only:
        for script in [
            "shared_control.py",
            "evaluate_ablation.py",
            "test_taskH_ablation.py",
        ]:
            subprocess.run([sys.executable, str(ROOT / script), str(out)], check=True)


if __name__ == "__main__":
    main()
