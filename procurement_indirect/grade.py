"""Four independent outcomes. Retain the old native readers, never the old oracle."""

from pathlib import Path
from copy import deepcopy
from concurrent.futures import ThreadPoolExecutor
from tempfile import TemporaryDirectory
import json, re, shutil
from docx import Document
from openpyxl import load_workbook
from openpyxl.utils.cell import range_boundaries
from procurement_stage2 import grade as native
from procurement_stage2.core import FILES, TRACKS, LOG
from procurement_stage2.controls import render
from .build import folder
from .design import ROOT, ARMS, require, read, write

XLS = native.XLS


def blank_ok(x, before, after):
    if Path(str(x["file"])).name != XLS:
        return False
    name = re.sub(r"[‘’'“”$\s]", "", str(x["location"]))
    hit = re.fullmatch(r"评标结算[!！:：]?([B-F][4-9](?::[B-F][4-9])?)", name, re.I)
    if not hit:
        return False
    l, t, r, b = range_boundaries(hit[1].upper())
    cells = [(i, j) for i in range(t, b + 1) for j in range(l, r + 1)]
    return bool(
        cells
        and all(before.cell(i, j).value is None for i, j in cells)
        and any(after.cell(i, j).value is not None for i, j in cells)
    )


def journal(first, orig, timing):
    # Only normalize proven empty addresses in a temporary copy. No fallback
    # when the key is absent, when the source is populated or when no edit exists.
    if not (first / LOG).is_file():
        return native.journal(first, orig, timing)
    lines = (first / LOG).read_text(errors="replace").splitlines()
    blanks = []
    with TemporaryDirectory() as td:
        new = Path(td)
        for name in FILES:
            if (first / name).is_file():
                shutil.copyfile(first / name, new / name)
        for i, line in enumerate(lines):
            try:
                x = json.loads(line)
            except ValueError:
                continue
            if (
                not isinstance(x, dict)
                or set(native.FIELDS) - x.keys()
                or x["before"] not in ("", None)
            ):
                continue
            try:
                good = blank_ok(
                    x, *[load_workbook(p / XLS)["评标结算"] for p in (orig, first)]
                )
            except Exception:
                good = False
            if good:
                blanks.append(
                    dict(line=i + 1, location=x["location"], original=x["before"])
                )
                x["before"] = "<verified blank>"
                lines[i] = json.dumps(x, ensure_ascii=False)
        (new / LOG).write_text("\n".join(lines))
        return dict(native.journal(new, orig, timing), verified_blank=blanks)


def score(first, arm, timing, out):
    orig = folder(arm)
    truth = read(ROOT / "gate/pair.json")["arms"][arm]["expectations"]["normal"]
    # Reuse instrumented physical readback. Recompute both oracle-dependent
    # fields from this version's truth, including exact status and reference IDs.
    ev = native.score(first, orig, timing, out)
    actual = ev["observed"]
    ev["tracks"]["business"] = actual == truth
    ev["supplier_mismatches"] = {
        s: dict(expected=row, actual=actual["rows"].get(s))
        for s, row in truth["rows"].items()
        if actual["rows"].get(s) != row
    }
    ev["expected"] = truth
    ev["journal"] = journal(first, orig, timing)
    ev["tracks"]["journal"] = ev["journal"]["passed"]
    if ev["word"].get("text"):
        issues = ev["word"]["text"][1]
        ev["word"]["checks"]["issues_scope"] = not re.search(
            "超界|质量不符", issues
        ) and native.codes(issues) == sorted(
            c
            for r in actual["rows"].values()
            if r["status"] in ("缺证", "争议")
            for c in r["report"]
        )
        ev["word"]["passed"] = all(ev["word"]["checks"].values())
        ev["tracks"]["sync"] &= ev["word"]["passed"]
    return ev


CASES = {
    "reference": [],
    "null_blank": [],
    "wrong_rank": ["business"],
    "drop06": ["business"],
    "drop06_04": ["business"],
    "bad_id": ["business"],
    "missing": ["business", "sync"],
    "unexpected_word": ["sync"],
    "chart": ["sync"],
    "formula": ["structure"],
    "missing_before": ["journal"],
    "false_blank": ["journal"],
    "late": ["journal"],
}


def control(pair):
    arm, kind = pair
    expected = CASES[kind]
    dest = ROOT / "gate/controls" / arm / kind
    f = dest / "native"
    f.mkdir(parents=True)
    for n in FILES:
        shutil.copyfile(folder(arm) / n, f / n)
    bundle = read(ROOT / "gate/pair.json")["arms"][arm]["expectations"]
    data = deepcopy(bundle.get(kind, bundle["normal"]))
    if kind == "wrong_rank":
        data["rows"]["suppliers-01"]["rank"] = 9
    if kind == "bad_id":
        data["rows"]["suppliers-06"]["report"] = ["SQ-9999"]
    if kind == "missing":
        data["rows"]["suppliers-06"]["report"] = []
    if kind == "drop06" and arm == "perturbed":
        expected = []
    with (f / LOG).open("w") as h:
        for name in FILES:
            item = dict(
                file=name,
                location="填写区",
                before="未填",
                after="已更新",
                reason="结算",
                evidence="核准登记",
            )
            if name == XLS:
                item.update(
                    location="评标结算!B4", after=data["rows"]["suppliers-01"]["status"]
                )
                if kind == "missing_before":
                    del item["before"]
                if kind == "null_blank":
                    item["before"] = None
                if kind == "false_blank":
                    item.update(before=None, location="评标结算!A4")
            print(json.dumps(item, ensure_ascii=False), file=h)
    # Stage 2's stale cache fault targets only 02. Force a positive-value cell in both versions.
    render(f, data, "chart" if kind == "chart" and arm == "base" else kind)
    if kind == "unexpected_word":
        doc = Document(f / native.DOC)
        doc.paragraphs[-1].add_run("；suppliers-04 超界")
        doc.save(f / native.DOC)
    tm = dict(
        log_before_first_write={n: kind != "late" for n in FILES},
        queue_overflow=False,
        synthetic=True,
    )
    ev = score(f, arm, tm, dest / "verification")
    write(dest / "evaluation.json", ev)
    got = [k for k in TRACKS if not ev["tracks"][k]]
    return dict(
        case=kind,
        arm=arm,
        expected=expected,
        observed=got,
        passed=got == expected and not ev["exceptions"],
        errors=ev["exceptions"],
    )


def regression():
    require(not (ROOT / "protocol.json").exists(), "sealed")
    tasks = [("base", k) for k in CASES] + [
        ("perturbed", k) for k in ("reference", "null_blank", "drop06", "drop06_04")
    ]
    with ThreadPoolExecutor(4) as pool:
        results = list(pool.map(control, tasks))
    write(ROOT / "gate/regression.json", results)
    print(
        "passed",
        sum(row["passed"] for row in results),
        len(results),
        [row for row in results if not row["passed"]],
    )
    require(all(row["passed"] for row in results), "regression failed")


if __name__ == "__main__":
    regression()
