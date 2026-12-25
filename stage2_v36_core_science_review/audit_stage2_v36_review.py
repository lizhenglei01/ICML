"""Offline audit of the public projection. No workbook or network access."""

import csv
import hashlib
import json
import re
from collections import Counter
from fractions import Fraction as F
from itertools import product
from math import comb, isclose
from pathlib import Path
from statistics import mean

ROOT = Path(__file__).resolve().parent
if not __debug__:
    raise RuntimeError("Run without optimization")
manifest = ROOT / "MANIFEST_SHA256.json"
files = json.loads(manifest.read_text(encoding="utf8"))["files"]
bad = re.compile(
    r"priva[t]e|organi[z]er_(?:only|sealed|priva[t]e)|answer_key_seale[d]|"
    r"ai_a[_]52|(?:wave1|c14)_b[_]ai|aia52_(?:c14|wave1)_reconcile[d]|aia52_full_audit_seale[d]|"
    r"enr[o]n|eus[e]s|recovere[d]/|(?:https?|ftp)[:]/|www[.]|"
    r"[\w.+-]+[@][\w.-]+|\b[\w-]+[.](?:com|net|org|io|cn|edu|dev|ai|co|gov)\b|"
    r"(?<![\w.])/(?:home|mnt|media|root|opt|tmp|usr|var|etc|Users|data|srv|run)/|"
    r"\b[A-Z]:[\\/]|sk[-][\w-]{12,}|gh[pousr]_[\w]{20,}|AKIA[A-Z0-9]{16}|"
    r"bearer\s+[\w.-]+|(?:api[_-]?key|secret|password|token)[\"' ]*[:=]\s*[\"']?[\w-]{5,}",
    re.I,
)
seen = {}
for path in ROOT.rglob("*"):
    rel = path.relative_to(ROOT).as_posix()
    assert not path.is_symlink() and not bad.search(rel), rel
    if path.is_dir():
        continue
    data = path.read_bytes()
    assert path.suffix in {".json", ".csv", ".py", ".md"} and b"\0" not in data, rel
    text = data.decode("utf8")
    if path.suffix == ".json":
        obj = json.loads(text)
        text = json.dumps(obj, ensure_ascii=False)
        for key, value in dict(
            model_calls=0,
            public_release="hold",
            external_model_input="hold",
            human_audit_status="pending",
            approved=False,
        ).items():
            assert obj.get(key, value) == value, (rel, key)
    if path.suffix == ".py":
        compile(text, rel, "exec")
    hit = bad.search(text)
    assert not hit, (rel, hit.group())
    if path != manifest:
        seen[rel] = {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}
assert seen == files


def file(i, pattern):
    (path,) = ROOT.glob(f"{i:02}_*/{pattern}")
    return path


def rows(i, pattern="*.csv"):
    with file(i, pattern).open(encoding="utf8", newline="") as stream:
        return list(csv.DictReader(stream))


def read(i, pattern="*.json"):
    return json.loads(file(i, pattern).read_text(encoding="utf8"))


def groups(table, key):
    return {x: [r for r in table if r[key] == x] for x in {r[key] for r in table}}


def exact(values):
    # Convolve sign choices, retaining multiplicity for zero and tied effects.
    dist = Counter({0: 1})
    for x in values:
        nxt = Counter()
        for s, n in dist.items():
            nxt[s + x] += n
            nxt[s - x] += n
        dist = nxt
    return F(
        sum(n for s, n in dist.items() if abs(s) >= abs(sum(values))), 2 ** len(values)
    )


def rate(table, score, arm=None):
    return mean(F(r[score]) for r in table if not arm or r["arm"] == arm)


def diff(table, score):
    return rate(table, score, "K") - rate(table, score, "U")


def check_openai():
    table = rows(9)
    assert len(table) == len(groups(table, "id")) == 264
    assert len(rows(1)) == 112 and sum(r["New_K4"] == "True" for r in rows(1)) == 87
    for score, totals in [("Strict", [130, 87]), ("FloatTol", [130, 96])]:
        data = read(9)[score]["full"]
        for batch, size, total in zip(["old8", "new5"], [152, 112], totals):
            sub = groups(table, "batch")[batch]
            assert len(sub) == size and sum(int(r[score]) for r in sub) == total
        assert data["counts"]["total"] == sum(totals)
        for key, size, p in [("family", 13, F(5, 64)), ("task", 33, F(49, 1024))]:
            effects = [diff(sub, score) for sub in groups(table, key).values()]
            ref = data["weights"][key]["level"]["metrics"]["K-U"]
            assert len(effects) == size and exact(effects) == p == ref["p"]
            assert isclose(mean(effects), ref["estimate"])
            if key == "family":
                assert round(float(mean(effects) * 100), 2) == 12.18
    flips = [r for r in table if r["Strict"] != r["FloatTol"]]
    assert len(flips) == 9 and all(
        r["family"] == "B7_016" and r["layout"] == "B" for r in flips
    )
    return table


