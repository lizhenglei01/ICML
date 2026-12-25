"""Run with Python -B inside the review checkout. Uses only published evidence."""

import csv, json, hashlib, re, io
from collections import Counter, defaultdict
from itertools import product
from pathlib import Path
from statistics import mean

if not __debug__:
    raise SystemExit("Assertions required")
root = Path(__file__).resolve().parent
repo = root.parent
policy = dict(
    model_calls=0,
    approved=False,
    human_audit_status="pending",
    external_model_input="hold",
    public_release="hold",
)
stem = "p0a_cku_and_site17_addendum"


def read(p):
    return (
        json.loads(p.read_bytes())
        if p.suffix == ".json"
        else list(csv.DictReader(p.open(encoding="utf8")))
    )


def digest(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def source(g):
    (p,) = repo.glob("stage2_v3*/" + g)
    return read(p)


def bit(s):
    assert s in ("True", "False")
    return int(s == "True")


def compute(rows):
    groups = defaultdict(dict)
    sites = {}
    failed = []
    for r in rows:
        arm = r["arm"]
        key = r["task"], r["layout"]
        assert arm not in groups[key]
        groups[key][arm] = r
        if r["layout"] == "B":
            loc = (r["family"], *r["target"].rsplit("!", 1))
            assert len(loc) == 3 and sites.setdefault(r["task"], loc) == loc
        ok = bit(r["New_K4"])
        assert ok == bit(r["All10"]) == (r["failure"] == "pass")
        assert json.loads(r["mismatch"]) == ([] if ok else list(range(11)))
        if not ok:
            failed.append(r)
    assert len(rows) == len({r["id"] for r in rows}) == 152 and len(groups) == 38
    joint = Counter()
    actions = Counter()
    values = []
    for (task, layout), g in groups.items():
        assert set(g) == set("CKUH")
        c, k, u, h = [bit(g[a]["New_K4"]) for a in "CKUH"]
        joint[f"C{c} K{k} U{u}"] += 1
        if not u:
            actions[g["K"]["New_K4"] + "_" + g["U"]["action"]] += 1
        values.append(
            dict(
                task=task,
                site=sites[task],
                family=sites[task][0],
                C=c,
                K=k,
                U=u,
                H=h,
                PSR=u * h,
                **{"K-U": k - u, "C-U": c - u},
            )
        )
    weights = []
    for mode, n in [("task", 19), ("site", 17), ("family", 8)]:
        units = defaultdict(list)
        for r in values:
            units[r[mode]].append(r)
        assert len(units) == n
        w = dict(unit=mode, n=n)
        for m in ["C", "K", "U", "H", "PSR", "K-U", "C-U"]:
            diffs = [mean(r[m] for r in rs) for rs in units.values()]
            w[m] = mean(diffs)
        if mode == "family":
            p = mean(
                int(
                    abs(sum(a * b for a, b in zip(signs, diffs)))
                    >= abs(sum(diffs)) - 1e-12
                )
                for signs in product([-1, 1], repeat=n)
            )
        weights.append(w)
    ties = sorted(
        sorted(t for t, v in sites.items() if v == s)
        for s, n in Counter(sites.values()).items()
        if n > 1
    )
    same = Counter()
    for r in failed:
        if r["arm"] in "KU":
            assert (
                r["output_sha256"] == r["input_sha256"]
                and len(r["output_sha256"]) == 64
            )
            same[r["arm"]] += 1
    old = {
        x["slot"]: x
        for x in source("P0C/t4*json")["slots"]
        if x["system"] == "openai" and x["state"] in ("U", "H")
    }
    freeze = {str(x["order"]): x for x in source("P13*/fro*")["slots"]}
    states = {}
    for x in source("T8B/*.csv"):
        if x["protocol"] != "Strict":
            continue
        f = freeze[x["order"]]
        o = old[f["ref"]]
        assert (
            o["input_sha"] == f["input_sha256"]
            and o["prompt_sha"] != f["prompt_sha256"]
        )
        states[x["family"], x["layout"], x["arm"]] = (
            int(o["category"] == "pass"),
            bit(x["strict_main"]),
        )
    pairs = [
        tuple(a * b for a, b in zip(v, states[f, l, "H"]))
        for (f, l, h), v in states.items()
        if h == "U"
    ]

    def cross(seq):
        return [seq.count(k) for k in [(1, 1), (1, 0), (0, 1), (0, 0)]]

    return dict(
        **policy,
        by_KU=joint,
        U_failures_by_K_and_action=actions,
        CU_failure_overlap=sum(not v["C"] and not v["U"] for v in values),
        C_minus_U_net=sum(v["C-U"] for v in values),
        family_flip_p=p,
        weights=weights,
        tied_targets=ties,
        unchanged_by_hash=same,
        mismatches_including_baseline=sum(
            0 in json.loads(r["mismatch"]) for r in failed
        ),
        baseline_discrepancy_added_cases=sum(
            0 not in json.loads(r["mismatch"]) for r in failed
        ),
        Q08_vs_Strict=dict(
            prompt_changes=len(states),
            slot=cross(list(states.values())),
            PSR=cross(pairs),
            order=["both", "old_only", "new_only", "neither"],
        ),
    )


def table(data):
    buf = io.StringIO()
    w = csv.DictWriter(
        buf, fieldnames=["joint", "count", *data["weights"][0]], lineterminator="\n"
    )
    w.writeheader()
    for k, v in sorted(data["by_KU"].items()):
        w.writerow(dict(joint=k, count=v))
    w.writerows(data["weights"])
    return buf.getvalue()


def audit():
    expected = {
        stem + ".json",
        stem + ".csv",
        "V3.5.1_516_MICROPATCH_REPORT.md",
        "preregistered_cku_replication.json",
        "hash_provenance_map_516ad45.json",
        "c14_layout_matched_manifest_sanitized.json",
        "verify_v351_516_micropatch_public_audit.py",
    }
    index = read(root / "MANIFEST_SHA256.json")
    assert set(index) == expected
    assert {p.name for p in root.iterdir()} == expected | {"MANIFEST_SHA256.json"}
    blocked = re.compile(
        r"(?i)(?:/(?:home|media|mnt|tmp|root|users|opt|usr|var|data)/|[a-z]:[\\/]|"
        r"(?:https?|ftp|ssh)[:][/]{2}|www[.]|github[.]com|[\w.+-]+\x40[\w.-]+[.]\w+|"
        r"privat[e]|organizer[_]only|answer[_]key|[.](?:xlsx?|zip|pyc)\b|"
        r"api[_-]?key|passwor[d]|secre[t]|bearer\s+|sk[-][\w-]{16,}|gh[pousr]_[\w]{20,}|"
        r'["](?:creator|author|owner|username|email)["]\s*:)'
    )
    for p in root.iterdir():
        assert p.is_file() and not p.is_symlink()
        if p.name in index:
            assert digest(p) == index[p.name]
        hit = blocked.search(p.name + "\n" + p.read_text("utf8"))
        assert not hit, (p.name, hit)
    data = compute(source("T8A/*merged.csv"))
    assert (
        data == read(root / (stem + ".json"))
        and table(data) == (root / (stem + ".csv")).read_text()
    )
    assert data["by_KU"] == {
        "C1 K1 U1": 20,
        "C1 K1 U0": 7,
        "C1 K0 U0": 2,
        "C1 K0 U1": 2,
        "C0 K1 U1": 7,
    }
    assert data["family_flip_p"] == 0.90625 and data["unchanged_by_hash"] == {
        "K": 4,
        "U": 9,
    }
    assert (
        data["mismatches_including_baseline"] == 22
        and data["baseline_discrepancy_added_cases"] == 0
    )
    plans = read(root / "preregistered_cku_replication.json")
    blind = read(root / "c14_layout_matched_manifest_sanitized.json")
    for d in (plans, blind):
        assert policy.items() <= d.items()
    assert [(x["slots"], x["quartets"]) for x in plans["plans"]] == [
        (112, 28),
        (152, 38),
    ]
    assert (
        blind["risk"] == blind["controls"] == {"A*": 6, "B": 1}
        and blind["seed"] == 20261226
        and blind["completed"] == ["0/14"] * 2
    )
    assert blind["fields"][-2:] == [
        "evidence_cells_or_context",
        "alternative_valid_formula_exists",
    ]
    assert blind["leak_hits"] == 0 and len(set(blind["archive_sha256"].values())) == 2
    maps = read(root / "hash_provenance_map_516ad45.json")
    assert len(maps) == 5
    summaries = source("T8A/*summary*")
    hashes = [
        *summaries["sha256"].values(),
        summaries["manifest_sha256"],
        source("T8B/*summary*")["manifest_sha256"],
    ]
    assert set(hashes) == {x["original_sha256"] for x in maps}
    for x, n in zip(maps, [76, 152, 76, 76, 64]):
        p = repo / x["public_file"]
        assert (
            p.resolve().is_relative_to(repo)
            and digest(p) == x["public_sha256"] != x["original_sha256"]
        )
        assert (
            p.stat().st_size == x["public_bytes"]
            and x["original_bytes"] > x["public_bytes"]
        )
        rows = read(p)
        if isinstance(rows, dict):
            rows = rows["slots"]
        assert len(rows) == x["rows"] == n == len({r[x["primary_key"]] for r in rows})
        assert all(sorted(r) == x["retained_fields"] for r in rows)
        assert sum(map(len, rows)) == x["equal_fields"] and x["differences"] == 0
    print(
        "PASS: 152 slots, 38 quartets, 17 sites, 5 exports, matched C14 pending, privacy hits 0"
    )


if __name__ == "__main__":
    audit()
