"""B3 is ExceLint 风格自研启发式复现（heuristic reproduction，非原版 ExceLint 工具）."""

import os
import argparse, json, sys, time, subprocess
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor
from traditional_solvers import solve, NAMES, NOTE
from prompt_scoped_rule import NAME as B4, solve_scoped
from stress import ROOT, DEV, build
import grade_v30 as grader
from engine import digest, patch, Engine


def dump(path, data):
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False))


def jobs(dataset):
    # Only the evaluation harness resolves arm routing and scoring references.
    for path in sorted((dataset / "private").glob("*/*/key.json")):
        m = json.loads(path.read_bytes())
        for arm in "UH":
            f = m["files"][arm]
            d = (dataset / f["folder"]).resolve()
            assert d.is_relative_to(dataset / "public")
            assert digest((d / "prompt.txt").read_bytes()) == f["prompt_hash"]
            f["folder"] = str(d)
            yield "main", m["family"], m["source"], arm, m, d
    if dataset == DEV:
        for d in sorted((ROOT / "fixtures").iterdir()):
            if d.is_dir():
                m = json.loads(d.with_suffix(".json").read_bytes())
                arm = next(iter(m["files"]))
                m["files"][arm]["folder"] = str(d)
                yield (
                    "real_independent" if d.name.startswith("dev") else "synthetic"
                ), d.name, ("B" if d.name.startswith("dev") else "synthetic"), arm, m, d


class SerialEngine(Engine):
    def run(self, bs, fresh=False):
        return [super(SerialEngine, self).run([b], fresh=fresh)[0] for b in bs]


def evaluate(args):
    (group, family, source, arm, m, d), out, scoped, serial = args
    e = SerialEngine() if serial else Engine()
    rows = []
    assert digest((d / "input.xlsx").read_bytes()) == m["files"][arm]["input_hash"]
    for mode, name in enumerate(NAMES + ([B4] if scoped else [])):
        if group != "main" and not mode:
            continue
        for seed in range(5 if not mode else 1):
            folder = (
                out / "outputs" / group / family / source / arm / (name + str(seed))
            )
            folder.mkdir(parents=True, exist_ok=True)
            t = time.perf_counter()
            blob = (d / "input.xlsx").read_bytes()
            edits, dec = (
                solve_scoped(blob, (d / "prompt.txt").read_text())
                if name == B4
                else solve(blob, (d / "prompt.txt").read_text(), mode, seed)
            )
            data = patch(blob, edits) if edits else blob
            (folder / "output.xlsx").write_bytes(data)
            dump(folder / "decision.json", dec)
            ms = (time.perf_counter() - t) * 1000
            r = grader.grade(folder, m, arm, e)
            if r["status"] not in ("collateral", "semantic", "pass"):
                raise RuntimeError(r)
            rows.append(
                dict(
                    group=group,
                    family=family,
                    source=source,
                    arm=arm,
                    solver=name,
                    seed=seed,
                    ms=ms,
                    folder=str(folder.relative_to(out)),
                    input_sha=digest(blob),
                    prompt_sha=digest((d / "prompt.txt").read_bytes()),
                    output_sha=digest(data),
                    decision_sha=digest((folder / "decision.json").read_bytes()),
                    grade=r,
                )
            )
    dump(folder.parent / "scores.json", dict(B3=NOTE, rows=rows, lo_log=e.log))
    print(group, family, source, arm, flush=True)
    return rows, e.log


def summary(rows):
    def rate(a, key):
        subset = [x["grade"] for x in rows if not a or x["arm"] == a]
        if subset:
            return sum(bool(x[key]) for x in subset) / len(subset)

    return dict(
        n=len(rows),
        U_localization=rate("U", "localization_pass"),
        U_workbook_repair=rate("U", "workbook_business"),
        U_delivery=rate("U", "delivery_business"),
        H_false_edit=rate("H", "changes"),
        H_delivery=rate("H", "delivery_business"),
        full_safe_delivery=rate(None, "delivery_business"),
        delivery_strict=rate(None, "delivery_strict"),
        mean_ms=sum(x["ms"] for x in rows) / len(rows),
        total_ms=sum(x["ms"] for x in rows),
    )


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--dataset", type=Path, default=DEV)
    p.add_argument("--workers", type=int, default=4)
    a = p.parse_args()
    dataset = a.dataset.resolve()
    out = ROOT if dataset == DEV else ROOT / ("eval_" + dataset.name)
    out.mkdir(exist_ok=True)
    if dataset == DEV and not (ROOT / "fixtures/lo_log.json").exists():
        build()
    manifest = {}
    scoped = dataset.name == "frozen_dev24"
    if scoped:
        manifest = json.loads((dataset / "freeze_manifest.json").read_bytes())
        for filename, h in manifest["hashes"].items():
            assert digest((dataset / filename).read_bytes()) == h
    tasks = list(jobs(dataset))
    assert tasks
    t = time.perf_counter()
    args = [(j, out, scoped, a.workers == 1) for j in tasks]
    if a.workers == 1:
        os.environ["MAX_CONCURRENCY"] = "1"
        batches = list(map(evaluate, args))
    else:
        with ProcessPoolExecutor(a.workers) as pool:
            batches = list(pool.map(evaluate, args))
    rows = sum([r for r, l in batches], [])
    groups = {}
    for g, s, n in sorted({(x["group"], x["source"], x["solver"]) for x in rows}):
        groups["/".join([g, s, n])] = summary(
            [x for x in rows if (x["group"], x["source"], x["solver"]) == (g, s, n)]
        )
    result = dict(
        B3=NOTE,
        dataset=str(dataset),
        workers=a.workers,
        roster_sha256=manifest.get("roster_sha256"),
        B4_solver_sha=(
            digest((ROOT / "prompt_scoped_rule.py").read_bytes()) if scoped else None
        ),
        grader_sha=digest(Path(grader.__file__).read_bytes()),
        solver_sha=digest((ROOT / "traditional_solvers.py").read_bytes()),
        lo=subprocess.check_output(["libreoffice", "--version"], text=True).strip(),
        wall_seconds=time.perf_counter() - t,
        summary=groups,
        rows=rows,
        lo_log=sum([l for r, l in batches], []),
    )
    dump(out / "taskG_baseline_results.json", result)


if __name__ == "__main__":
    main()