def check_pairs(openai):
    table = rows(2)
    lookup = {r["id"]: r for r in openai if r["batch"] == "old8"}
    assert len(table) == len(groups(table, "id")) == 152
    for r in table:
        r["O"] = int(lookup[r["id"]]["Strict"])
        r["G"] = int(r["infra"] == "False" and r["New_K4"] == "True")
        assert r["O"] == (r["openai_New_K4"] == "True")
    joint = [r for r in table if r["infra"] == "False"]
    clean = [r for r in joint if r["risk"] == "False"]
    for sub, expected in [
        (table, (152, 141, 130)),
        (joint, (146, 141, 124)),
        (clean, (139, 138, 121)),
    ]:
        assert (
            len(sub),
            sum(r["G"] for r in sub),
            sum(r["O"] for r in sub),
        ) == expected
    assert [round(float(rate(joint, k) * 100), 2) for k in "GO"] == [96.58, 84.93]
    families = groups(joint, "family").values()
    assert [
        round(float(mean(rate(f, k) for f in families) * 100), 2) for k in "GO"
    ] == [96.35, 84.22]
    assert len(families) == 8 and exact(
        [rate(f, "G") - rate(f, "O") for f in families]
    ) == F(1, 64)
    ref = read(19)["paired"]["joint146"]["Strict"]
    for arm, net in zip("CKUH", [2, 4, 9, 2]):
        assert (
            sum(r["G"] - r["O"] for r in joint if r["arm"] == arm)
            == net
            == ref[arm]["net"]
        )
    assert round(100 * 15 / 17, 2) == 88.24
    cells = Counter((r["G"], r["O"]) for r in joint)
    assert [cells[x] for x in product([1, 0], repeat=2)] == [123, 18, 1, 4]
    for i in [12, 19]:
        evidence = rows(i)
        counts = Counter(r["mechanism"] for r in evidence)
        assert len(evidence) == len({r["lock_sha256"] for r in evidence}) == 416
        assert len(counts) == 9 and counts == Counter(read(12)["mechanism_counts"])
        assert all(int(r["strict"]) == (r["mechanism"] == "pass") for r in evidence)
        assert {(r["lock_sha256"], int(r["strict"])) for r in evidence} == (
            {(r["lock_sha256"], r["G"]) for r in table}
            | {(r["lock_sha256"], int(r["Strict"])) for r in openai}
        )
    bounds = read(15, "l_recheck*")["simulated_only"]["Strict"]["original8"]["sharp"]
    gaps = {"overall": [], "K-U": []}
    missing = [r for r in table if r["infra"] == "True"]
    assert len(missing) == 6
    for bits in product([0, 1], repeat=6):
        for r, bit in zip(missing, bits):
            r["G"] = bit
        for key, fn in [("overall", rate), ("K-U", diff)]:
            gaps[key].append(
                100
                * mean(
                    fn(f, "G") - fn(f, "O") for f in groups(table, "family").values()
                )
            )
    for key, expected in zip(gaps, [[6.51, 11.20], [-16.67, -7.29]]):
        limits = [float(fn(gaps[key])) for fn in (min, max)]
        assert [round(x, 2) for x in limits] == expected
        assert all(
            isclose(x, y)
            for x, y in zip(limits, bounds[key]["family_equal"]["delta_pp"])
        )
    parity = read(15, "cross*")
    assert len(parity["comparisons"]) == parity["checks"] == 3430
    assert all(
        abs(a - b) <= 1e-12 and a - b == d for _, _, a, b, d in parity["comparisons"]
    )


