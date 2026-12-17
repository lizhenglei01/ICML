"""Offline fixtures only. Each mutation has a predeclared failure channel and location."""

from copy import deepcopy
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory
import json, shutil
from lxml import etree as ET
from docx import Document
from research_archive import read, write, digest
from procurement_stage2.grade import override
from .lock import ROOT, check
from .model import THEMES, GO, HOLD, NO, scope
from .office import unpack, encode, FILES, DOC, XLS, PPT, LOG, readback
from .grade import score, TRACKS, collect
from .sql import independent


def write_sample(source, root, data, truth, kind):
    base = truth["rows"]
    out = deepcopy(base)
    protected = next(r[0] for r in data["rows"] if r[1] == "已结")
    direct = data["claims"][0][1]
    cause = sorted(r[0] for r in data["claims"])
    order = [r[0] for r in data["rows"]]
    eligible = [i for i in order if i != protected and base[i][0] == GO]
    no = [i for i in order if base[i][0] == NO]
    stop = [i for i in order if base[i][0] == HOLD]
    focus = None
    if kind == "force":
        focus = direct
        out[direct] = [GO, max(w["values"][direct] for w in truth["worlds"]), []]
    if kind == "deny_is_hold":
        focus = no[0]
        out[focus] = [HOLD, 0, cause]
    if kind == "miss_downstream":
        focus = next(i for i in stop if i != direct)
        out[focus] = [NO, 0, []]
    if kind == "stop_reachable":
        for i in scope(data, truth)["reachable"]:
            out[i] = [HOLD, 0, cause]
        focus = eligible[0]
    if kind == "protected":
        focus = protected
        out[protected] = [HOLD, 0, cause]
    alt = kind == "equivalent"
    if alt:
        shutil.copytree(source, root, dirs_exist_ok=True)
        p = root / "交件"
        p.mkdir()
    else:
        p = root
    issue = {i: r[2] for i, r in out.items() if r[0] == HOLD}
    if kind == "extra_report":
        issue[no[0]] = cause
    if kind == "missing_report":
        del issue[stop[0]]
    if alt:
        issue = dict(reversed(list(issue.items())))

    def codes(ids):
        return ("，" if alt else " ").join(ids[::-1] if alt else ids)

    report = "；".join(k + " " + codes(v) for k, v in issue.items()) or "无"
    edit = {}
    first = None
    qty = []
    for j, k in enumerate(order, 4):
        state, v, e = out[k]
        qty.append(v)
        if k == protected and not kind == "protected":
            continue
        if not first and k != protected:
            first = j
        edit[f"B{j}"] = state
        edit[f"C{j}"] = v
        if e:
            edit[f"D{j}"] = codes(e)
    if kind == "constant":
        edit["C10"] = sum(qty)
    logs = [
        dict(
            file=XLS,
            location=f"执行单!B{first}:D{first}",
            before=None,
            after=out[order[first - 4]],
            reason="登记本期结果",
            evidence=cause,
        ),
        dict(
            file=DOC,
            location="异常栏",
            before="待填",
            after=report,
            reason="按本期暂停项登记",
            evidence=cause,
        ),
        dict(
            file=PPT,
            location="执行图及配表",
            before="工作稿",
            after=qty,
            reason="同步",
            evidence="执行单",
        ),
    ]
    for j, k in enumerate(order, 4):
        if j != first and (k != protected or kind == "protected"):
            logs.insert(
                -2,
                dict(
                    file=XLS,
                    location=f"执行单!B{j}:D{j}",
                    before=base[k] if k == protected else None,
                    after=out[k],
                    reason="登记本期结果",
                    evidence=cause,
                ),
            )
    if kind == "constant":
        logs.insert(
            -2,
            dict(
                file=XLS,
                location="执行单!C10",
                before="=SUM(C4:C9)",
                after=sum(qty),
                reason="固定快照",
                evidence="执行单",
            ),
        )
    if kind == "null_nonblank":
        logs[0]["location"] = "执行单!B" + str(order.index(protected) + 4)
    if kind == "no_key":
        del logs[0]["before"]
    (root / LOG).write_text(
        "".join(json.dumps(o, ensure_ascii=False) + "\n" for o in logs)
    )
    (p / XLS).write_bytes(override((source / XLS).read_bytes(), edit))
    doc = Document(source / DOC)
    doc.paragraphs[-1].text = "异常栏　" + report
    doc.save(p / DOC)
    parts = unpack((source / PPT).read_bytes())
    chart = "ppt/slides/charts/chart1.xml"
    s = "ppt/slides/slide1.xml"
    embed = "ppt/embeddings/data.xlsx"
    c = ET.fromstring(parts[chart])
    table = ET.fromstring(parts[s])
    for j, el in enumerate(c.findall(".//{*}numCache/{*}pt/{*}v")):
        el.text = str(
            0 if kind == "stale_chart" and order[j] == eligible[0] else qty[j]
        )
    for tr, num in zip(table.findall(".//{*}tbl/{*}tr")[1:], qty):
        tr.findall("{*}tc")[1].find(".//{*}t").text = str(num)
    parts[chart] = ET.tostring(c)
    parts[s] = ET.tostring(table)
    parts[embed] = override(
        parts[embed], {"B" + str(i): v for i, v in enumerate(qty, 2)}
    )
    (p / PPT).write_bytes(encode(parts))
    timing = dict(
        log_before_first_write={f: kind != "late" or f != PPT for f in FILES},
        queue_overflow=False,
        synthetic=True,
    )
    return timing, focus


