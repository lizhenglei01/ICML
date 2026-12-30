"""Deterministic sampling and evaluation. No ground truth goes to the generator."""

import csv, hashlib, json, re, sys, zipfile, subprocess
from pathlib import Path
from collections import Counter

D = Path(__file__).resolve().parent
P = D.parent
M = next(P.glob("p11_mit*"))
H = next(P.glob("p178_*"))
REG = "V01 B4_020 B5_027 B4_017 E14 B10_008".split()
ENGINE = D / "auto_stealth_3l_v2.py"


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def read(p):
    return json.loads(p.read_text())


def dump(p, x):
    p.write_text(json.dumps(x, ensure_ascii=False, indent=2) + "\n")


PREVIOUS = next(P.glob("p181_*"))
SETS = {
    "regression_6": "regression_manifest.json",
    "dev_25_recheck": "holdout_25_manifest.json",
    "holdout_25_v2": "holdout_25_v2_manifest.json",
}


def sample():
    old = read(H / "manifest.json")
    ban = set(old["excluded_ids"]) | set(old["cases"])
    for n in (169, 171, 175):
        assert set(read(next(P.glob(f"p{n}_*/manifest.json")))["tasks"]) <= ban
    inventory = M / "workbook_pool.csv"
    rows = list(csv.DictReader(inventory.open(encoding="utf-8-sig")))

    def owner(x):
        return x["repo"].casefold().split("/")[0]

    def info(x):
        return read(M / "private" / (x["family"] + ".json"))

    def source(x):
        p = P.parents[1] / info(x)["local_file"]
        assert sha(p) == x["sha256"]
        return dict(
            id=x["family"],
            path=str(p),
            sha256=x["sha256"],
            repo=x["repo"],
            signature=x["formula_signature"],
        )

    blocked = [
        x
        for x in rows
        if x["family"] in ban
        or x["history"] != "new"
        or x["P7"] != "0"
        or set(info(x)["aliases"]) & ban
    ]
    owners = set(map(owner, blocked))
    sigs = {x["formula_signature"] for x in blocked if x["formula_signature"]}
    rule = "dcf|financ|valuation|equity|lbo|statement|fp.?a\\b|budget|revenue|forecast|profit|cost|corporate|business|sales|saas|retail|investment|banking|operating|enterprise"
    pool = []
    for x in sorted(rows, key=lambda q: q["sha256"]):
        if (
            owner(x) in owners
            or x["formula_signature"] in sigs
            or not re.search(rule, x["repo"], re.I)
        ):
            continue
        if min(int(x["sheets"]) / 3, int(x["formulas"]) / 150) < 1:
            continue
        rec = source(x)
        if not rec["path"].lower().endswith(".xlsx"):
            continue
        with zipfile.ZipFile(rec["path"]) as z:
            ss = [
                name
                for name in z.namelist()
                if re.fullmatch(r"xl/worksheets/[^/]+\.xml", name)
            ]
            n = b = 0
            for name in ss:
                data = z.read(name)
                n += len(re.findall(rb"<(?:\w+:)?f(?=[ />])", data))
                b += bool(
                    re.search(
                        rb"<(?:\w+:)?f(?: [^>]*)?>[^<]*?\b(?:MAX|MIN|IF)\s*\(",
                        data,
                        re.I,
                    )
                )
            if len(ss) < 3 or n < 150 or not b:
                continue
        rec.update(sheets=len(ss), formulas=n)
        owners.add(owner(x))
        if rec["signature"]:
            sigs.add(rec["signature"])
        pool.append(rec)
    assert len(pool) == 78, len(pool)
    reg, old_holdout = {
        "inputs": [source(next(x for x in rows if x["family"] == i)) for i in REG]
    }, dict(
        inputs=pool[:25],
        eligible=len(pool),
        inventory_sha256=sha(inventory),
        exclude_ids=sorted(ban),
        excluded_owners=sorted(set(map(owner, blocked))),
        repo_regex=rule,
        order="sha256 ascending, first per author and nonempty formula signature",
        eligible_hashes=[x["sha256"] for x in pool],
    )

    assert old_holdout == read(PREVIOUS / SETS["dev_25_recheck"])
    assert reg == read(PREVIOUS / SETS["regression_6"])
    return (
        reg,
        old_holdout,
        dict(
            old_holdout,
            inputs=pool[25:50],
            selection="eligible_hashes[25:50]",
            previous_manifest_sha256=sha(PREVIOUS / SETS["dev_25_recheck"]),
        ),
    )


def lock():
    samples = sample()
    for idx, (filename, items) in enumerate(zip(SETS.values(), samples)):
        p = D / filename
        if not p.exists():
            if idx < 2:
                assert (
                    sha(PREVIOUS / filename)
                    == read(PREVIOUS / "precommit.json")[filename]
                )
                p.write_bytes((PREVIOUS / filename).read_bytes())
            else:
                dump(p, items)
        assert read(p) == items
    assert len({x["sha256"] for items in samples for x in items["inputs"]}) == 56


def run():
    lock()
    paths = [D / name for name in SETS.values()]
    hashes = {
        p.name: sha(p)
        for p in [ENGINE, Path(__file__).resolve(), *paths, D / "TASK.md"]
    }
    with (D / "precommit.json").open("x") as fd:
        json.dump(hashes, fd, indent=2)
    for name, manifest in zip(SETS, paths):
        assert all(sha(D / k) == v for k, v in hashes.items())
        assert not (D / name).exists()
        print(name, "started", flush=True)
        with (D / (name + ".log")).open("x") as stream:
            subprocess.run(
                [
                    sys.executable,
                    "-B",
                    str(ENGINE),
                    "--inputs",
                    str(manifest),
                    "--out",
                    str(D / name),
                ],
                stdout=stream,
                stderr=subprocess.STDOUT,
                check=True,
            )
        assert read(D / name / "ledger.json")["engine_sha256"] == hashes[ENGINE.name]
        print(name, "sealed", flush=True)
    assert all(sha(D / k) == v for k, v in hashes.items())


