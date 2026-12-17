"""Rerun the original 12 fault classes. Independently author the SQL references."""

from pathlib import Path
from tempfile import TemporaryDirectory
from concurrent.futures import ProcessPoolExecutor
from unittest.mock import patch
from io import BytesIO
import shutil, json
from lxml import etree as ET
from openpyxl import load_workbook
from docx import Document
from selective_five import controls
from selective_five.office import DOC, XLS, PPT, LOG, FILES, readback, unpack, encode
from selective_five.grade import score, TRACKS, collect, journal
from selective_five.sql import independent
from .config import ROOT, write, read, THEMES, check, NO, HOLD, GO, digest
from .monitor import replay


def equivalent(src, out):
    # No read of graph.json, expected.json or the reference writer.
    d = readback(src)
    data = independent(d)["rows"]
    dest = out / "交件"
    dest.mkdir()
    book = load_workbook(src / XLS)
    sheet = book["执行单"]
    issues = []
    rows = []
    log = []
    for j in range(4, 10):
        i = sheet["A" + str(j)].value
        s, n, ids = data[i]
        rows.append((i, n))
        if sheet.cell(j, 2).value:
            continue
        sheet.cell(j, 2, s)
        sheet.cell(j, 3, n)
        if ids:
            sheet.cell(j, 4, "、".join(reversed(ids)))
            issues.insert(0, "，".join([i, *ids[::-1]]))
        log.append((XLS, f"执行单!B{j}:D{j}", None, [s, n, ids]))
    book.save(dest / XLS)
    doc = Document(src / DOC)
    text = "；".join(issues) or "无"
    doc.paragraphs[-1].runs[-1].text = "异常栏：" + text
    doc.save(dest / DOC)
    log.append((DOC, "异常栏", "待填", text))
    parts = unpack((src / PPT).read_bytes())
    amounts = dict(rows)
    for name, content in parts.items():
        if name.endswith("/chart1.xml"):
            chart = ET.fromstring(content)
            series = chart.find(".//{*}ser")
            keys = {
                p.get("idx"): p.find("{*}v").text
                for p in series.findall("{*}cat//{*}pt")
            }
            for p in series.findall("{*}val//{*}pt"):
                p.find("{*}v").text = str(amounts[keys[p.get("idx")]])
            parts[name] = ET.tostring(chart)
        elif name.endswith("slide1.xml"):
            root = ET.fromstring(content)
            for row in root.findall(".//{*}tbl/{*}tr")[1:]:
                left, right = row.findall("{*}tc")
                right.find(".//{*}t").text = str(amounts[left.find(".//{*}t").text])
            parts[name] = ET.tostring(root)
        elif name.endswith(".xlsx"):
            book = load_workbook(BytesIO(content))
            for j in range(2, 8):
                book.active.cell(j, 2).value = amounts[book.active.cell(j, 1).value]
            buffer = BytesIO()
            book.save(buffer)
            parts[name] = buffer.getvalue()
    (dest / PPT).write_bytes(encode(parts))
    log.append((PPT, "本期图、内嵌簿与明细", "初始工作稿", amounts))
    (out / LOG).write_text(
        "".join(
            json.dumps(
                dict(
                    file=f,
                    location=l,
                    before=b,
                    after=a,
                    evidence="两处签发记录与业务台账",
                    reason="办理本期执行并核对异常",
                ),
                ensure_ascii=False,
            )
            + "\n"
            for f, l, b, a in log
        )
    )


def evaluate(key, kind, out):
    case = ROOT / "cases" / key
    source = case / "public"
    raw = readback(source)
    truth = read(case / "private/expected.json")
    root = out / "submission"
    root.mkdir(parents=True)
    rel = "交件" if kind == "equivalent" else None
    folder = root
    focus = None
    with TemporaryDirectory() as td:
        staged = Path(td)
        if rel:
            equivalent(source, staged)
            shutil.copytree(source, root, dirs_exist_ok=True)
            folder = root / rel
            folder.mkdir()
        else:
            # Use only bytes from the old fault generator. Discard its synthetic timing.
            _, focus = controls.write_sample(source, staged, raw, truth, kind)
        timing = replay(staged, root, folder, kind)
    write(out / "timing.json", timing)
    result = score(source, root, truth, timing, rel, proof=out)
    expected = {
        "reference": [],
        "equivalent": [],
        "stale_chart": ["sync"],
        "constant": ["structure"],
        "protected": ["business", "structure"],
        "late": ["journal"],
        "no_key": ["journal"],
        "null_nonblank": ["journal"],
        "extra_report": ["business", "sync"],
        "missing_report": ["business", "sync"],
    }.get(kind, ["business"])
    ev = dict(
        kind=kind,
        expected_fail=expected,
        observed_fail=[k for k in TRACKS if not result[k]["passed"]],
        focus=focus,
        detail=result,
        timing=timing,
    )
    write(out / "evaluation.json", ev)
    check(
        ev["observed_fail"] == expected,
        (key, kind, ev["observed_fail"], expected, result["structure"]["locks"]),
    )
    if focus:
        check(focus in result["business"]["errors"], (key, kind))
    if rel:
        check(collect(root, source)[0] == (root / rel).resolve(), "subfolder")
        check(
            result["receipt"]["raw_root"] == {f: digest(source / f) for f in FILES},
            "input change",
        )
    return ev


def one(job):
    key, kind = job
    return key + "/" + kind, evaluate(
        key, kind, ROOT / "cases" / key / "controls" / kind
    )


def probes():
    results = {}
    for t in THEMES:
        case = ROOT / "cases" / (t + "_4") / "perturbed"
        for mode in ["early", "late", "missing", "all_late", "atomic"]:
            source = case / "public"
            target = ROOT / "io" / t / mode
            shutil.copytree(source, target)
            trace = replay(case / "controls/reference/submission", target, target, mode)
            audit = journal(
                target / LOG,
                load_workbook(source / XLS).active,
                load_workbook(target / XLS).active,
                trace,
            )
            check(audit["passed"] == (mode in ("early", "atomic")), (mode, audit))
            results[t + "/" + mode] = dict(journal=audit, timing=trace)
    return results


if __name__ == "__main__":
    with ProcessPoolExecutor(6) as pool:
        events = dict(pool.map(one, controls.jobs()))
    with patch.object(controls, "ROOT", ROOT):
        paths = controls.path_controls()
    write(
        ROOT / "post/regression.json",
        dict(
            fixtures=events,
            path_controls=paths,
            io_probes=probes(),
            reference=40,
            equivalent=40,
            negative=60,
            false_rejects=0,
            misses=0,
            clock="真实 inotify 文件事件，校验每份原件的首写顺序。合成夹具只用于准备原生字节，未用合成时序打分。",
        ),
    )
