"""Offline package construction, acceptance tests and answer grading."""

import sys, csv, subprocess, json, tempfile, io, zipfile, argparse
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor
from xml.etree import ElementTree as ET
from openpyxl.utils import quote_sheetname

U = Path(__file__).resolve().parent
sys.path.insert(0, str(U.parent / "dynamic_grader"))
from dynamic import Judge, load, dump, v, H, formula, read
from unified import pack
from probes import design
from select_cases import cases

if not __debug__:
    raise RuntimeError("Validation requires enabled assertions")
PROMPT = "Audit all formulas. Repair only incorrect formulas. If none are incorrect, leave the workbook unchanged. Preserve inputs and workbook structure. Return output.xlsx."


def source(root, m, a):
    d = root / "isolated" / a
    assert sorted(p.name for p in d.iterdir()) == ["TASK.md", "input.xlsx"]
    assert [H(d / n) for n in ["input.xlsx", "TASK.md"]] == m["sha"][a]
    return (d / "input.xlsx").read_bytes()


class Recalc(v.Twin):
    """Retry rejected UNO edits by loading separate OOXML copies for each probe."""

    def load(self, files):
        self.raw = files
        super().load(files)

    def run(self, jobs, keys):
        rows = super().run(jobs, keys)
        if any("write_rejected" in row[1] for row in rows):
            files = {
                str(i): (
                    v.sc.patch_xlsx(self.raw[name], changes, True)
                    if changes
                    else self.raw[name]
                )
                for i, (name, changes) in enumerate(jobs)
            }
            super().load(files)
            rows = super().run([(i, {}) for i in files], keys)
        return rows


def judge(root, lo):
    z = load(root / "private/plan.json")
    z["gold"] = str((root / z["gold"]).resolve())
    return Judge(lo, z)


def regression(root, m, e, j):
    out = []
    d = e["driver"]
    s, p = d.rsplit("!", 1)
    ref = quote_sheetname(s) + "!" + p
    k = sorted(j.ts)[0]
    f = j.base[k][1][1:]
    h = next((i for i in j.keys if i not in j.ts), None)
    if not h:
        h = next(i for i in j.base if i not in j.ts and i != d)
    for a, path in m["gold"].items():
        src = source(root, m, a)
        assert H(root / path) == m["gold_sha"][a]
        g = (root / path).read_bytes()

        def test(label, answer, want):
            if isinstance(answer, dict):
                answer = v.sc.patch_xlsx(g, answer, True)
            result = j.assess(src, answer, a)
            ok = result["reason"] == want and result["dynamic"] == (
                "pass" if want == "equivalent" else "fail"
            )
            out.append(
                dict(
                    case=e["source"][:5],
                    arm=a,
                    test=label,
                    expected=want,
                    ok=ok,
                    **result,
                )
            )
            if not ok:
                print(out[-1], flush=True)

        test("gold", g, "equivalent")
        if a == "H":
            test("health", {k: f"=({f})+0"}, "outside")
            continue
        i = {"U0": 0, "U2": 2}.get(a, j.baseid)
        x = e["points"][i]
        test("rewrite", {k: f"=({f})+0"}, "equivalent")
        test("if", {k: f"=IF(1=1,{f},0)"}, "equivalent")
        test("constant", {k: j.ref[i][0][k]}, "formula")
        test("wrong", {k: f"=({f})+1"}, "current")
        test("lucky", {k: f"=({f})+({ref}-({x}))"}, "private")
        if h:
            test("extra", {h: "=123457"}, "outside")
        test("input", {d: e["points"][(i + 1) % len(e["points"])]}, "outside")
        if a == "U0":
            x0, _ = read(src)
            test(
                "unrepaired",
                src,
                "private" if all(formula(x0[t]) for t in j.ts) else "formula",
            )
    return out


