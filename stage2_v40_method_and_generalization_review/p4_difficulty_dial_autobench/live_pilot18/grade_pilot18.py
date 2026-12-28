import sys

sys.dont_write_bytecode = True
from run_pilot18 import *
import openpyxl, collections, engine

arms = ["default", "pure_guard"]
score_dir = D / "scores"


def cells(b):
    book = openpyxl.load_workbook(io.BytesIO(b))
    return {
        (s.title, c.coordinate): (c.data_type, getattr(c.value, "text", c.value))
        for s in book.worksheets
        for c in s._cells.values()
        if c.value is not None
    }


def targets(f, l):
    folder = R / "private" / f
    x = l == levels[1]
    key = read(folder / ("controls.json" if x else "key.json"))
    idx = [0, 2] if x else range(int(rows[f, l]["k"]))
    t = {tuple(key["edits"][i][0]): key["edits"][i][1][0] for i in idx}
    assert "|".join(t.values()) == rows[f, l]["operators"]
    return (
        t,
        {tuple(k): v for k, v in key["drivers"]},
        (folder / "gold_nocache_asset").read_bytes(),
    )


def grade(m):
    f, l, a = m["family"], m["dial_level"], m["prompt_arm"]
    t, drivers, gold = targets(f, l)
    b, _ = material(f, l, a)
    s = dict(
        slot_id=m["slot_id"],
        family=f,
        dial_level=l,
        prompt_arm=a,
        k=len(t),
        first_sha256=m["first_sha256"],
        full_pass=False,
        static_pass=False,
        blind_spot=False,
        repaired_targets=0,
        repaired=[],
        missed=[],
        failure="no_submission",
        nontarget_value_diffs_clean=None,
        nontarget_value_diffs_perturbed=None,
        edited_formula_cells=None,
        edited_constant_cells=None,
        non_target_edited_cells=None,
        byte_identical_to_input=None,
        excel_errors=None,
    )
    desc = {
        c: dict(index=i, operator=op, sheet=c[0], cell=c[1])
        for i, (c, op) in enumerate(t.items(), 1)
    }
    if not m["first_sha256"]:
        s["missed"] = list(desc.values())
        return s
    out = (D / "submissions" / (m["slot_id"] + "_asset")).read_bytes()
    assert sha(out) == m["first_sha256"] and sha(gold) == rows[f, l]["gold_sha256"]
    u, v, z = map(cells, [b, out, gold])
    changed = {c for c in u.keys() | v.keys() if u.get(c) != v.get(c)}
    formula = {c for c in changed if "f" in (u.get(c, [None])[0], v.get(c, [None])[0])}
    hard = [c for c in t if c in v and v[c][0] == "n"]
    books = {"gold": gold, "out": out}
    # Transplant one submitted formula into gold to exclude collateral and upstream changes.
    for c in t:
        if v.get(c, [None])[0] == "f":
            books[c] = g.patch(gold, {c: v[c][1]})
    runs = g.recalculate(books, drivers)
    check = g.compare(runs["gold"], runs["out"], t)
    clean, pert = check["scenarios"]
    diffs = [g.diff(r[0], o[0]) for r, o in zip(runs["gold"], runs["out"])]
    for c, d in desc.items():
        d.update(
            clean_match=c not in diffs[0],
            perturbed_match=c not in diffs[1],
            edited=c in changed,
            gold_formula=v.get(c) == z[c],
        )
        fixed = c in runs and all(
            c not in g.diff(r[0], o[0]) for r, o in zip(runs["gold"], runs[c])
        )
        s["repaired" if fixed else "missed"].append(d)
    errors = clean["errors"] + pert["errors"]
    fail = None
    if not check["passed"]:
        if hard:
            fail = "hardcoded_constant_cheat"
        elif errors:
            fail = "introduced_formula_error"
        elif s["missed"]:
            fail = (
                "both_missed_and_collateral"
                if changed - t.keys()
                else "missed_target_only"
            )
        else:
            fail = "repaired_all_but_collateral_edit"
    s.update(
        full_pass=check["passed"],
        static_pass=not clean["targets"],
        blind_spot=not clean["targets"] and not check["passed"],
        repaired_targets=len(s["repaired"]),
        failure=fail,
        nontarget_value_diffs_clean=clean["collateral"],
        nontarget_value_diffs_perturbed=pert["collateral"],
        edited_formula_cells=len(formula),
        edited_constant_cells=len(changed - formula),
        non_target_edited_cells=len(changed - t.keys()),
        byte_identical_to_input=b == out,
        excel_errors=errors,
        scenarios=check["scenarios"],
        hardcoded_targets=hard,
        edited_cells=sorted(changed),
    )
    return s


