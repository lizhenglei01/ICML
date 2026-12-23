import json, subprocess, tempfile, math
from pathlib import Path
from statistics import mean
from openpyxl import Workbook, load_workbook
from openpyxl.formula.translate import Translator
from selectors_6way import select
from build_distractor_suites import ROOT, build

SEEDS = [11, 23, 37, 51, 67]
METHODS = ["M0", "M1", "M2", "M3", "M4_doc", "M4_rand", "M5_doc", "M5_rand"]
TARGET = "Summary!B2"


def evaluate(cases, books, jobs):
    # All fixture references are relative. Place independent copies 22 rows apart.
    w = Workbook()
    w.active.title = "Inputs"
    w.create_sheet("Calc")
    w.create_sheet("Summary")
    for i, j in enumerate(jobs):
        idx = j["index"]
        a = cases[idx]
        p = j.get("probe", {})
        for ws in books[idx]:
            for row in ws:
                for c in row:
                    if c.value is None:
                        continue
                    dest = w[ws.title].cell(c.row + i * 22, c.column)
                    v = c.value
                    if c.data_type == "f":
                        assert "$" not in v
                        v = Translator(v, origin=c.coordinate).translate_formula(
                            dest.coordinate
                        )
                        assert (
                            Translator(v, origin=dest.coordinate).translate_formula(
                                c.coordinate
                            )
                            == c.value
                        )
                        if (
                            j.get("zero")
                            and ws.title == "Summary"
                            and c.coordinate == "B2"
                        ):
                            v = "=0"
                    elif ws.title == "Inputs" and c.coordinate == p.get("cell"):
                        assert v == p["old"]
                        v = p["to"]
                    dest.value = v

        def get(x):
            return w["Inputs"].cell(int(x[1:]) + 22 * i, 2).value

        j["expected"] = get(a["x"]) - get(a["y"])
    with tempfile.TemporaryDirectory() as t:
        root = Path(t)
        out = root / "out"
        out.mkdir()
        w.save(root / "batch.xlsx")
        subprocess.run(
            [
                "libreoffice",
                "-env:UserInstallation=" + (root / "profile").as_uri(),
                "--headless",
                "--convert-to",
                "xlsx",
                "--outdir",
                out,
                root / "batch.xlsx",
            ],
            check=True,
            timeout=180,
        )
        result = load_workbook(out / "batch.xlsx", data_only=True)
        for i, j in enumerate(jobs):
            v = result["Summary"].cell(2 + 22 * i, 2).value
            assert type(v) in (int, float) and math.isfinite(v)
            j.update(observed=v, mismatch=abs(v - j["expected"]) > 1e-6)
            if "probe" not in j:
                j["sums"] = [
                    result["Calc"].cell(z["row"] + 22 * i, 7).value
                    for z in cases[j["index"]]["chains"]
                ]
    return jobs


def main():
    version = subprocess.check_output(["libreoffice", "--version"], text=True).strip()
    assert "7.3.7.2" in version
    cases = build()
    books = [load_workbook(ROOT / a["file"]) for a in cases]
    jobs = [dict(index=i) for i in range(len(cases))]
    cache = {}
    summary = []
    for d in ("D0", "D3", "D6"):
        for k in (2, 3):
            for m in METHODS:
                runs = []
                for seed in (
                    SEEDS if m in ("M0", "M1") or m.endswith("_rand") else [None]
                ):
                    probes = {}
                    for i, a in enumerate(cases):
                        if a["regime"] != d:
                            continue
                        ids = probes[a["id"]] = []
                        for p in select(books[i], TARGET, k, m, seed):
                            key = i, p["cell"], p["to"]
                            if key not in cache:
                                cache[key] = len(jobs)
                                jobs.append(dict(index=i, probe=p))
                            ids.append(cache[key])
                    runs.append(dict(seed=seed, probes=probes))
                summary.append(dict(regime=d, k=k, method=m, runs=runs))
    evaluate(cases, books, jobs)
    assert all(j["observed"] == j["expected"] == 70 for j in jobs[:36])
    for s in summary:
        for r in s["runs"]:
            hits, fp, miss = [], [], []
            for name, ids in r["probes"].items():
                valid = cases[jobs[ids[0]]["index"]]["valid"]
                if any(jobs[i]["mismatch"] for i in ids):
                    (fp if valid else hits).append(name)
                elif not valid:
                    miss.append(name)
            assert not fp
            r.update(
                hits=hits,
                misses=miss,
                false_positives=fp,
                tpr_pct=len(hits) * 10,
                fpr_pct=len(fp) * 50,
            )
        for key in ["tpr_pct", "fpr_pct"]:
            s[key] = mean(r[key] for r in s["runs"])
        print(
            s["regime"],
            s["k"],
            s["method"],
            s["tpr_pct"],
            s["runs"][0]["misses"] if s["method"] in ("M3", "M5_doc") else "",
        )
    (ROOT / "ablation_6way_results.json").write_text(
        json.dumps(
            dict(version=version, cases=cases, jobs=jobs, summary=summary), indent=2
        )
    )


if __name__ == "__main__":
    main()