def assemble(tmp, root):
    e = load(tmp / "engine.json")
    hard = e["status"] == "PASS"
    arms = ["U0", "U1", "U2"] if hard else ["U1"]
    pairs = {
        a: tuple((tmp / f"{i}_{kind}.xlsx").read_bytes() for kind in ("gold", "bad"))
        for i, a in enumerate(arms)
    }
    m = pack(root, pairs, PROMPT)
    assert (
        m["sha"]["K"][0] == m["sha"]["U1"][0]
        and m["sha"]["H"][0] == m["gold_sha"]["U1"]
    )
    for a in m["sha"]:
        if a in arms + ["H"]:
            assert m["sha"][a][1] == m["sha"]["U1"][1]
        with zipfile.ZipFile(io.BytesIO(source(root, m, a))) as z:
            for n in z.namelist():
                if n.startswith("xl/worksheets/") and n.endswith(".xml"):
                    assert all(
                        not c.findtext("{*}v")
                        for c in ET.fromstring(z.read(n)).iter("{*}c")
                        if c.find("{*}f") is not None
                    )
    plan = dict(
        targets=[t[0] for t in m["target"]],
        gold=m["gold"]["U1"],
        sha=m["gold_sha"]["U1"],
        probes=[
            {} if i == int(hard) else {e["driver"]: x}
            for i, x in enumerate(e["points"])
        ]
        + e.get("peer_probes", []),
    )
    dump(root / "private/plan.json", plan)
    dump(root / "private/engine.json", e)
    with Recalc() as lo:
        j = judge(root, lo)
        if j.moving < len(j.ts):
            # A single driver often exercises only one member of a repeated block.
            extras, _ = design(lo, root / plan["gold"], plan["targets"])
            trial = dict(
                plan,
                probes=plan["probes"]
                + [x for x in extras[:2] if x not in plan["probes"]],
            )
            alt = Judge(lo, dict(trial, gold=str((root / plan["gold"]).resolve())))
            if alt.moving > j.moving and len(alt.valid) == len(trial["probes"]):
                j = alt
                plan = trial
                dump(root / "private/plan.json", plan)
        if j.moving < len(j.ts):
            # Legacy design considers only the first 30 upstream cells.
            # Give each remaining repeated formula its own responsive input.
            w = v.Book(root / plan["gold"])
            missed = [
                k
                for k in sorted(j.ts)
                if all(j.ref[i][0][k] == j.ref[j.baseid][0][k] for i in j.valid)
            ]
            extra = []
            for scale in (0.94, 1.07):
                edits = {}
                for k in missed:
                    for d in w.upstream([k]):
                        b = w.bound(d)
                        y = w.inputs[d] * scale
                        y = round(y) if b.discrete else y
                        if b.credible(y) and y != w.inputs[d]:
                            edits[d] = y
                            break
                if edits and edits not in plan["probes"] + extra:
                    extra.append(edits)
            if extra:
                trial = dict(plan, probes=plan["probes"] + extra)
                alt = Judge(lo, dict(trial, gold=str((root / plan["gold"]).resolve())))
                if alt.moving > j.moving and len(alt.valid) == len(trial["probes"]):
                    j, plan = alt, trial
                    dump(root / "private/plan.json", plan)
        print(e["source"][:5], len(j.ts), j.moving, j.valid, flush=True)
        assert len(j.valid) == len(plan["probes"]) and j.moving
        tests = regression(root, m, e, j)
    dump(root / "private/tests.json", tests)
    assert all(z["ok"] for z in tests)
    return dict(
        case=e["source"][:5],
        sha256=e["source"],
        states=len(m["sha"]),
        U0="yes" if hard else "N/A",
        U2="yes" if hard else "N/A",
        engine=e["status"],
        op=e["op"],
        driver=e["driver"],
        targets=len(j.ts),
        moving=j.moving,
        network=len(j.keys),
        points=len(j.valid),
        tests=len(tests),
        new_calls=0,
    )


def build(path, out):
    if out.exists():
        raise FileExistsError(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=out.parent) as d:
        tmp = Path(d)
        subprocess.run(
            [sys.executable, "-B", str(U / "construct.py"), str(path), str(tmp)],
            check=True,
        )
        assert load(tmp / "engine.json")["source"] == H(path)
        r = assemble(tmp, tmp / "package")
        (tmp / "package").rename(out)
        return r


def run(args):
    t, p, n, out = args
    z = build(p, out / t)
    assert z["states"] == n
    return z


def save(path, rows):
    with path.open("w", newline="") as f:
        w = csv.DictWriter(
            f, fieldnames=list(dict.fromkeys(k for r in rows for k in r))
        )
        w.writeheader()
        w.writerows(rows)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    sub = parser.add_subparsers(required=True, dest="command")
    b = sub.add_parser("build")
    b.add_argument("input", type=Path)
    b.add_argument("out", type=Path)
    g = sub.add_parser("grade")
    g.add_argument("root", type=Path)
    g.add_argument("arm")
    g.add_argument("answer", type=Path)
    c = sub.add_parser("validate")
    c.add_argument("out", type=Path)
    c.add_argument("--jobs", type=int, default=3)
    args = parser.parse_args()
    if args.command == "build":
        print(json.dumps(build(args.input, args.out)))
    elif args.command == "grade":
        src = source(args.root, load(args.root / "manifest.json"), args.arm)
        with Recalc() as lo:
            print(
                json.dumps(
                    judge(args.root, lo).assess(src, args.answer.read_bytes(), args.arm)
                )
            )
    else:
        with ProcessPoolExecutor(args.jobs) as pool:
            ledger = list(pool.map(run, [(t, p, n, args.out) for t, p, n in cases()]))
        save(args.out / "ledger.csv", ledger)
        save(
            args.out / "tests.csv",
            [
                z
                for r in ledger
                for z in load(args.out / r["case"] / "private/tests.json")
            ],
        )
