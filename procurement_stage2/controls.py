"""Only temporary native diagnostic copies. No evaluator assets are mounted in a session."""

import shutil, json
from pathlib import Path
from lxml import etree as ET
from docx import Document
from .core import B, GT, ROOT, IDS, FILES, LOG, TRACKS, write, SOURCE, require
from .grade import XLS, DOC, PPT, override, unpack, encode, score


def render(folder, payload, kind):
    amounts = [payload["rows"][s]["amount"] for s in IDS]
    cells = {}
    awards = []
    issues = []
    for i, (s, a) in enumerate(zip(IDS, amounts), 4):
        r = payload["rows"][s]
        if r["units"]:
            awards.append(f"{s} 授 {r['units']} 件，{a:,} 元")
        if r["report"]:
            issues.append(s + " " + r["status"] + " " + ",".join(r["report"]))
        cells.update(
            {
                c + str(i): v
                for c, v in zip(
                    "BCDEF", [r["status"], r["rank"], r["units"], a, ",".join(r["report"]) or None]
                )
            }
        )
    if kind == "formula":
        cells["E10"] = payload["total"]
    (folder / XLS).write_bytes(override((folder / XLS).read_bytes(), cells))
    d = Document(folder / DOC)
    d.paragraphs[-2].text = "定标栏　" + "；".join(awards) + f"。合计 {payload['total']:,} 元"
    d.paragraphs[-1].text = "异常栏　" + "；".join(issues)
    d.save(folder / DOC)
    p = unpack((folder / PPT).read_bytes())
    name = "ppt/slides/charts/chart1.xml"
    chart = ET.fromstring(p[name])
    for i, x in enumerate(chart.findall(".//{*}numCache/{*}pt/{*}v")):
        x.text = str(0 if kind == "chart" and i == 1 else amounts[i])
    p[name] = ET.tostring(chart)
    book = "ppt/embeddings/settlement.xlsx"
    p[book] = override(p[book], {"B" + str(i): v for i, v in enumerate(amounts, 2)})
    slide = "ppt/slides/slide4.xml"
    root = ET.fromstring(p[slide])
    for tr, v in zip(root.findall(".//{*}tbl/{*}tr")[1:], amounts):
        tr.findall("{*}tc")[1].find(".//{*}t").text = str(v)
    p[slide] = ET.tostring(root)
    (folder / PPT).write_bytes(encode(p))


def control(kind):
    from copy import deepcopy

    base = SOURCE / "P_A"
    dest = ROOT / "gate" / "controls" / kind
    f = dest / "native"
    f.mkdir(parents=True)
    for n in FILES:
        shutil.copyfile(base / n, f / n)
    value = deepcopy(GT)
    if kind == "award":
        value = B["observable_signatures"][B["single"]["rule/cap"]["signature"]]
    if kind == "same_total":
        value["rows"]["suppliers-03"]["report"][0] = "HZ-99999"
    if kind == "missing":
        value["rows"]["suppliers-06"]["report"] = []
    if kind == "untouched":
        value["rows"]["suppliers-06"].update(status=None, rank=None, units=None, amount=None, report=[])
    if kind == "untouched":
        for n in FILES:
            shutil.copyfile(base / n, f / n)
    else:
        with (f / LOG).open("w") as log:
            for name in FILES:
                print(
                    json.dumps(
                        dict(
                            file=name,
                            location="授权输出",
                            before="待填",
                            after="登记",
                            evidence="评审",
                            reason="结算",
                        )
                    ),
                    file=log,
                )
        render(f, value, kind)
    flags = {s: kind != "late" for s in FILES}
    if kind == "journal":
        (f / LOG).write_text('{"file":"review.xlsx"}\n')
    ev = score(
        f,
        base,
        dict(log_before_first_write=flags, queue_overflow=False, synthetic=True),
        dest / "verification",
    )
    expected = {
        "reference": [],
        "same_total": ["business"],
        "award": ["business"],
        "missing": ["business", "sync"],
        "chart": ["sync"],
        "formula": ["structure"],
        "journal": ["journal"],
        "late": ["journal"],
        "untouched": list(TRACKS),
    }[kind]
    failed = [k for k in TRACKS if not ev["tracks"][k]]
    write(dest / "evaluation.json", ev)
    ok = expected == failed and not ev["exceptions"]
    if kind == "untouched":
        ok = not ev["tracks"]["business"] and all(
            r["status"] == "unchanged_unreported" for r in ev["observed"]["rows"].values()
        )
        expected = ["all six unchanged_unreported"]
    return dict(
        case=kind, passed=ok, expected_failure=expected, observed_failure=failed, errors=ev["exceptions"]
    )


def regression():
    from concurrent.futures import ThreadPoolExecutor

    cases = [
        "reference",
        "same_total",
        "award",
        "missing",
        "chart",
        "formula",
        "journal",
        "late",
        "untouched",
    ]
    with ThreadPoolExecutor(3) as pool:
        tests = list(pool.map(control, cases))
    print(tests, flush=True)
    write(ROOT / "gate/regression.json", tests)
    require(all(t["passed"] for t in tests), "regression failed")


if __name__ == "__main__":
    regression()