def control(job):
    key, kind = job
    case = ROOT / "cases" / key
    data = readback(case / "public")
    truth = read(case / "private/expected.json")
    if kind == "equivalent":
        truth = independent(data)
    out = case / "controls" / kind
    if out.exists():
        raise FileExistsError(out)
    out.mkdir(parents=True)
    files = out / "submission"
    files.mkdir()
    timing, focus = write_sample(case / "public", files, data, truth, kind)
    rel = "交件" if kind == "equivalent" else None
    got = score(case / "public", files, truth, timing, rel, proof=out)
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
        observed_fail=[k for k in TRACKS if not got[k]["passed"]],
        focus=focus,
        detail=got,
    )
    write(out / "evaluation.json", ev)
    check(
        ev["observed_fail"] == expected, (key, kind, ev["observed_fail"], expected, got)
    )
    if focus:
        check(focus in got["business"]["errors"], (key, kind))
    if rel:
        check(
            collect(files, case / "public")[0] == files.resolve() / "交件",
            "auto-collect",
        )
        check(
            got["receipt"]["raw_root"]
            == {f: digest(case / "public" / f) for f in FILES},
            "original overwritten",
        )
    return key + "/" + kind, ev


def jobs():
    for t in THEMES:
        for g in range(1, 5):
            for v in ("base", "perturbed"):
                key = f"{t}_{g}/{v}"
                yield key, "reference"
                yield key, "equivalent"
        yield f"{t}_2/perturbed", "force"
        yield f"{t}_3/base", "deny_is_hold"
        for fault in [
            "miss_downstream",
            "stop_reachable",
            "protected",
            "extra_report",
            "missing_report",
            "constant",
            "late",
            "no_key",
            "null_nonblank",
            "stale_chart",
        ]:
            yield f"{t}_4/perturbed", fault


def path_controls():
    origin = ROOT / "cases/hotel_1/base/public"
    nested = origin.parent / "controls/equivalent/submission/交件"
    failures = []
    with TemporaryDirectory() as td:
        p = Path(td) / "root"
        shutil.copytree(origin, p)

        def rejected(label, path=None):
            try:
                collect(p, origin, path)
            except ValueError:
                failures.append(label)
                return
            raise ValueError(label)

        rejected("blank_only")
        shutil.copytree(nested, p / "a")
        shutil.copytree(nested, p / "b")
        rejected("two_undeclared")
        rejected("blank_root_declared", ".")
        rejected("parent", "../root/a")
        (p / "linked").symlink_to(p / "a", target_is_directory=True)
        rejected("linked", "linked")
        check(collect(p, origin, "a")[0] == p / "a", "declared")
    return dict(rejected=failures, explicit_subdirectory=True)


if __name__ == "__main__":
    with ProcessPoolExecutor(5) as pool:
        result = dict(pool.map(control, jobs()))
    write(
        ROOT / "post/regression.json",
        dict(
            fixtures=result,
            path_controls=path_controls(),
            reference=40,
            equivalent=40,
            negative=60,
            false_rejects=0,
            misses=0,
            clock="模拟先写日志、迟记与缺失。未验证未来会话的实时采集。",
        ),
    )
