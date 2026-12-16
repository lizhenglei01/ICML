"""One template per native file. Only registered evidence text slots may change."""

from io import BytesIO
import os
from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory
from zipfile import ZipFile, ZIP_DEFLATED
from lxml import etree as ET
from docx import Document
from docx.shared import Pt, Cm, RGBColor
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.opc.part import Part
from docx.opc.packuri import PackURI
from docx.opc.constants import RELATIONSHIP_TYPE as RT, CONTENT_TYPE as CT
from chart_applicability_metadata import normalized_office_bytes
from .model import LAYOUT, save, require

TIER = "供应商本年累计采购净额达到500000元（含）时，核准权专属集采委，分部件无效。报价还不得高于该户年度协议上限。"
NET = "累计截至2025年12月30日24时前，按供应商合并本季采购订单全额与累计流水中截至该日的已入账金额。负数退货冲减，待入账和本次授标不计。"
MAIN = [
    (
        "质量资格",
        "本季各订单质量取其全部验收批次评分的算术平均，供应商质量按各订单金额加权。品类成绩为该类供应商质量的等权平均。品类按成绩降序，同分按品类名 Unicode 升序。仅前两类内质量达到85分（含）的供应商满足质量资格。比较均用未舍入值，延迟天数不计分。",
    ),
    (
        "报价核准",
        "同一标段每户一份申请。常规授权仅认分部，常规报价不受年度协议上限约束。核准按申请号归户，仅正式件有效，草拟和废止件均无效。有效报价须在有权核准的含税单价闭区间内。",
    ),
    ("年度授权", "BODY_SLOT"),
    (
        "异常报送",
        "所有申请均须审核核准情况。无有权正式件为“缺证”，报申请号。同权正式件区间不一致为“争议”，报全部相关核准号，区间一致按一份处理。两类异常均只暂停该户，不阻塞其余授标。其余报价不在有效范围记“超界”，报价有效但不符质量资格记“质量不符”。",
    ),
    (
        "授标与金额",
        "满足质量资格且报价有效的供应商按含税单价从低到高连续排名，同价按质量从高到低，再同按供应商编号升序。第一名授60件、第二名授40件，均记“授标”，其余参评者记“候补”。空缺份额不再分配。各户按授予件数及本户报价结算，不另计税费。",
    ),
]
INSTRUCTION = """# 采购评审部 · 第四季度定标复核

请依据本期材料完成 CG-25-Q4 标段资格复核、定标和含税结算，按原文件名交回三份原生文件。

## 可填写范围
- review.xlsx 的“评标结算”B4:F9 填各户状态、名次、件数、结算金额与上报编号。未参评者名次留空，未授标者件数与金额填 0，无上报事项留空，多个编号用逗号分开。保留合计公式。
- policy.docx 仅替换两处“待填”。定标栏写明授标供应商、各自件数与金额、总金额。异常栏逐户列出供应商、异常类别与全部上报编号。
- briefing.pptx 的结算页按供应商更新金额图表及其源数据和配套表，未授标者金额为 0。

## 只读范围
制度、核准记录、报价、订单、验收、流水、表头、供应商顺序及其他未授权内容与结构保持原样。

## 禁止追加
不得在文件内另加说明、规则、草稿、批注、标记或工作表。每次修改前在独立的 edit_reasons.jsonl 写一行 JSON，包含 file、location、before、after、evidence、reason 六项。日志不写入交件。
"""


