"""Stratified source-level draws. Never read a solved row or holdout result when screening."""

from random import Random
from copy import deepcopy
from collections import Counter
from .config import (
    check,
    ROOT,
    OLD,
    SEED,
    MAX_TRIES,
    TRIALS,
    CERTAIN,
    REVERSE,
    STRATEGIES,
    GO,
    NO,
    HOLD,
    THEMES,
    GROUPED,
    read,
    write,
    fp,
    SRC,
    digest,
)
from .programs import run
from selective_five.office import readback, delta
from selective_five.audit import dual

# Only sampling *inputs*. Preserve each source object's band, unit, fixed targets,
# quantities and the existing nonzero adjustment location.
RANGES = {
    "hotel": {2: (75, 136), 4: (58, 94), 6: (12, 42)},
    "procurement": {2: (65, 99), 3: (73, 99), 4: (51, 103), 6: (6, 20)},
    "inventory": {2: (10, 52), 4: (1, 13), 6: (9, 31)},
    "logistics": {2: (29, 114), 4: (12, 27), 6: (15, 68)},
    "finance": {2: (92, 134), 4: (47, 72), 6: (7, 28)},
}


def draw(template, g, rng):
    a = deepcopy(template)
    t = a["theme"]
    x = a["claims"][0][1]
    active = [r for r in a["rows"] if r[1] != "已结"]
    for r in active:
        for j, limits in RANGES[t].items():
            if j != 6 or r[0] == x:
                r[j] = rng.randint(*limits)
    if g == 1 and t in REVERSE:
        for c in a["claims"]:
            c[3] = "驳回"
    if g in (1, 2) and rng.randrange(2):
        a["claims"].reverse()
    b = deepcopy(a)
    if g in (1, 2):
        c = min(b["claims"], key=lambda c: c[2])
        if g == 1:
            c[3] = "核定" if c[3] == "驳回" else "驳回"
        else:
            c[2] = max(k[2] for k in b["claims"])
    else:
        obj = rng.choice(
            [r for r in b["rows"] if r[1] != "已结" and (r[0] == x) == (g == 3)]
        )
        j = rng.choice([k for k in RANGES[t] if k != 6])
        obj[j] = rng.randint(*RANGES[t][j])
    return a, b


def screen(a, b, g):
    if len(delta(a, b)) != 1:
        return "no_mutation"
    t = a["theme"]
    x = a["claims"][0][1]
    ref = []
    for d, tag, count in [
        (a, "base", int(g == 4)),
        (b, "perturbed", 0 if g == 1 else 2 if g == 4 else 1),
    ]:
        y = run(d, "reference")
        ref.append(y)
        states = Counter(r[0] for r in y["rows"].values())
        if states[HOLD] != count:
            return tag + "_hold_count"
        if states[GO] < 2 or states[NO] == 0:
            return tag + "_no_stable_executor_or_rejection"
        if count and y["rows"][x][0] != HOLD:
            return tag + "_not_subject"
    if g == 1:
        if ref[0] != ref[1]:
            return "priority_invariance"
        if t in REVERSE and run(b, "prefer_grant") == ref[1]:
            return "direction_immaterial"
    if g == 3 and ref[0]["rows"][x][0] != (GO if t in CERTAIN else NO):
        return "wrong_base_stratum"
    if g == 4:
        if (
            len([k for k in ref[0]["rows"] if ref[0]["rows"][k] != ref[1]["rows"][k]])
            != 1
        ):
            return "scope_drift"
        if all(run(d, "no_rank") == r for d, r in zip((a, b), ref)):
            return "rank_immaterial"
        if t in GROUPED and all(
            run(d, "individual_rank") == r for d, r in zip((a, b), ref)
        ):
            return "individual_matches"
    return "accept"


def generate():
    reg = read(ROOT / "registration.json")
    check(all(digest(SRC / f) == s for f, s in reg["source"].items()), "selection lock")
    trace = {}
    for index, (t, g) in enumerate(TRIALS):
        tag = t + "_" + str(g)
        template = readback(OLD / "cases" / tag / "base/public")
        seed = SEED + 1009 * (1 + index)
        rng = Random(seed)
        reasons = Counter()
        history = []
        for n in range(MAX_TRIES):
            a, b = draw(template, g, rng)
            choice = screen(a, b, g)
            history.append([fp([a, b]), choice])
            reasons[choice] += 1
            if choice == "accept":
                for d in (a, b):
                    truth = dual(d)
                    check(
                        run(d, "reference") == {k: truth[k] for k in ["rows", "total"]},
                        tag,
                    )
                trace[tag] = dict(
                    seed=seed,
                    template=fp(template),
                    first_accepted=n + 1,
                    counts=dict(reasons),
                    sequence=history,
                    candidates=[a, b],
                    ledger_differences=delta(template, a),
                    single_change=delta(a, b),
                )
                break
        else:
            raise RuntimeError((tag, reasons))
        print(tag, n + 1, choice, flush=True)
    write(ROOT / "candidates.json", dict(design=reg, ranges=RANGES, search=trace))


if __name__ == "__main__":
    generate()