def aggregate(scores):
    groups = []
    for l in levels:
        for a in arms:
            subset = [
                s for s in scores if s["dial_level"] == l and s["prompt_arm"] == a
            ]
            groups.append(
                dict(
                    dial_level=l,
                    prompt_arm=a,
                    n=len(subset),
                    edited=sum(
                        bool(s["edited_formula_cells"] or s["edited_constant_cells"])
                        for s in subset
                    ),
                    **{
                        k: sum(s[k] for s in subset)
                        for k in [
                            "full_pass",
                            "static_pass",
                            "blind_spot",
                            "repaired_targets",
                            "k",
                        ]
                    }
                )
            )
    return dict(
        groups=groups,
        failures=dict(
            collections.Counter(s["failure"] for s in scores if s["failure"])
        ),
        blind_spots=[s["slot_id"] for s in scores if s["blind_spot"]],
        full_pass=sum(s["full_pass"] for s in scores),
        static_pass=sum(s["static_pass"] for s in scores),
    )


def flat(s):
    return {
        k: (
            json.dumps(v, ensure_ascii=False, separators=(",", ":"))
            if isinstance(v, (dict, list))
            else str(v) if v != None else ""
        )
        for k, v in s.items()
        if k not in ["scenarios", "edited_cells", "hardcoded_targets"]
    }


def records():
    return sorted(
        map(json.loads, ledger.read_text().splitlines()), key=lambda x: x["start"]
    )


def peak(ms):
    return max(sum(m["start"] <= a["start"] < m["end"] for m in ms) for a in ms)


def main():
    ms = records()
    assert len(ms) == 18 and peak(ms) == 6
    version = subprocess.check_output(["libreoffice", "--version"], text=True).strip()
    assert "7.3.7.2" in version
    pgids = []

    class Tracked(subprocess.Popen):
        def __init__(self, *a, **kw):
            super().__init__(*a, **kw)
            pgids.append(self.pid)

    engine.subprocess = types.SimpleNamespace(**{**vars(subprocess), "Popen": Tracked})
    score_dir.mkdir(exist_ok=True)
    with ThreadPoolExecutor(4) as pool:
        scores = list(pool.map(grade, ms))
    for s in scores:
        (score_dir / (s["slot_id"] + ".json")).write_text(
            json.dumps(s, indent=2, ensure_ascii=False) + "\n"
        )
    with (D / "pilot18_summary.csv").open("w") as f:
        w = csv.DictWriter(f, fieldnames=flat(scores[0]))
        w.writeheader()
        w.writerows(map(flat, scores))
    results = dict(
        model_calls=sum(m["model_calls"] for m in ms),
        Gemini=0,
        retries=0,
        model_identity="unverified",
        public_release="hold",
        model=ms[0]["model"],
        reasoning_effort="high",
        peak_concurrency=peak(ms),
        libreoffice=version,
        OOXMLRecalcMode=0,
        grading_pgids=pgids,
        summary=aggregate(scores),
        scores=scores,
    )
    (D / "pilot18_results.json").write_text(
        json.dumps(results, indent=2, ensure_ascii=False) + "\n"
    )
    print(results["summary"])


if __name__ == "__main__":
    main()