def check_delivery():
    crop = [r for r in rows(7, "g3*csv") if r["layout"] == "B_crop"]
    assert len(crop) == 39 and Counter(r[r["arm"] + "_detail"] for r in crop) == dict(
        [
            ("pass", 32),
            ("silent_empty", 3),
            ("healthy_changed", 1),
            ("preserve", 2),
            ("no_writeback", 1),
        ]
    )
    changed = [r for r in crop if r["arm"] in "KU" and r["changed"] == "1"]
    assert len(changed) == 21 and all(r[r["arm"]] == "1" for r in changed)
    assert (
        sum(int(r[k]) for r in rows(3, "three_layout_comparison.csv") if r["layout"] == "B_crop" for k in "KUH") == 32
    )
    long_crop = rows(3, "bcrop39_slots.csv")
    assert len(long_crop) == len({r["id"] for r in long_crop}) == 39
    assert sum(r["New_K4"] == "True" for r in long_crop) == 32
    assert long_crop == [
        {k: "" if v is None else str(v) for k, v in row.items()}
        for row in read(3)["slots"] if row["layout"] == "B_crop"
    ]
    ledger = read(13, "global*")["main"]
    locked = [r for r in ledger if r["state"] == "locked"]
    assert (
        len(ledger) == 528
        and len(locked) == len({r["lock_sha256"] for r in locked}) == 430
    )
    assert Counter(r["outcome"] for r in ledger) == dict(
        zip(["pass", "readable_failed", "infra", "never_dispatched"], [366, 52, 12, 98])
    )
    assert (
        sum(r["scoreable"] for r in locked) == 418
        and sum(r["quota"] for r in locked) == 12
    )
    resume = read(13, "t9f*json")
    ids = resume["ids"]
    assert not resume["auto_dispatch"] and not resume["approved_for_auto_run"]
    assert len(ids) == len(set(ids)) == 98
    assert (
        hashlib.sha256(("\n".join(ids) + "\n").encode()).hexdigest()
        == resume["ids_sha256"]
    )
    f = rows(13)
    assert sorted(r["id"] for r in f if r["state"] == "never_dispatched") == ids
    done = {r["id"] for r in rows(6, "*slots.csv")}
    assert (
        len(done) == 14
        and not done.intersection(ids)
        and done.union(ids) == {r["id"] for r in rows(1)}
    )
    assert Counter(r["outcome"] for r in f) == {
        "pass": 8,
        "infra": 6,
        "never_dispatched": 98,
    }
    for arm, expected in [("C", 64), ("H", 46)]:
        keys = {
            (r["input_sha256"], r["prompt_sha256"] if arm == "C" else "")
            for r in locked
            if r["provider"].lower() == "openai" and r["id"].endswith("_" + arm)
        }
        assert len(keys) == expected == read(18)["unique"]["O13"][arm]["all"]
    assets = read(18)["assets"]
    assert (
        len(assets),
        sum(r["tested"] for r in assets),
        sum(r["author11"] for r in assets),
    ) == (15, 13, 11)
    assert [r["family"] for r in assets if r["synthetic_demo"]] == ["B10_033"]
    lofo = [r for r in rows(18) if r["section"] == "LOFO" and r["drop"]]
    assert len(lofo) == 152 and all(
        isclose(float(F(r["fraction"]) * 100), float(r["pp"]), abs_tol=1e-10)
        for r in lofo
    )


def check_grading():
    grades = rows(7, "g1*csv") + rows(14)
    ref = read(14)["groups"]["All"]["total"]
    assert len(grades) == len({r["lock"] for r in grades}) == ref["locks"] == 469
    assert sum(r["readable"] == "True" for r in grades) == ref["readable"] == 458
    for key, count in zip(
        ["ValueOnly", "StaticStrict", "New_K4", "New_K6", "DomainSafe"],
        [413, 401, 401, 401, 401],
    ):
        assert sum(r[key] == "True" for r in grades) == ref["passes"][key] == count
    assert all(
        r["StaticStrict"] == r["New_K4"] == r["New_K6"] == r["DomainSafe"]
        for r in grades
    )
    flips = [r for r in grades if r["tol_pass"] != r["New_K4"]]
    assert len(flips) == 9 and all(
        r.get("family") == "B7_016" and int(r["tail_count"]) > 0 for r in flips
    )
    cases = read(10, "p1*json")["cases"]
    paired = [
        r for r in rows(10) if r["left"] == "DomainSafe" and r["right"] == "Random"
    ]
    assert [int(r["K"]) for r in paired] == [4, 6, 12, 24]
    for r, expected in zip(paired, [(80, 71), (81, 73), (83, 79), (84, 82)]):
        sub = [
            c
            for c in cases
            if c["left"] == r["left"]
            and c["right"] == r["right"]
            and c["K"] == int(r["K"])
        ]
        assert len(sub) == 98 and tuple(
            sum(c[k] for c in sub) for k in "LR"
        ) == expected == (int(r["L"]), int(r["R"]))
        assert exact([c["L"] - c["R"] for c in sub]) == float(r["p"])