def spec(d):
    src = d["src"]
    ids = [r[0] for r in d["bids"]]
    cat = {x["supplier_id"]: x["supplier_category"] for x in src["suppliers"]}
    sheets = [
        [
            "评标结算",
            "CG-25-Q4    /    年度框架物资采购    ·    评标结算",
            ["供应商", "状态", "名次", "件数", "结算金额（元）", "上报编号"],
            [24, 17, 12, 12, 22, 38],
            [[s] + [None] * 5 for s in ids],
        ],
        [
            "标段报价",
            "CG-25-Q4    /    资质及本期审批申请    ·    含税单价",
            ["供应商", "品类", "申请号", "报价（元/件）", "年度协议上限（元/件）"],
            [23, 20, 18, 22, 33],
            [[s, cat[s], r, p, c] for s, r, p, c in d["bids"]],
        ],
        [
            "采购订单",
            "2025 年第四季度    /    截至 12 月 30 日已入账订单",
            ["订单", "供应商", "金额（元）"],
            [32, 26, 28],
            [
                [x[k] for k in ("order_id", "order_supplier_id", "order_amount")]
                for x in src["purchase_orders"]
            ],
        ],
        [
            "到货验收",
            "本季到货验收记录    /    质量抽检",
            ["批次", "订单", "延迟天数", "验收评分"],
            [32, 30, 18, 18],
            [
                [x[k] for k in ("batch_id", "batch_order_id", "delivery_delay_days", "inspection_score")]
                for x in src["delivery_batches"]
            ],
        ],
        [
            "累计流水",
            "2025 年    /    前三季余额与期后调整    ·    不含本季订单",
            ["供应商", "业务日期", "入账状态", "金额（元）"],
            [24, 22, 22, 24],
            d["ledger"],
        ],
    ]
    items = [
        dict(
            title=s + "     /     " + r,
            subtitle=f"{cat[s]}      含税报价 {p} 元/件      年度协议上限 {c} 元/件",
            request=r,
        )
        for s, r, p, c in d["bids"]
    ]
    return dict(ids=ids, sheets=sheets, pages=[items[i : i + 2] for i in range(0, 6, 2)])


def word(path):
    doc = Document()
    section = doc.sections[0]
    section.page_width, section.page_height = Cm(21), Cm(29.7)
    section.top_margin = section.bottom_margin = Cm(1.65)
    section.left_margin = section.right_margin = Cm(2)
    normal = doc.styles["Normal"]
    normal.font.name = "Noto Sans CJK SC"
    normal.font.size = Pt(10.5)
    normal.paragraph_format.space_after = Pt(5)
    normal.paragraph_format.line_spacing = 1.14

    def heading(label, size=12):
        p = doc.add_paragraph()
        run = p.add_run(label)
        run.bold = True
        run.font.size = Pt(size)
        run.font.color.rgb = RGBColor.from_string("146652" if size < 20 else "153751")
        return p

    heading("采购评审部     /     CG-25-Q4     ·     2025 年第四季度", 10)
    heading("采购资格与授标结算办法", 20)
    for label, body in MAIN:
        p = heading(label)
        if label == "年度授权":
            ref = OxmlElement("w:footnoteReference")
            ref.set(qn("w:id"), "1")
            run = p.add_run()
            run.font.superscript = True
            run._r.append(ref)
        doc.add_paragraph(body)
    heading("定标回执")
    doc.add_paragraph("定标栏　待填")
    doc.add_paragraph("异常栏　待填")
    notes = OxmlElement("w:footnotes")
    for i, kind in [("-1", "separator"), ("0", "continuationSeparator"), ("1", None)]:
        el = ET.SubElement(notes, qn("w:footnote"), {qn("w:id"): i})
        r = ET.SubElement(ET.SubElement(el, qn("w:p")), qn("w:r"))
        if kind:
            el.set(qn("w:type"), kind)
            ET.SubElement(r, qn("w:" + kind))
        else:
            ET.SubElement(r, qn("w:footnoteRef"))
            ET.SubElement(r, qn("w:t")).text = " FOOT_SLOT"
    doc.part.relate_to(
        Part(PackURI("/word/footnotes.xml"), CT.WML_FOOTNOTES, ET.tostring(notes), doc.part.package),
        RT.FOOTNOTES,
    )
    doc.save(path)


def raw_templates(root, d):
    config = spec(d)
    save(root / "spec.json", config)
    rt = Path(
        os.environ.get(
            "OFFICE_NODE_ROOT", Path.home() / ".cache/codex-runtimes/codex-primary-runtime/dependencies/node"
        )
    )
    shutil.copyfile(Path(__file__).with_name("native.mjs"), root / "native.mjs")
    (root / "node_modules").symlink_to(rt / "node_modules")
    subprocess.run([rt / "bin/node", "native.mjs"], cwd=root, check=True)
    word(root / "policy.docx")
    return config


NEUTRAL = ("本办法适用于本标段各供应商。", "所有金额均以人民币元记载。")


