"""Read-only development builder compatibility check. No live runner or provider."""

import shutil, tempfile
from pathlib import Path
from collections import Counter
from v31_preflight import scan
from v31_grade_and_stats import (
    Engine,
    ROOT,
    load,
    sha,
    pairs,
    read,
    cell,
    plan,
    probe_run,
    exact,
    passes,
    dump,
    require,
)


def check():
    base = ROOT.parent / "v31_unknown_builder_upgraded"
    engine = Engine()
    results = []
    screen = Counter()
    for family in ["dev_01", "dev_02", "dev_03", "dev_04"]:
        for source in ["B", "Astar"]:
            key = base / "private" / family / source / "key.json"
            m = load(key)
            files = m["files"]
            pairs(files)
            for arm, f in files.items():
                src = base / f["folder"]
                require(
                    sha(src / "input.xlsx") == f["input_hash"]
                    and sha(src / "prompt.txt") == f["prompt_hash"],
                    "file drift",
                )
                with tempfile.TemporaryDirectory(dir=ROOT) as tmp:
                    work = Path(tmp)
                    shutil.copyfile(src / "input.xlsx", work / "workbook.xlsx")
                    shutil.copyfile(src / "prompt.txt", work / "prompt.txt")
                    try:
                        scan(work)
                    except ValueError as exc:
                        screen[str(exc)] += 1
                    else:
                        screen["passed"] += 1
                if arm in "UH":
                    require(
                        m["target"].split("!")[-1]
                        not in (src / "prompt.txt").read_text(),
                        "target in blind prompt",
                    )
            data = (base / files["H"]["folder"] / "input.xlsx").read_bytes()
            w = read(data)
            plans = plan(m, w, cell(w, m["target"]))
            counts = []
            for probes in plans:
                baseline, evidence = probe_run(engine, data, data, probes, m)
                require(
                    all(exact(baseline[t], v) for t, v in m["reference"][0].items()),
                    "baseline mismatch",
                )
                require(passes(evidence, exact) == [True] * 4, "probe mismatch")
                counts.append(len(evidence))
            results.append(
                dict(
                    family=family,
                    source=source,
                    key_hash=sha(key),
                    paired=True,
                    blind=True,
                    h_exact_counts=counts,
                )
            )
            print(family, source, counts, flush=True)
    dump(
        ROOT / "blind_dev_compat.json",
        dict(
            real_model_calls=0,
            groups=results,
            built_in_screen=screen,
            lo_calls=len(engine.log),
        ),
    )


if __name__ == "__main__":
    check()