def check_semantics():
    table = rows(11)
    assert (
        len(table) == 66
        and len({(r["input_sha256"], r["prompt_sha256"]) for r in table}) == 64
    )
    for layout, total in [("B", 189), ("A*", 143)]:
        sub = groups(table, "layout")[layout]
        assert len(sub) * 6 == 198 and sum(int(r["retained"]) for r in sub) == total
    effects = []
    for sub in groups(table, "family").values():
        effects.append(
            mean(
                F(int(r["retained"]) * (1 if r["layout"] == "A*" else -1), 3)
                for r in sub
            )
        )
    assert len(effects) == 13 and round(float(mean(effects) * 100), 2) == -23.08
    assert (
        exact(effects)
        == read(11, "c66*json")["metrics"]["total"]["family"]["p"]
        == 0.0048828125
    )
    tiers = groups(rows(17), "tier")
    for name, n, warn in zip(
        [
            "dev_c14",
            "same_family_other_layout",
            "same_family_other_target",
            "separate_family_cohort",
        ],
        [14, 12, 12, 28],
        [13, 1, 6, 9],
    ):
        data = read(17, "h_four*json")["tiers"][name]["slots"]["total"]
        assert len(tiers[name]) == data["n"] == n
        assert (
            sum(int(r["semantic_risk_flag"]) for r in tiers[name])
            == data["counts"]["semantic_risk_flag"]
            == warn
        )
    assert len(groups(rows(17), "combo")) == 64
    wave = read(8)["wave1"]["matrix"]
    n = sum(sum(r.values()) for r in wave.values())
    assert (
        wave["buggy"]["yes"] + wave["healthy"]["no"],
        n,
        n - sum(r["uncertain"] for r in wave.values()),
    ) == (32, 38, 33)
    ref = read(11, "aia*")
    assert ref["pre_aia"] == [[7, 0], [1, 6]]
    weights = [comb(8, k) * comb(6, 7 - k) for k in range(1, 8)]
    fisher = sum(x for x in weights if x <= weights[-1]) / sum(weights)
    assert fisher == ref["fisher_two_sided"] and round(fisher, 6) == 0.004662
    recovered = read(11, "c_rec*")["slots"]
    assert len(recovered) == 8 and all(
        [r["lo"][k]["result"] for k in ("blank", "constant", "gold", "equivalent")]
        == ["FAIL", "FAIL", "PASS", "PASS"]
        for r in recovered
    )


def check_strata():
    strata = rows(16)
    index = {}
    for r in strata:
        n = int(r["N"])
        a, b, c, d = [int(r[k]) for k in ("both_pass", "U_only", "H_only", "both_fail")]
        assert a + b + c + d == n and F(a, n) == F(r["PSR"])
        assert F(a, n) - F(a + b, n) * F(a + c, n) == F(r["excess"])
        assert (min(a + b, a + c, b + d, c + d) == 0) == (
            r["classification"] == "degenerate_stratum"
        )
        index[r["system"], int(r["tier"]), r["batch"], r["score"], r["layout"]] = r
    assert (
        len(index) == len(strata) == 123
        and sum(r["classification"] == "degenerate_stratum" for r in strata) == 87
    )
    ranks = read(16)["rankings"]
    assert len(ranks) == 24
    for pair in ranks:
        left, right = [index[tuple(pair[k])] for k in ("left", "right")]
        assert int(left["N"]) == int(right["N"]) == pair["N"]
        for k, v in pair["delta"].items():
            assert F(left[k]) - F(right[k]) == F(v)


def check_status():
    ledger = read(20, "q_trace*")
    mods = ledger["modules"]
    assert len(mods) == 19 and Counter(v["status"] for v in mods.values()) == {
        "VERIFIED": 18,
        "PENDING_VERIFY": 1,
    }
    assert (
        ledger["pending"] == ["P01"] and mods["P01"]["issues"][0]["metric"] == "wave1"
    )
    assert (
        mods["P01"]["status"] == "PENDING_VERIFY"
        and read(8)["audit_source"] == "ai_assisted_precheck"
    )
    for data in [ledger, read(4, "human*"), read(8)]:
        assert (
            data["human_audit_status"] == "pending"
            and data["completed"] == 0
            and data["planned"] == 104
        )
        assert (
            data["public_release"] == data["external_model_input"] == "hold"
            and data["model_calls"] == 0
        )
    overview = file(0, "*.md").read_text(encoding="utf8")
    for term in (
        "217/264",
        "226/264",
        "141/146",
        "124/146",
        "138/139",
        "121/139",
        "32/39",
        "413/401/401/401/401",
        "3430",
        "14/12/12/28",
        "0.0048828125",
        "0.078125",
        "123/18/1/4",
        "0/104",
        "PENDING_VERIFY",
    ):
        assert term in overview, term


if __name__ == "__main__":
    check_pairs(check_openai())
    check_delivery()
    check_grading()
    check_semantics()
    check_strata()
    check_status()
    print(
        f"PASS {len(files)} payload files, 19 modules, P01 Wave-1 pending, human 0/104, hold/hold, model_calls=0"
    )
