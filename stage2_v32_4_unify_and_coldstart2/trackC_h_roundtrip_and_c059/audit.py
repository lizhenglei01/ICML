import os, sys, tempfile, json, csv, hashlib, subprocess, io, collections
from pathlib import Path

D = Path(__file__).resolve().parent
B = D.parents[1]
A = B / "v32_wave1/taskA_three_family_pilot/runner"
V = B / "v32_3_mainline_e2e"
N = V / "p0_1_dev03_e2e_closure"
G = D / "vendor_gpt_v323"
tempfile.tempdir = str(D)
os.environ["TMPDIR"] = str(D)
sys.path.insert(0, str(A))
import v31_grade_and_stats as vg, engine as e


def rows(p):
    return list(map(json.loads, p.read_text().splitlines()))


R = rows(N / "combined96.jsonl")
ID = "d51cecd789f92efb6dd7"


def verify(r):
    s = (
        (N / "private/live" if r["family"] == "dev_03" else A / "runs")
        / r["system"]
        / "slots"
        / r["slot"]
    )
    w, o = s / "workdir", s / "first_submission"
    files = [
        w / "workbook.xlsx",
        w / "prompt.txt",
        o / "output.xlsx",
        o / "decision.json",
    ]
    for p, k in zip(files, "input prompt output decision".split()):
        assert (vg.sha(p) if p.is_file() else None) == r[k + "_sha"], (r["slot"], k)
    return s


def check():
    (r,) = [x for x in rows(N / "deidentified_dev03_24_slots.jsonl") if x["slot"] == ID]
    s = verify(r)
    with tempfile.TemporaryDirectory() as td:
        t = Path(td)
        for name, src in [
            ("stage2_v32_review/taskA_three_family_pilot/runner", A),
            ("stage2_v32_3_mainline_e2e/mainline_p0_1_dev03_e2e", N),
        ]:
            p = t / name
            p.parent.mkdir(parents=True)
            p.mkdir()
            if src == N:
                fn = "deidentified_dev03_24_slots.jsonl"
                (p / fn).write_bytes((N / fn).read_bytes())
        os.environ["PYTHONPATH"] = str(A)
        return json.loads(
            subprocess.check_output(
                [sys.executable, "-B", G / "check_roundtrip.py", t, "--slot-root", s]
            )
        )


def examine(r):
    s = verify(r)
    o = s / "first_submission"
    strict = r["K4"]
    d = dict(
        system=r["system"],
        family=r["family"],
        source=r["source"],
        slot=r["slot"],
        strict_primary_pass=strict,
        failure=r["failure"],
        action=None,
        decision_correct=None,
        changed=None,
        formulas_changed=None,
        noop_changed=None,
        noop_equal=None,
        small_numeric=None,
        reset_preserved=None,
        classification="missing_submission",
        sensitivity_pass=strict,
    )
    if not r["delivered"]:
        assert not strict and not (r["output_sha"] and r["decision_sha"])
        return d
    dec = vg.decision(o, {}, "H")
    raw = (s / "workdir/workbook.xlsx").read_bytes()
    out = (o / "output.xlsx").read_bytes()
    f = io.BytesIO()
    e.read(raw).save(f)
    noop = f.getvalue()
    cmp = lambda a, b: vg.compare(e.read(a), e.read(b), [])
    x, y, z = cmp(raw, out), cmp(raw, noop), cmp(noop, out)
    a, b, c = map(e.read, (raw, out, noop))
    details = []
    small = fc = 0
    for k in x["changes"]:
        u, v, w = [e.cell(book, k) for book in (a, b, c)]
        fc += int("f" in (u.data_type, v.data_type))
        if (
            u.data_type == v.data_type == "n"
            and e.num(u.value)
            and e.num(v.value)
            and e.close(u.value, v.value)
        ):
            small += 1
            if r["slot"] == ID:
                details.append(
                    [
                        a.sheetnames.index(u.parent.title) + 1,
                        u.coordinate,
                        u.value,
                        v.value,
                        abs(u.value - v.value),
                        v.value == w.value,
                    ]
                )
            v.value = u.value
    reset = vg.compare(a, b, [])["preserved"]
    correct = dec["correct"]
    assert strict == (correct and x["preserved"]), r["slot"]
    tail = (
        correct
        and small > 0
        and small == len(x["changes"])
        and x["changes"] == y["changes"]
        and z["preserved"]
        and reset
    )
    d.update(
        action=dec["action"],
        decision_correct=correct,
        changed=len(x["changes"]),
        formulas_changed=fc,
        noop_changed=len(y["changes"]),
        noop_equal=z["preserved"],
        small_numeric=small,
        reset_preserved=reset,
        classification=(
            "clean_pass"
            if strict
            else (
                "save_roundtrip_tail_diff"
                if tail
                else (
                    "substantive_model_edit"
                    if not x["preserved"]
                    else "incorrect_decision"
                )
            )
        ),
        sensitivity_pass=strict or tail,
    )
    if r["slot"] == ID:
        p, q, t = e.Engine().run([raw, out, noop], fresh=True)
        keys = p.keys() | q.keys()
        diff = [k for k in keys if p.get(k) != q.get(k)]
        assert (
            len(keys) == 1126
            and p == q == t
            and not diff
            and sum(c.data_type == "f" for c in e.cells(a)) == 453
        )
        assert details == [
            [4, k, x, y, 2**-54, True]
            for k, x, y in [
                ("C30", 0.38095238095238093, 0.3809523809523809),
                ("D30", 0.32142857142857145, 0.3214285714285715),
                ("D32", 0.32926829268292684, 0.3292682926829268),
            ]
        ]
    return d


