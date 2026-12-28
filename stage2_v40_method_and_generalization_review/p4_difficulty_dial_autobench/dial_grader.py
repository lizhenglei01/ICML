from engine import *


def compare(reference, submitted, targets):
    t = set(targets)
    results = []
    for (a, e), (b, f) in zip(reference, submitted, strict=True):
        assert not e
        changed = diff(a, b)
        results.append(
            dict(targets=len(changed & t), collateral=len(changed - t), errors=len(f))
        )
    return dict(passed=all(not any(z.values()) for z in results), scenarios=results)


def recalculate(books, drivers, force=True):
    batch = []
    idx = {}
    for key, b in books.items():
        idx[key] = len(batch)
        batch.extend([patch(b), patch(b, drivers)])
    results = calc(batch, force)
    return {k: results[i : i + 2] for k, i in idx.items()}


def grade(gold, submitted, targets, drivers):
    runs = recalculate({"ref": gold, "out": submitted}, drivers)
    return compare(runs["ref"], runs["out"], targets)


def grade_frozen(family, level, output_path):
    import json
    from dial_generator import LEVELS, MATCHED

    folder = R / "private" / family
    if folder.parent.resolve() != (R / "private").resolve():
        raise ValueError(family)
    meta = json.loads((folder / "key.json").read_text())
    if level in MATCHED:
        meta = json.loads((folder / "controls.json").read_text())
        targets = [tuple(meta["edits"][j][0]) for j in (0, 1 + MATCHED.index(level))]
    else:
        targets = [tuple(k) for k, _ in meta["edits"][: LEVELS.index(level)]]
    drivers = {tuple(k): x for k, x in meta["drivers"]}
    return grade(
        (folder / "gold_nocache_asset").read_bytes(),
        Path(output_path).read_bytes(),
        targets,
        drivers,
    )


if __name__ == "__main__":
    import sys, json

    print(json.dumps(grade_frozen(*sys.argv[1:])))
