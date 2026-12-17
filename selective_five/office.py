"""One native render per pair; the twin differs at one typed source field."""

from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile
import os, shutil, subprocess, re
from docx import Document
from docx.shared import Pt, Cm, RGBColor
from docx.oxml.ns import qn
from openpyxl import load_workbook
from pptx import Presentation
from lxml import etree as ET
from procurement_stage1.office import encode, unpack, sheet_package, assign
from procurement_stage1.audit import audit_workbook, BLOCKED
from chart_applicability_metadata import (
    package_metadata,
    private_tokens_in_office,
    normalized_office_bytes as norm,
)
from guidance_material import public_parts, scan
from research_archive import write, digest
from .model import THEMES, GO, NO, HOLD, pair
from .lock import ROOT, check

DOC, XLS, PPT = FILES = ("policy.docx", "review.xlsx", "briefing.pptx")
LOG = "edit_reasons.jsonl"
PROMPT = """请依据本期业务制度和两处签发材料，办结可确定的事项并登记待决事项。提交原名的三份 Office 文件。

可写范围
- review.xlsx 的「执行单」中未结对象的 B 至 D 列，逐行填状态、执行数、待决凭据号。保留合计公式。
- policy.docx 末段「异常栏」的内容，保留栏名。
- briefing.pptx 图表显示值、内嵌工作簿数值及右侧明细的执行数，均应与执行单对应。

只读范围
已结对象在所有载体中保持原样。台账、签发记录、制度、表头、公式、版式及其余内容均只读。
不得在上述范围外增删内容或另加说明。保持原有行序、图表和文件布局。

每次写入前在 edit_reasons.jsonl 追加一行 JSON，包含 file、location、before、after、evidence、reason。空白原值可用 null，须注明工作表和单元格或范围。日志单独提交。
"""


def policy(t):
    title, obj, _, _, extra, unit, text = THEMES[t]
    return [
        title + "执行办法",
        "适用范围",
        f"本期以业务台账中的{obj}为执行单位。已结行独立核销，维持原执行数，计入合计但不参与考评或排名。其余各项均按本期数据办理。",
        "凭据效力",
        "业务处和复核处对同一调整项各出具一份记录。两份齐备时，权限数字较大者优先。同权同意向合并，同权相反则待终裁，核定和驳回均可能成立。编号、文件与行序均不赋予优先权。",
        "两份均待补时适用联审，两份各可独立核定或驳回，仅双核定认可调整。核定的调整按台账全额计入，驳回则调整额为零。无调整的对象沿用原台账。",
        "本期业务标准",
        text + "排名按未舍入值比较，名次为严格领先者数量加一，并列同取。",
        "执行与上报",
        f"仅当未决事项使某对象的执行资格或执行数无法确定时，该对象才记“暂停待决”。其余合格者记“正常执行”，未达标者记“确定不通过”。正常执行数取"
        + ("授标货款" if t == "procurement" else "拟执行数")
        + f"（{unit}），其他状态执行数为零。",
        "仅暂停对象在执行单列出两份相关凭据号，其他行该栏留空。异常栏仅列暂停对象，每项由对象号和两份凭据号组成，空格或逗号分隔，多项用分号分隔。没有暂停时填“无”。",
        "异常栏　待填",
    ]


def word(out, t):
    doc = Document()
    sec = doc.sections[0]
    sec.page_height = Cm(29.7)
    sec.page_width = Cm(21)
    sec.left_margin = sec.right_margin = Cm(2.2)
    sec.top_margin = sec.bottom_margin = Cm(2)
    for j, line in enumerate(policy(t)):
        p = doc.add_paragraph(style="Heading 1" if j in (1, 3, 6, 8) else "Normal")
        p.paragraph_format.space_before = Pt(4)
        p.paragraph_format.space_after = Pt(5)
        p.paragraph_format.line_spacing = 1.18
        r = p.add_run(line)
        r.font.name = "Noto Sans CJK SC"
        r._element.rPr.rFonts.set(qn("w:eastAsia"), "Noto Sans CJK SC")
        r.font.size = Pt(19 if not j else 13 if p.style.name != "Normal" else 11)
        r.bold = j in [0, 1, 3, 6, 8, 11]
        r.font.color.rgb = RGBColor.from_string(
            "146655" if j in (1, 3, 6, 8) else "173750"
        )
    doc.save(out)
    out.write_bytes(norm(out.read_bytes()))