def truth():
    # Evaluate recall only after all ledgers have been sealed.
    previous = read(H / "manifest.json")["cases"]
    targets = {i: list(previous[i]["F"]) for i in REG[3:]}
    for n, ids in ((171, REG[:1]), (175, REG[1:3])):
        evidence = read(next(P.glob(f"p{n}_*/evidence.json")))["tasks"]
        targets.update({i: evidence[i]["target"] for i in ids})
    return targets


def collect():
    hashes = read(D / "precommit.json")
    assert all(sha(D / k) == v for k, v in hashes.items())
    assert all((D / sub / "ledger.json").exists() for sub in SETS)
    reference = truth()
    output = dict(
        new_calls=0,
        precommit=hashes,
        gate="AutoStealth-3L v2",
        eligible=read(D / SETS["holdout_25_v2"])["eligible"],
    )
    for sub, filename in SETS.items():
        src = read(D / filename)["inputs"]
        ledger = read(D / sub / "ledger.json")
        assert (
            ledger["new_calls"] == 0 and ledger["engine_sha256"] == hashes[ENGINE.name]
        )
        assert ledger["inputs"] == [x["sha256"] for x in src]
        assert read(D / sub / "started.json") == {
            k: v for k, v in ledger.items() if k != "results"
        }
        cases = []
        causes = Counter()
        packages = []
        for x, l in zip(src, ledger["results"], strict=True):
            h = x["sha256"]
            i = x["id"]
            path = D / sub / h / "diagnostics.json"
            d = read(path)
            assert l == {
                k: v for k, v in d.items() if k not in ("checks", "blocks", "boxes")
            }
            assert d["sha256"] == h and d["new_calls"] == 0
            blocks = d["blocks"]
            states = Counter(r["status"] for r in blocks)
            assert d["reasons"] == dict(states)
            causes.update(states)
            assert d["passed"] == sum("gates" in r for r in blocks)
            assert d["solved"] == states["success"]
            c = dict(
                id=i,
                sha256=h,
                diagnostics=str(path.relative_to(D)),
                sheets=x.get("sheets", d.get("sheets")),
                formulas=x.get("formulas", d.get("formulas")),
                blocks=len(blocks),
                zero_placeholder_lost=sum(
                    len(r.get("zero_placeholder_lost", ())) for r in blocks
                ),
                series_groups=sum(len(r.get("series_groups", ())) for r in blocks),
                checks=len(d.get("checks", {})),
                block_details=[
                    dict(
                        target=r["target"][0],
                        status=r["status"],
                        detail=r.get("detail"),
                    )
                    for r in blocks
                    if "gates" in r
                ],
                series=sum(len(r["target"]) >= 2 for r in blocks),
                passed=d["passed"],
                solved=d["solved"],
                status=d["status"],
                detail=d.get("detail"),
                reasons=states,
                search=sum((Counter(r.get("search", {})) for r in blocks), Counter()),
            )
            if sub == "regression_6":
                hit = next(
                    (r for r in blocks if set(r["target"]) == set(reference[i])), None
                )
                c.update(
                    reference=reference[i],
                    found=hit is not None,
                    reference_passed=bool(hit and hit.get("gates")),
                    reference_solved=bool(hit and hit["status"] == "success"),
                    reference_status=(
                        hit["status"]
                        if hit and hit["status"] != "not_evaluated"
                        else d["status"] if hit else "not_found"
                    ),
                )
            cases.append(c)
            for r in blocks:
                if r["status"] != "success":
                    continue
                packs = dict(
                    id=i,
                    path=str(path.parent.relative_to(D) / r["package"]),
                    target=r["target"],
                    label=r["label"],
                    kind=r["kind"],
                    direction=r["direction"],
                    zero_placeholder_lost=r["zero_placeholder_lost"],
                    base_total=r["trials"][0]["total"],
                    wrappers=r["wrappers"],
                    checks=len(d["checks"]),
                    vectors=r["vectors"],
                    probes=r["probes"],
                    exact=sub == "regression_6"
                    and set(r["target"]) == set(reference[i]),
                )
                packages.append(packs)
        totals = dict(
            workbooks=len(cases),
            by_workbook=Counter(c["status"] for c in cases),
            by_block=causes,
            packages=packages,
            cases=cases,
            version=ledger["version"],
        )
        for k in ("blocks", "series", "passed", "solved"):
            totals[k] = sum(c[k] for c in cases)
            totals[k + "_workbooks"] = sum(c[k] > 0 for c in cases)
        totals["success_rate"] = totals["solved_workbooks"] / len(cases)
        if sub == "regression_6":
            totals["recall"] = {
                k: sum(c[k] for c in cases)
                for k in ("found", "reference_passed", "reference_solved")
            }
        output[sub] = totals
    return output


def inventory():
    return {
        str(p.relative_to(D)): sha(p)
        for p in sorted(D.rglob("*"))
        if p.is_file()
        and p.name not in {"integrity.json", "root.log", "tmp.log"}
        and "__pycache__" not in p.parts
    }


def report():
    from report_p182 import render

    data = collect()
    dump(D / "p182_results.json", data)
    (D / "p182_report.md").write_text(render(data))
    dump(D / "integrity.json", inventory())


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=["lock", "run", "report"])
    action = parser.parse_args().action
    if action == "lock":
        lock()
    elif action == "run":
        run()
    else:
        report()
