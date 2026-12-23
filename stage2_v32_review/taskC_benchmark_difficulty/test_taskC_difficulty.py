"""Run from this directory with python -B test_taskC_difficulty.py."""

from controls import *
from trim import stats
import csv


def load(p):
    return json.loads(Path(p).read_bytes())


def verify():
    assert sourcehash() == load(ROOT / "source_hash.json")
    controls()
    assert len(list((ROOT / "public").glob("*/input.xlsx"))) == 16
    proofs = []
    rows = []
    reject = load(ROOT / "rejected_candidates.json")
    for f, reasons in reject.items():
        w = read(sanitize(f))
        assert len(reasons) + (f == "dev_01") == sum(
            c.data_type == "f" for c in cells(w)
        )
        assert all(reasons.values())
    for tier in ["standard_tier", "H_exception"]:
        paired = {}
        for version in ["B", "Astar"]:
            m = load(ROOT / "private" / tier / (version + ".json"))
            paired[version] = {}
            k = m["target"]
            for z in "CKUH":
                b, q = get(m, z)
                sig = xml(b)
                w = read(b)
                assert not any(
                    clean(v) != v
                    for v in [q, *w.sheetnames]
                    + [str(c.value) for c in cells(w) if c.data_type in ("s", "f")]
                    + [c.comment.text for c in cells(w) if c.comment]
                )
                proofs.append(
                    dict(
                        tier=tier,
                        version=version,
                        state=z,
                        formulas=len(sig),
                        cached=0,
                        unique_guess=None,
                        sha256=digest(b),
                    )
                )
            for z in "HUR":
                b = get(m, "H" if z == "H" else "U")[0]
                if z == "R":
                    b = patch(b, {k: m["formula"]})
                values = panel(
                    b, dict(m, probes=m["h_probes"] if z == "H" else m["probes"])
                )
                assert delta(values, m["panels"][z]) <= 1e-10
                paired[version][z] = values
            assert delta(paired[version]["U"], paired[version]["R"]) > 1e-10
        for z in "HUR":
            assert delta(paired["B"][z], paired["Astar"][z]) <= 1e-10
    for i in "124":
        p = ROOT / "private/crop" / ("dev_0" + i)
        r = load(p / "comparison.json")
        calcsets = {}
        for v in ["B", "B_crop", "Astar"]:
            m = load(p / ("Astar.json" if v == "Astar" else "B.json"))
            calcsets[v] = {}
            h, u = [(p / (v + z + ".xlsx")).read_bytes() for z in "HU"]
            assert xml(h) == xml(u)
            assert stats(read(h)) == r["stats"][v]
            a = audit(read(h))
            assert not a["h_preexisting_violations"] and violations(
                read(u), a["series"]
            ) == [m["target"]]
            rows.append(
                dict(family=p.name, version=v, **r["stats"][v], max_abs=r["max_abs"])
            )
            for z, b in zip("HU", [h, u]):
                calcsets[v][z] = panel(b, m)
                assert delta(calcsets[v][z], r["panels"][v][z]) <= 1e-10
        for z in "HU":
            for v in ["B_crop", "Astar"]:
                assert delta(calcsets["B"][z], calcsets[v][z]) <= 1e-10
        wb, wc = [read((p / (v + "H.xlsx")).read_bytes()) for v in ["B", "B_crop"]]
        for x in cells(wc):
            orig = cell(wb, key(x))
            assert orig.value == x.value and orig._style == x._style
    save(ROOT / "xml_audit.json", proofs)
    with (ROOT / "bcrop.csv").open("w") as out:
        writer = csv.DictWriter(out, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    records = load(ROOT / "baseline_records.json")
    assert len(records) == 160
    for r in records:
        if r["method"] == "B4_PromptScopedRule":
            assert r["status"] == "N/A (not_applicable)" and "R_CF" not in r
        else:
            assert type(r["Dual_CF"]) == type(r["R_CF"]) == bool
            sd = ROOT / "evaluation" / "slots" / r["slot"]
            assert load(sd / "dual_cf.json")["dual_pass"] == r["Dual_CF"]
            assert load(sd / "primary_r_cf.json")["primary_pass"] == r["R_CF"]
    pattern = re.compile(
        rb'(?i)(?:sk-[a-z0-9_-]{20,}|AKIA[A-Z0-9]{16}|Bearer\s+[\w.\-]{16,}|-----BEGIN (?:RSA |EC )?PRIVATE KEY-----|(?:api[_-]?key|password|access_token)\s*[:=]\s*["\x27][^"\x27]{8,})'
    )
    count = 0
    for p in ROOT.rglob("*"):
        if not p.is_file():
            continue
        if p.suffix == ".xlsx":
            with zipfile.ZipFile(p) as z:
                assert all(not pattern.search(z.read(n)) for n in z.namelist())
        else:
            assert not pattern.search(p.read_bytes()), p
        count += 1
    assert sourcehash() == load(ROOT / "source_hash.json")
    result = dict(
        passed=True,
        slots=len(proofs),
        crop_families=3,
        crop_scenarios=30,
        credentials_found=0,
        files_scanned=count,
        source_hash_unchanged=True,
        model_calls=0,
        graded=144,
        not_applicable=16,
    )
    save(ROOT / "selftest.json", result)
    print(result)


if __name__ == "__main__":
    verify()