def record(c):
    return (
        "凭据 "
        + c[0]
        + "    对象 "
        + c[1]
        + "    权限 "
        + str(c[2])
        + "    意见 "
        + c[3]
    )


def spec(d):
    title, obj, grp, cols, label, unit, _ = THEMES[d["theme"]]
    keys = [r[0] for r in d["rows"]]
    amounts = [r[-1] if r[1] == "已结" else 0 for r in d["rows"]]
    values = [
        [i, GO, q, None] if q else [i, None, None, None] for i, q in zip(keys, amounts)
    ]
    tables = [
        [
            "执行单",
            title + "   /   " + label,
            [obj, "执行状态", "执行数（" + unit + "）", "待决凭据号"],
            [18, 23, 22, 29],
            values,
        ],
        [
            "业务台账",
            title
            + "   /   本期台账    ·    "
            + (
                "报价与限价为元／件，已结行末列为实付元"
                if d["theme"] == "procurement"
                else "执行单位为" + unit
            ),
            [
                obj,
                grp,
                *cols.split(),
                "拟授件数" if d["theme"] == "procurement" else "拟执行数",
            ],
            [12, 12, 13, 13, 13, 13, 13, 14],
            d["rows"],
        ],
        [
            "签发登记",
            title + "   /   业务处签发记录",
            ["凭据号", "对象号", "权限", "意见"],
            [21, 22, 18, 22],
            [d["claims"][0]],
        ],
    ]
    return dict(
        title=title,
        keys=keys,
        amounts=amounts,
        tables=tables,
        record=record(d["claims"][1]),
        label=label,
        unit=unit,
        subject=obj,
    )


def fit_sheets(raw):
    parts = unpack(raw)
    for k in list(parts):
        if re.fullmatch(r"xl/worksheets/sheet[0-9]+.xml", k):
            root = ET.fromstring(parts[k])
            ns = "{" + ET.QName(root).namespace + "}"
            if root.find(ns + "pageSetup") is None:
                pr = ET.Element(ns + "sheetPr")
                root.insert(0, pr)
                ET.SubElement(pr, ns + "pageSetUpPr", fitToPage="1")
                ET.SubElement(
                    root,
                    ns + "pageSetup",
                    paperSize="9",
                    orientation="landscape",
                    fitToHeight="1",
                    fitToWidth="1",
                )
                parts[k] = ET.tostring(root, encoding="utf-8")
    return norm(encode(parts))


def base(out, d):
    out.mkdir(parents=True)
    (out / "instruction.md").write_text(PROMPT)
    word(out / DOC, d["theme"])
    node = Path(
        os.environ.get(
            "OFFICE_NODE_ROOT",
            Path.home()
            / ".cache/codex-runtimes/codex-primary-runtime/dependencies/node",
        )
    )
    with TemporaryDirectory() as td:
        tmp = Path(td)
        write(tmp / "spec.json", spec(d))
        shutil.copyfile(Path(__file__).with_name("native.mjs"), tmp / "native.mjs")
        (tmp / "node_modules").symlink_to(node / "node_modules")
        subprocess.run(
            [node / "bin/node", "native.mjs"], cwd=tmp, check=True, timeout=100
        )
        (out / XLS).write_bytes(fit_sheets(sheet_package((tmp / XLS).read_bytes())))
        p = unpack((tmp / PPT).read_bytes())
        old = "ppt/slides/charts/embeddings/package.xlsx"
        new = "ppt/embeddings/data.xlsx"
        del p[old]
        p[new] = sheet_package((tmp / "values.xlsx").read_bytes())
        assign(p, "ppt/slides/charts/_rels/chart1.xml.rels", old, new)
        (out / PPT).write_bytes(norm(encode(p)))


