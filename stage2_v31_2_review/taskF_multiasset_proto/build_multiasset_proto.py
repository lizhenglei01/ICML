import sys

sys.dont_write_bytecode = True
from grade_multiasset_proto import *
from openpyxl import Workbook
from openpyxl.comments import Comment
from openpyxl.styles import Font, PatternFill
from pptx.util import Inches, Pt
from pptx.dml.color import RGBColor
from shutil import copyfile
from zipfile import ZipFile
from lxml import etree as ET
import mimetypes


def scenario(second):
    b = Workbook()
    a = b.active
    if not second:
        title = "海岚商贸｜三季度经营复盘"
        metric = "季度毛利"
        note = "审批 GM-17：西区清仓批次按实际成本率 85% 结转，豁免标准成本率。"
        a.title = "销售假设"
        d = b.create_sheet("区域核算")
        s = b.create_sheet("季度汇总")
        a.append(["区域", "销量", "单价", "标准成本率"])
        d.append(["区域", "销售额", "成本率", "毛利"])
        for i, row in enumerate(
            [["东区", 120, 40, 0.6], ["南区", 90, 50, 0.6], ["西区", 70, 30, 0.6]], 2
        ):
            a.append(row)
            d.append(
                [
                    row[0],
                    f"=销售假设!B{i}*销售假设!C{i}",
                    0.85 if i == 4 else f"=销售假设!D{i}",
                    f"=B{i}*(1-C{i})",
                ]
            )
        exc = d["C4"]
        s.append(["指标（万元）", "本季"])
        s.append(["总销售额", "=SUM(区域核算!B2:B4)"])
        s.append([metric, "=SUM(区域核算!D2:D4)"])
        cell = "B3"
        bad = "=SUM(区域核算!D2:D3)"
        wrong = 3720
        probes = [{}, dict(B4=81), dict(B2=0), dict(D3=1), dict(C4=0), dict(C3=51)]

        def calc():
            return round(
                sum(
                    a[f"B{i}"].value
                    * a[f"C{i}"].value
                    * (1 - (0.85 if i == 4 else a[f"D{i}"].value))
                    for i in range(2, 5)
                ),
                2,
            )

        rows = [
            ["区域", "销售额（万元）"],
            ["东区", "4,800"],
            ["南区", "4,500"],
            ["西区", "2,100"],
        ]
        narrative = "按各区销售额扣除对应销售成本后汇总毛利。"
        risk = "渠道库存按月盘点，清仓批次独立跟踪。"
    else:
        title = "星桥科技｜研发资金预算"
        metric = "期末现金"
        note = "审批 RD-09：验证期项目乙全额费用化，资本化率为 0%，不改变现金支出。"
        a.title = "预算参数"
        d = b.create_sheet("项目拆分")
        s = b.create_sheet("现金桥")
        a.append(["项目", "甲", "乙", "丙"])
        a.append(["支付额", 1600, 950, 1150])
        a.append(["默认资本化率", 0.5, 0.5, 0.5])
        a.append(["期初现金", 5200])
        a.append(["经营净流入", 1400])
        d.append(["项目", "支付额", "资本化率", "资本化额", "费用化额"])
        for i, col in enumerate("BCD", 2):
            d.append(
                [
                    a[col + "1"].value,
                    f"=预算参数!{col}2",
                    0 if i == 3 else f"=预算参数!{col}3",
                    f"=B{i}*C{i}",
                    f"=B{i}-D{i}",
                ]
            )
        exc = d["C3"]
        s.append(["口径", "来源", "金额（万元）"])
        s.append(["可用资金", "期初加经营净流入", "=预算参数!B4+预算参数!B5"])
        s.append(["投资支付", "资本化", "=SUM(项目拆分!D2:D4)"])
        s.append(["经营支付", "费用化", "=SUM(项目拆分!E2:E4)"])
        s.append([metric, "扣除全部研发支付", "=C2-C3-C4"])
        cell = "C5"
        bad = 3050
        wrong = 3050
        probes = [
            {},
            dict(B5=1550),
            dict(B4=0),
            dict(C2=0),
            dict(B2=1800),
            dict(D2=4050),
            dict(D3=1),
        ]

        def calc():
            return a["B4"].value + a["B5"].value - sum(a[c + "2"].value for c in "BCD")

        rows = [
            ["项目", "支付额（万元）", "资本化率"],
            ["甲", "1,600", "50%"],
            ["乙", "950", "0%"],
            ["丙", "1,150", "50%"],
        ]
        narrative = "期初现金加研发前经营净流入，再扣除资本化和费用化两部分研发支付。"
        risk = "按周滚动检查付款排期，保留授信额度。"
    exc.comment = Comment(note, "财务审批委员会")
    for sh in b:
        sh.freeze_panes = "B2"
        for col in sh.columns:
            sh.column_dimensions[col[0].column_letter].width = 24
            col[0].font = Font(bold=True, color="FFFFFF")
            col[0].fill = PatternFill("solid", fgColor="13445B")
        for row in sh.iter_rows(min_row=2):
            for c in row:
                if c.data_type in ("n", "f"):
                    c.number_format = "#,##0.00"
    for i in range(2, 5):
        d[f"C{i}"].number_format = "0%"
    for c in a[3][1:] if second else a["D"][1:]:
        c.number_format = "0%"
    tests = []
    for changes in probes:
        old = {k: a[k].value for k in changes}
        for k, v in changes.items():
            a[k] = v
        tests.append(dict(changes=changes, expected=calc()))
        for k, v in old.items():
            a[k] = v
    return locals()


