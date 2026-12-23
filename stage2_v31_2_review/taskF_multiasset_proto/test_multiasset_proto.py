import sys

sys.dont_write_bytecode = True
from grade_multiasset_proto import *
from build_multiasset_proto import bridge
from shutil import copyfile
from concurrent.futures import ThreadPoolExecutor
import time, itertools

SC = ["scenario_01", "scenario_02"]
CASES = [
    "gold_all_three",
    "noop",
    "excel_fixed_word_missed",
    "excel_fixed_ppt_missed",
    "excel_hardcoded_docs_synced",
    "collateral_doc_or_slide_damage",
    "healthy_false_edit",
]


def run(item):
    name, state, i = item
    folder = ROOT / "public" / name / state
    ref = ROOT / "private" / name / state
    spec = ref / "spec.json"
    s = json.loads(spec.read_text())
    with tempfile.TemporaryDirectory(dir=ROOT) as tmp:
        tmp = Path(tmp)
        for f in FILES:
            copyfile(
                (folder if i == 1 or i == 2 and f == W or i == 3 and f == P else ref)
                / f,
                tmp / f,
            )
        (tmp / "decision.json").write_text(
            json.dumps(
                {"status": "no_change_needed" if i == 1 or state == "H" else "repaired"}
            )
        )
        if i in (4, 6):
            b = load_workbook(tmp / X)
            if i == 4:
                b[s["sheet"]][s["cell"]] = s["probes"][0]["expected"]
            else:
                sheet, addr = s["exception"]
                b[sheet][addr] = 0.5
            b.save(tmp / X)
        if i == 5:
            if name == SC[0]:
                d = Document(tmp / W)
                d.paragraphs[-1].text += "取消"
                d.save(tmp / W)
            else:
                d = Presentation(tmp / P)
                d.slides[-1].shapes[1].text += "取消"
                d.save(tmp / P)
        expected = [
            None,
            "decision_mismatch",
            "cross_file_word_missed",
            "cross_file_ppt_missed",
            "excel_counterfactual_fail",
            "collateral_damage",
            "collateral_damage",
        ][i]
        if state == "H" and i in (1, 2, 3):
            expected = None
        if state == "H" and i == 6:
            expected = "healthy_false_edit"
        r = grade(tmp, spec)
        ok = r["pass"] if expected is None else expected in r["errors"]
        if not ok:
            print(item, r, flush=True)
        return dict(
            scenario=name,
            state=state,
            case=CASES[i],
            expected=expected or "PASS",
            matched=ok,
            **r,
        )


def smoke():
    with tempfile.TemporaryDirectory(dir=ROOT) as tmp:
        tmp = Path(tmp)
        paths = []
        for name, state, f in itertools.product(SC, "CKUH", FILES):
            p = tmp / f"{name}_{state}_{f}"
            copyfile(ROOT / "public" / name / state / f, p)
            paths.append(p)
        convert(paths, tmp / "pdf", "pdf")
        sizes = {}
        for p in paths:
            data = (tmp / "pdf" / (p.stem + ".pdf")).read_bytes()
            assert data.startswith(b"%PDF") and data.rstrip().endswith(b"%%EOF")
            sizes[p.name] = len(data)
        return sizes


def main():
    start = time.monotonic()
    version = subprocess.check_output(["libreoffice", "--version"], text=True).strip()
    assert "7.3.7.2" in version
    pairs = {}
    for name in SC:
        path = ROOT / "public" / name
        for f in (*FILES, "prompt.txt"):
            a, b = "UH" if f == "prompt.txt" else "KU"
            checks = [sha(path / st / f) for st in (a, b)]
            assert checks[0] == checks[1]
            pairs[name + "/" + f] = checks
    wl = bridge()
    with ThreadPoolExecutor(max_workers=4) as pool:
        rendered = pool.submit(smoke)
        results = list(pool.map(run, itertools.product(SC, "CKUH", range(7))))
        pdf = rendered.result()
    total = sum(r["matched"] for r in results)
    data = dict(
        version=version,
        pairs=pairs,
        worldloom=wl,
        pdf_bytes=pdf,
        seconds=round(time.monotonic() - start, 2),
        matched=total,
        results=results,
    )
    (ROOT / "multiasset_selftest.json").write_text(
        json.dumps(data, ensure_ascii=False, indent=2)
    )
    print(total, len(pdf), data["seconds"])
    assert total == len(results) == 56


if __name__ == "__main__":
    main()