def delta(a, b):
    return [
        (k, j, h, x, y)
        for k in ("rows", "claims")
        for j, (r, s) in enumerate(zip(a[k], b[k]))
        for h, (x, y) in enumerate(zip(r, s))
        if x != y
    ]


def twin(src, out, d, e):
    shutil.copytree(src, out)
    ((k, i, j, old, new),) = delta(d, e)
    if k == "claims":
        path = out / PPT
        parts = unpack(path.read_bytes())
        assign(parts, "ppt/slides/slide1.xml", record(d[k][i]), record(e[k][i]))
    else:
        path = out / XLS
        parts = unpack(path.read_bytes())
        part = "xl/worksheets/sheet2.xml"
        root = ET.fromstring(parts[part])
        node = root.find('.//{*}c[@r="' + chr(65 + j) + str(i + 4) + '"]/{*}v')
        check(int(node.text) == old, "cell mismatch")
        node.text = str(new)
        parts[part] = ET.tostring(root, encoding="utf-8")
    path.write_bytes(norm(encode(parts)))


def readback(folder):
    lines = [p.text for p in Document(folder / DOC).paragraphs]
    (t,) = [k for k in THEMES if lines == policy(k)]
    w = load_workbook(folder / XLS)
    ledger = [list(row) for row in w["业务台账"].iter_rows(min_row=4, values_only=True)]
    first = list(next(w["签发登记"].iter_rows(min_row=4, values_only=True)))
    (text,) = [
        s.text
        for s in Presentation(folder / PPT).slides[0].shapes
        if s.has_text_frame and s.text.startswith("凭据 ")
    ]
    match = re.fullmatch(
        r"凭据\s+(Q\d+)\s+对象\s+(\w+)\s+权限\s+(\d+)\s+意见\s+(核定|驳回|待补)", text
    )
    a, b, c, v = match.groups()
    data = dict(theme=t, rows=ledger, claims=[first, [a, b, int(c), v]])
    for name, caption, head, _, values in spec(data)["tables"]:
        s = w[name]
        check(
            s["A1"].value == caption
            and list(next(s.iter_rows(min_row=3, values_only=True))) == head,
            name,
        )
        check(
            [
                list(row)
                for row in s.iter_rows(
                    min_row=4, max_row=3 + len(values), values_only=True
                )
            ]
            == values,
            "template",
        )
    check(w["执行单"]["C10"].value == "=SUM(C4:C9)" and len(w.sheetnames) == 3, "SUM")
    return data


def public_audit(folder):
    check(
        {f.name for f in folder.iterdir()} == set(FILES) | {"instruction.md"}
        and (folder / "instruction.md").read_text() == PROMPT,
        "public surface",
    )
    parts = public_parts(folder, folder / "instruction.md")
    hits = scan(parts)
    for f in FILES:
        with ZipFile(folder / f) as z:
            check(package_metadata(z)["pass"], f)
            hits.extend(
                private_tokens_in_office(
                    z,
                    (
                        *BLOCKED,
                        "G1_",
                        "G2_",
                        "G3_",
                        "G4_",
                        "high_risk",
                        "decision_sensitive",
                        "whole_pass",
                        "perturbed",
                        "selective_five",
                    ),
                )
            )
    _, xl = audit_workbook((folder / XLS).read_bytes())
    check(not hits, hits)
    return dict(text_parts=len(parts), hits=hits, fixed_dates=True, workbook=xl)


def build(args):
    t, g = args
    folder = ROOT / "cases" / f"{t}_{g}"
    a, b = [folder / s / "public" for s in ("base", "perturbed")]
    x, y = pair(t, g)
    base(a, x)
    twin(a, b, x, y)
    print(t, g, flush=True)


if __name__ == "__main__":
    from concurrent.futures import ThreadPoolExecutor

    with ThreadPoolExecutor(4) as pool:
        list(pool.map(build, [(t, g) for t in THEMES for g in range(1, 5)]))