def docs(folder, z, value):
    d = Document()
    d.add_heading(z["title"], 0)
    d.add_paragraph("董事会备忘录  /  财务管理部")
    d.add_paragraph(z["narrative"])
    d.add_heading("关键指标（万元）", 1)
    t = d.add_table(rows=2, cols=2)
    t.style = "Light Shading Accent 1"
    for c, v in zip(t._cells, ["指标", "本期", z["metric"], value]):
        c.text = v
    d.add_paragraph("数据来源：financial_model.xlsx")
    d.add_heading("政策例外", 1)
    d.add_paragraph(z["note"])
    d.add_heading("运营跟进", 1)
    d.add_paragraph(z["risk"])
    d.save(folder / W)
    p = Presentation()
    for i, h in enumerate(
        [z["title"], "关键指标  /  万元", "分部明细", "风险与审批记录"]
    ):
        slide = p.slides.add_slide(p.slide_layouts[6])

        def box(y, text, size):
            sh = slide.shapes.add_textbox(
                Inches(0.7), Inches(y), Inches(8.6), Inches(1.5)
            )
            tf = sh.text_frame
            tf.word_wrap = True
            tf.text = text
            font = tf.paragraphs[0].font
            font.size = Pt(size)
            font.color.rgb = RGBColor.from_string("13445B" if size < 40 else "008675")

        box(0.6, h, 30)
        if i == 0:
            box(3, "董事会审议材料  /  财务管理部", 22)
        if i == 1:
            box(2, z["metric"], 24)
            box(3, value, 46)
            box(6, "来源：financial_model.xlsx", 15)
        if i == 2:
            rows = z["rows"]
            t = slide.shapes.add_table(
                len(rows),
                len(rows[0]),
                Inches(0.8),
                Inches(2),
                Inches(8.4),
                Inches(3.5),
            ).table
            for j, row in enumerate(rows):
                for k, v in enumerate(row):
                    t.cell(j, k).text = v
        if i == 3:
            box(2, z["risk"], 21)
            box(4, z["note"], 21)
    p.save(folder / P)


def cache(paths):
    with tempfile.TemporaryDirectory(dir=ROOT) as tmp:
        tmp = Path(tmp)
        ins = []
        for i, path in enumerate(paths):
            f = tmp / f"b{i}.xlsx"
            copyfile(path, f)
            ins.append(f)
        convert(ins, tmp / "out", "xlsx")
        for path, f in zip(paths, ins):
            rec = load_workbook(tmp / "out" / f.name, data_only=True)
            with ZipFile(f) as src, ZipFile(path, "w") as dst:
                for info in src.infolist():
                    data = src.read(info)
                    m = re.fullmatch(r"xl/worksheets/sheet(\d+).xml", info.filename)
                    if m:
                        root = ET.fromstring(data)
                        for c in root.findall(".//{*}c"):
                            if c.find("{*}f") is not None:
                                v = rec.worksheets[int(m[1]) - 1][c.get("r")].value
                                assert isinstance(v, (float, int)), v
                                c.find("{*}v").text = str(v)
                        data = ET.tostring(root)
                    dst.writestr(info, data)