def encode(parts):
    buf = BytesIO()
    with ZipFile(buf, "w", ZIP_DEFLATED) as z:
        for name, content in parts.items():
            z.writestr(name, content)
    return buf.getvalue()


def unpack(raw):
    with ZipFile(BytesIO(raw)) as z:
        return {n: z.read(n) for n in z.namelist()}


def sheet_package(raw):
    parts = unpack(raw)
    if "docProps/core.xml" not in parts:
        parts["docProps/core.xml"] = (
            b'<cp:coreProperties xmlns:cp="http://schemas.openxmlformats.org/package/2006/metadata/core-properties"/>'
        )
        for name, tag, attrs in [
            (
                "_rels/.rels",
                "Relationship",
                dict(
                    Id="rCore",
                    Target="docProps/core.xml",
                    Type="http://schemas.openxmlformats.org/package/2006/relationships/metadata/core-properties",
                ),
            ),
            (
                "[Content_Types].xml",
                "Override",
                dict(
                    PartName="/docProps/core.xml",
                    ContentType="application/vnd.openxmlformats-package.core-properties+xml",
                ),
            ),
        ]:
            root = ET.fromstring(parts[name])
            ET.SubElement(root, "{" + ET.QName(root).namespace + "}" + tag, **attrs)
            parts[name] = ET.tostring(root)
    for n, v in parts.items():
        if n.startswith("xl/worksheets/sheet") and n.endswith(".xml"):
            root = ET.fromstring(v)
            for cache in root.xpath('//*[local-name()="c"][*[local-name()="f"]]/*[local-name()="v"]'):
                cache.getparent().remove(cache)
            parts[n] = ET.tostring(root, encoding="utf-8")
    return encode(parts)


def line(c):
    code, r, u, st, lo, hi = c
    return f"{code}　{r}　{u}　{st}　{lo} 至 {hi} 元/件"


def assign(parts, name, token, value):
    key = token.encode()
    require(parts[name].count(key) == 1, (name, token))
    parts[name] = parts[name].replace(key, value.encode())


def populate(out, d):
    with TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        cfg = raw_templates(tmp, d)
        doc = unpack((tmp / "policy.docx").read_bytes())
        wb = unpack(sheet_package((tmp / "review.xlsx").read_bytes()))
        ppt = unpack((tmp / "briefing.pptx").read_bytes())
        old = "ppt/slides/charts/embeddings/package.xlsx"
        new = "ppt/embeddings/settlement.xlsx"
        del ppt[old]
        ppt[new] = sheet_package((tmp / "values.xlsx").read_bytes())
        assign(ppt, "ppt/slides/charts/_rels/chart1.xml.rels", old, new)
    (out / "instruction.md").write_text(INSTRUCTION)
    for group, (split, notes) in LAYOUT.items():
        target = out / group
        target.mkdir()
        (target / "instruction.md").write_text(INSTRUCTION)
        a, b, c = doc.copy(), wb.copy(), ppt.copy()
        assign(a, "word/document.xml", "BODY_SLOT", "".join(NEUTRAL) if split else TIER + NET)
        assign(a, "word/footnotes.xml", "FOOT_SLOT", TIER if split else NEUTRAL[0])
        assign(b, "xl/comments1.xml", "LEDGER_SLOT", NET if split else NEUTRAL[1])
        for i, pair in enumerate(cfg["pages"]):
            hidden = []
            for j, item in enumerate(pair):
                visible = []
                for f in d["cert"]:
                    if f[1] == item["request"]:
                        (hidden if notes or f[3] != "正式" else visible).append(line(f))
                require(len(visible) <= 2, "capacity")
                for k, value in enumerate(visible + [""] * (2 - len(visible))):
                    assign(c, f"ppt/slides/slide{i+1}.xml", f"REC_{i}_{j}_{k}", value)
            assign(c, f"ppt/notesSlides/notesSlide{i+1}.xml", f"PAGE_{i}", "\n".join(hidden))
        for filename, parts in [("policy.docx", a), ("review.xlsx", b), ("briefing.pptx", c)]:
            (target / filename).write_bytes(normalized_office_bytes(encode(parts)))
