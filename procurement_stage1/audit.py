"""Verify each candidate from its own public files. No scores, prompts or hotel outputs used."""

from itertools import combinations
from io import BytesIO
from zipfile import ZipFile
import re
from docx import Document
from openpyxl import load_workbook
from pptx import Presentation
from lxml import etree as ET
from chart_applicability_metadata import PRIVATE_NAMES, package_metadata, private_tokens_in_office
from guidance_material import HINTS, scan, public_parts
from research_archive import digest, git, read, verify_inventory
from .model import BASE, SOURCE, LAYOUT, RULES, core_pair, solve, independent, require, fingerprint
from .office import TIER, NET, MAIN, NEUTRAL, INSTRUCTION, spec, unpack

BLOCKED = (
    *PRIVATE_NAMES,
    "LEDGER_SLOT",
    "FOOT_SLOT",
    "BODY_SLOT",
    "REC_",
    "PAGE_",
    "P_A",
    "P_B",
    "P_C",
    "P_D",
    "expected.json",
    "graph.json",
    "oracle.json",
    "pre_registration",
    "反事实",
    "求解器",
    "标准答案",
    "枚举输入",
    "风险预测",
)
ARMS = ["p0_4a_effort", "p0_4b_trajectory", "p0_4c_precheck", "p0_4c_ab_cd", "automatic_business_unified"]


def verify_sources(root):
    import json

    checks = {}
    for label in ARMS:
        manifest = json.loads(git("show", BASE + ":experiments/" + label + "/manifest.json"))
        p = root / manifest["run_id"]
        pin = manifest["private_archive"]["inventory_sha256"]
        verify_inventory(p, pin)
        checks[label] = dict(files=len(read(p / "inventory.json")), inventory_sha256=pin)
    return checks


def audit_workbook(raw):
    with ZipFile(BytesIO(raw)) as z:
        count = 0
        for name in z.namelist():
            if name.startswith("xl/worksheets/sheet") and name.endswith(".xml"):
                doc = ET.fromstring(z.read(name))
                require(not doc.xpath('//*[@hidden="1"]'), "hidden data")
                for f in doc.findall(".//{*}f"):
                    count += 1
                    require(f.getparent().find("{*}v") is None, "formula cache")
        w = load_workbook(BytesIO(raw))
        require(all(s.sheet_state == "visible" for s in w) and not w.defined_names, "hidden sheet or name")
        return w, dict(sheets=w.sheetnames, formulas=count, formula_caches=0, hidden_sheets=0)