def rights():
    meta = json.loads((G / "rights_metadata.json").read_text())["items"]["C059"]
    with (V / "p0_2_coldstart_subpool_rights/subpool_rights_22_detailed.csv").open(
        encoding="utf-8-sig"
    ) as f:
        rows22 = list(csv.DictReader(f))
    (rec,) = [r for r in rows22 if r["candidate_id"] == "C059"]
    assert (
        len(rows22) == 22
        and rec["tier"] == "Tier 2"
        and rec["internal_processing_basis"] == "needs_owner_review"
    )
    assert (
        rec["sealed_sha256"] == meta["sealed_manifest_sha256"]
        and rec["pinned_commit"] == meta["api_response_sha"]
    )
    assert (
        meta["entry_count"] == 21
        and meta["xlsx_count"] == 1
        and not meta["truncated"]
        and not meta["readme_name_exact"]
        and meta["pinned_manifest_path_match"]
    )
    return dict(
        candidate_id="C059",
        tree_403="closed",
        readme_missing_suffix="_1",
        tier=rec["tier"],
        manual_source_review="pending",
        external_model_input="hold",
        public_release="hold",
        permission_upgrade=False,
        unsealed=0,
        manual_blind_review={"pending": 16},
        **meta
    )


def compute():
    check_result = check()
    hs = [examine(r) for r in R if r["arm"] == "H"]
    key = lambda r: (r["system"], r["family"], r["source"])
    us = {key(r): r["K4"] for r in R if r["arm"] == "U"}
    for h in hs:
        h["U_pass"] = us[key(h)]
        h["strict_PSR"] = h["U_pass"] and h["strict_primary_pass"]
        h["sensitivity_PSR"] = h["U_pass"] and h["sensitivity_pass"]
    stats = {}
    for m in ["codex", "deepseek", "gemini", "all"]:
        selected = [h for h in hs if m == "all" or h["system"] == m]
        other = sum(
            r["K4"] for r in R if r["arm"] != "H" and (m == "all" or r["system"] == m)
        )
        pair = lambda x, y: [sum(h[k] for h in selected) for k in (x, y)]
        counts = pair("strict_primary_pass", "sensitivity_pass")
        stats[m] = dict(
            H=counts,
            PSR=pair("strict_PSR", "sensitivity_PSR"),
            total=[other + n for n in counts],
            pairs=len(selected),
            slots=4 * len(selected),
        )
    return dict(
        rows=hs,
        order=["strict", "sensitivity"],
        stats=stats,
        changed_slots=[
            h["slot"] for h in hs if h["strict_primary_pass"] != h["sensitivity_pass"]
        ],
        classes=dict(collections.Counter(h["classification"] for h in hs)),
        abs_tol=1e-10,
        model_calls=0,
        LO_focus=dict(
            recalculated_nonempty=1126,
            formula_count=453,
            exact_differences=0,
            noop_equal=True,
        ),
        **check_result
    )


def dump(name, data):
    (D / name).write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n")


if __name__ == "__main__":
    data = compute()
    print(data["stats"], data["classes"])
    dump("h24_roundtrip_sensitivity.json", data)
    dump("c059_tree_status_update.json", rights())
    with (D / "h24_roundtrip_sensitivity.csv").open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(data["rows"][0]))
        w.writeheader()
        w.writerows(data["rows"])
