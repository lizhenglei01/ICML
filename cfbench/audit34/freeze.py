"""Pre-selection definition. No historical answers or holdout pool are read."""

from .common import *
from itertools import combinations


def definition():
    result = {}
    for f in F:
        src, key, cells, paths, roots, _, _ = dep.prepare("old" + f)
        assert src == gold(f)
        z = [cells[k] for k in roots]
        assert all(
            type(v) == float and v != 0 and (abs(v) > 1 or abs(v) * 1.01 < 1) for v in z
        )
        ratios = [
            "('" + s.replace("'", "''") + "'!" + c + "/(" + repr(v) + "))"
            for (s, c), v in zip(roots, z)
        ]
        expr = "(" + cells[key][1:].lstrip("+") + ")"
        train = [
            "=IF(" + r + op + "1," + expr + ",0)" for r in ratios for op in (">", "<")
        ]
        # Disjoint mathematical templates. Anchors are constants in the original workbook.
        pairs = list(combinations(ratios, 2))
        test = ["=" + expr + "+MAX(0," + r + "-1.008)" for r in ratios] + [
            "=" + expr + "+MAX(0,0.992-" + r + ")" for r in ratios
        ]
        test += [
            "=" + expr + "+MAX(0,ABS(" + x + "-" + y + ")-0.015)" for x, y in pairs
        ]
        test += [
            "=" + expr + "+(" + ratios[0] + "-1)^2",
            "=ROUND(" + expr + ",12)+MAX(0,1.99-" + ratios[0] + "-" + ratios[1] + ")",
        ]
        eq = ["=" + expr + "+0", "=" + expr + "*1"]
        assert not set(test) & set(train)
        result[f] = dict(
            roots=roots,
            anchor=z,
            key=key,
            gold_sha=sha(src),
            train=train,
            test=test,
            equivalent=eq,
        )
    return dict(
        families=result,
        seeds=list(range(34000, 34100)),
        budget=[1, 3, 5],
        probe_cap=14,
        blind="No graph edges; sample from identical preapproved numeric inputs",
        constraints="Continuous v33 development whitelist only, sign preserved, absolute rate below one, no change to selectors/calendar, independent 1% per axis; business validity beyond these local constraints unverified",
        auto=dict(
            max_tries=100,
            review_seconds_cap=120,
            order="seed 34000+1009*(1+index); workbooks sorted; percentage formula, same sign and type, independent different-sheet constant ratio .5..1.5; hardcode within 1%; no errors, unique cell; provisional until business review",
        ),
        methods=["base", "opposite", "event", "blind"],
        selectors=["random", "coverage", "graph"],
        zero_gain="max minimum L1 distance from earlier choices, then earliest index",
        rule="abs_tol 1e-10 rel_tol 1e-8. Baseline separately. Nested common-seed 100 draws. Equal weight per family. No test-based filtering. Synthetic mutants are planted challenge cases, not representative of natural faults.",
    )


if __name__ == "__main__":
    p = O / "registration.json"
    if not p.exists():
        with p.open("x") as stream:
            json.dump(definition(), stream, indent=2)
        (O / "registration.sha256").write_text(sha(p))
    assert sha(p) == (O / "registration.sha256").read_text()
    print(sha(p))