def extract(folder):
    split, notes = LAYOUT[folder.name]
    prompt = folder / "instruction.md"
    require(prompt.read_text() == INSTRUCTION, "instruction change")
    parts = public_parts(folder, prompt)
    hits = scan(parts)
    require(not hits, hits)
    paths = {f.name: digest(f) for f in folder.iterdir()}
    require(set(paths) == {"policy.docx", "review.xlsx", "briefing.pptx", "instruction.md"}, "extra files")
    meta = {}
    for name in paths.keys() - {"instruction.md"}:
        with ZipFile(folder / name) as z:
            meta[name] = package_metadata(z)
            require(
                meta[name]["pass"] and not private_tokens_in_office(z, BLOCKED), "metadata/private token"
            )
            require(
                not any(b'TargetMode="External"' in z.read(n) for n in z.namelist() if n.endswith(".rels")),
                "external link",
            )
    for name, text in parts.items():
        compact = re.sub(r"[\s\u200b-\u200f\ufeff]", "", "".join(text))
        require(not any(m in compact for m in BLOCKED), ("private marker", name))
    w, xaudit = audit_workbook((folder / "review.xlsx").read_bytes())
    doc = Document(folder / "policy.docx")
    body = [p.text for p in doc.paragraphs]
    with ZipFile(folder / "policy.docx") as z:
        foot = "".join(ET.fromstring(z.read("word/footnotes.xml")).itertext()).strip()
        require(
            len(ET.fromstring(z.read("word/document.xml")).findall(".//{*}footnoteReference")) == 1,
            "footnote reference",
        )
    comment = w["累计流水"]["D3"].comment.text
    fixed = [
        v for h, b in MAIN for v in (h, b if b != "BODY_SLOT" else "".join(NEUTRAL) if split else TIER + NET)
    ]
    require(body[2:] == fixed + ["定标回执", "定标栏　待填", "异常栏　待填"], "published policy or blanks")
    require((foot, comment) == ((TIER, NET) if split else NEUTRAL), "policy slots")
    require(sum(cell.comment is not None for sheet in w for row in sheet for cell in row) == 1, "extra note")

    # Parse workbook values in their native types. All five sheets and every source field are checked.
    def rows(name):
        return list(w[name].values)[3:]

    supp = rows("标段报价")
    src = {
        "suppliers": tuple(dict(supplier_id=s, supplier_category=cat) for s, cat, r, p, c in supp),
        "purchase_orders": tuple(
            dict(order_id=o, order_supplier_id=s, order_amount=v) for o, s, v in rows("采购订单")
        ),
        "delivery_batches": tuple(
            dict(batch_id=b, batch_order_id=o, delivery_delay_days=t, inspection_score=v)
            for b, o, t, v in rows("到货验收")
        ),
    }
    data = dict(
        src=src,
        bids=[[s, r, p, c] for s, cat, r, p, c in supp],
        ledger=[list(r) for r in rows("累计流水")],
        cert=[],
    )
    cfg = spec(data)
    require(
        w.sheetnames == [a[0] for a in cfg["sheets"]] and xaudit["formulas"] == 1, "unexpected sheet/formula"
    )
    for name, title, headers, _, values in cfg["sheets"]:
        sheet = w[name]
        expected = [[title] + [None] * (len(headers) - 1), [None] * len(headers), headers, *values]
        if name == "评标结算":
            expected.append(["总结算（元）", None, None, None, "=SUM(E4:E9)", None])
        require([list(r) for r in sheet.values] == expected, ("extra data or non-empty template", name))
    ppt = Presentation(folder / "briefing.pptx")
    require(len(ppt.slides) == 4, "page count")
    locations = {}
    for i, pair in enumerate(cfg["pages"]):
        slide = ppt.slides[i]
        fields = [s.text for s in slide.shapes if s.has_text_frame]
        for item in pair:
            require(item["title"] in fields and item["subtitle"] in fields, "supplier or quote mismatch")
        for kind, lines in [
            ("text", fields),
            ("notes", slide.notes_slide.notes_text_frame.text.splitlines()),
        ]:
            for text in lines:
                if "HZ-" not in text:
                    continue
                code, r, u, st, lo, to, hi, unit = text.split()
                require(
                    code not in locations
                    and r in [a["request"] for a in pair]
                    and to == "至"
                    and unit == "元/件",
                    "fact source",
                )
                require((kind == "notes") == bool(notes or st != "正式"), "unexpected position")
                locations[code] = [i + 1, kind]
                data["cert"].append([code, r, u, st, int(lo), int(hi)])
    data["cert"].sort()
    last = ppt.slides[3]
    (chart,) = [s.chart for s in last.shapes if s.has_chart]
    (table,) = [s.table for s in last.shapes if s.has_table]
    require(
        [c.label for c in chart.plots[0].categories] == cfg["ids"]
        and list(chart.series[0].values) == [0] * 6,
        "chart prefill",
    )
    require(
        [[c.text for c in row.cells] for row in table.rows][1:] == [[s, "0"] for s in cfg["ids"]],
        "table prefill",
    )
    book, baudit = audit_workbook(chart.part.chart_workbook.xlsx_part.blob)
    require(
        book.sheetnames == ["Chart Data"]
        and list(book.active.values)
        == [("供应商", "结算金额（元）")]
        + [(s, 0) for s in cfg["ids"]]
        + [(None, None), ("来源：采购评审部评标结算台账", None)],
        "embedded prefill",
    )
    return data, dict(
        public_sha256=paths,
        metadata=meta,
        rule_locations=dict(tier="footnote" if split else "body", net="comment" if split else "body"),
        approval_locations=locations,
        review=xaudit,
        embedded=baudit,
        scan=dict(
            text_parts=len(parts),
            patterns=HINTS,
            extra_forbidden=BLOCKED,
            hits=hits,
            counterfactual_tables=0,
            full_sheet_allowlist=True,
            inputs_match_printed_terms=True,
            caveat="扫描覆盖登记模式、预填答案及额外表，不能证明不存在所有潜在语义捷径。",
        ),
    )


def compare(root):
    pairs = {}
    for a, b in combinations(LAYOUT, 2):
        split = LAYOUT[a][0] != LAYOUT[b][0]
        notes = LAYOUT[a][1] != LAYOUT[b][1]
        allowed = {
            "policy.docx": {"word/document.xml", "word/footnotes.xml"} if split else set(),
            "review.xlsx": {"xl/comments1.xml"} if split else set(),
            "briefing.pptx": (
                {
                    f"ppt/{folder}/{name}{i}.xml"
                    for folder, name in [("slides", "slide"), ("notesSlides", "notesSlide")]
                    for i in (1, 2, 3)
                }
                if notes
                else set()
            ),
        }
        changed = {}
        for file, slots in allowed.items():
            x, y = [unpack((root / k / file).read_bytes()) for k in (a, b)]
            require(x.keys() == y.keys(), "member set")
            diff = {key for key in x if x[key] != y[key]}
            require(diff == slots, (a, b, file, diff))
            # Non-text markup, positions and formatting are identical even inside each carrier.
            for key in diff:

                def stripped(payload):
                    xml = ET.fromstring(payload)
                    for el in xml.findall(".//{*}t"):
                        el.text = None
                    return ET.tostring(xml, method="c14n")

                require(stripped(x[key]) == stripped(y[key]), ("non-text change", key))
            changed[file] = dict(changed=sorted(diff), identical_members=len(x) - len(diff))
        pairs[a + "__" + b] = changed
    return pairs


def validate(root, d, g, truth):
    by_arm = {}
    for arm in LAYOUT:
        parsed, checks = extract(root / arm)
        require(parsed == d, "input fields differ from source")
        py, db = core_pair(g, parsed)
        a, b = solve(parsed, py), independent(parsed, db)
        require(a == b == truth, "public readback differs")
        checks.update(
            identical=True,
            core_nodes_checked=len(g["productions"]),
            readback_sha256=fingerprint(parsed),
            python=a,
            sqlite=b,
            expected_sha256=fingerprint(truth),
        )
        by_arm[arm] = checks
    return dict(arms=by_arm, pairwise_zip=compare(root), template_status="unfilled", model_calls=0)