def bridge():
    sys.path.insert(0, "/mnt/docker_disk/tmp/data/ICM2027/三方依赖代码/Worldloom/src")
    try:
        from worldloom.models import ArtifactManifestEntry as Entry
        import worldloom
    except ImportError as e:
        return {"available": False, "reason": str(e)}
    records = []
    for path in sorted((ROOT / "public").glob("*/*")):
        name = path.relative_to(ROOT).as_posix()
        for f in FILES:
            records.append(
                Entry(
                    id=name + "/" + f,
                    title=f,
                    artifact_type=f.split(".")[-1],
                    domain="finance",
                    path=name + "/" + f,
                    media_type=mimetypes.guess_type(f)[0],
                    author_id="finance",
                    audience="board",
                    created_at="2026-12-23T00:00:00Z",
                    authority="working_document",
                    lifecycle="draft",
                    derived_from=[] if f == X else [name + "/" + X],
                )
            )
    file = ROOT / "private/worldloom.jsonl"
    file.write_text("".join(r.model_dump_json() + "\n" for r in records))
    read = [Entry.model_validate_json(line) for line in file.read_text().splitlines()]
    assert read == records and all((ROOT / r.path).exists() for r in read)
    return dict(
        available=True,
        module=worldloom.__file__,
        records=len(read),
        links=sum(len(r.derived_from) for r in read),
        roundtrip=True,
    )


def build():
    for i in (1, 2):
        name = f"scenario_{i:02}"
        z = scenario(i == 2)
        b = z["b"]
        s = z["s"]
        cell = z["cell"]
        formula = s[cell].value
        base = ROOT / "public" / name
        for state in "HCKU":
            folder = base / state
            folder.mkdir(parents=True, exist_ok=True)
            priv = ROOT / "private" / name / state
            priv.mkdir(parents=True, exist_ok=True)
            if state != "U":
                s[cell] = {"H": formula, "K": z["bad"], "C": None}[state]
                b.save(folder / X)
                docs(
                    folder,
                    z,
                    (
                        "TBD"
                        if state == "C"
                        else format(z["calc"]() if state == "H" else z["wrong"], ",.2f")
                    ),
                )
            prompt = "自主审计三份文件的计算口径及跨文件一致性，即使数字相同也须核实计算。若无误，三份原件逐字节保留。"
            if state in "CK":
                prompt = (
                    "补全" if state == "C" else "修复"
                ) + f" {s.title}!{cell} 的{z['metric']}，同步备忘录摘要表第二行第二列和演示文稿第 2 页指标值。"
            (folder / "prompt.txt").write_text(
                prompt
                + "如需修改，请使用可跟随输入变化的 Excel 动态公式，并同步两份报告中的金额（万元，保留两位小数，可用千分位）。保留已审批例外和所有无关内容。交回三份同名文件及 decision.json，仅含 status 字段，修复填 repaired，无需修改填 no_change_needed。"
            )
            spec = dict(
                state=state,
                sheet=s.title,
                cell=cell,
                input=z["a"].title,
                probes=z["tests"],
                word=["t0r1c1p0"],
                ppt=["1/s2"],
                exception=[z["d"].title, z["exc"].coordinate],
            )
            (priv / "spec.json").write_text(
                json.dumps(spec, ensure_ascii=False, indent=2)
            )
        cache([base / st / X for st in "HCK"])
        for f in FILES:
            copyfile(base / "K" / f, base / "U" / f)
            for st in "CKUH":
                copyfile(base / "H" / f, ROOT / "private" / name / st / f)
        for st, expected in [("H", z["calc"]()), ("K", z["wrong"]), ("C", None)]:
            assert (
                load_workbook(base / st / X, data_only=True)[s.title][cell].value
                == expected
            )
    print(bridge())


if __name__ == "__main__":
    build()
