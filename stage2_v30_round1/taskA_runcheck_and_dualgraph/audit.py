from pathlib import Path
import tempfile, zipfile, subprocess, json, os, shlex, sys

D = Path("/mnt/docker_disk/tmp/data/ICM2027")
S = Path(__file__).resolve().parent.parent
L = S.parent.parent
out = []


def run(label, col, note, *cmd):
    r = subprocess.run(cmd, cwd=tmp, capture_output=True, text=True)
    out.append(
        dict(
            label=label,
            column=col,
            note=note,
            command=shlex.join(cmd),
            exit=r.returncode,
            stdout=r.stdout,
            stderr=r.stderr,
        )
    )
    print(label, r.returncode, (r.stderr or r.stdout).strip()[-95:])


def py(label, col, note, code):
    run(label, col, note, sys.executable, "-B", "-c", code)


with tempfile.TemporaryDirectory() as tmp:
    for name, col, note in [
        ("v33_holdout_bench.py", 1, "保留读写与重算，移除 PICKS 和 DRIVER 坐标。"),
        ("audit34/build.py", 1, "手选坐标回放须与自动筛选解耦。"),
        ("audit39/report.py", 1, "固定拒绝，接纳统计须用正负夹具重测。"),
        ("audit55_grader", 0, "复用 ZIP 检查和可信投影，另验整件保真与等价重写。"),
        ("v28_aline_clean_builder", 0, "复用配对与捷径测试，另建保留结构的 A*。"),
        ("v28_bline_dispatch_inputs", 1, "构建器读取私有目标，限复用隔离打包。"),
        ("v28_24slot_live_runner", 1, "保留三裁判与归档逻辑，移除机器路径和固定清单。"),
    ]:
        p = S / name if name.startswith("v28") else D / "cfbench" / name
        files = sorted(p.glob("*.py")) if p.is_dir() else [p]
        assert files
        py(
            name,
            col,
            note,
            "from pathlib import Path\nfor f in "
            + repr(list(map(str, files)))
            + ":\n s=Path(f).read_bytes();compile(s,f,'exec');print('compiled',f)\n for i,line in enumerate(s.decode().splitlines(),1):\n  if any(k in line for k in ['accepted','PICKS =','DRIVER =','def judge(','slot.rename(archive)','variants_private_gt']):print(i,line.strip())",
        )
    py(
        "grade.inspect_zip",
        0,
        "拒绝带注释的伪包。",
        f"""import sys,zipfile
sys.path.insert(0,'{D}/cfbench/audit55_grader')
import grade
with zipfile.ZipFile('bad.zip','w') as z:z.comment=b'bad'
try:grade.inspect_zip('bad.zip')
except ValueError as e:assert str(e)=='package-structure';print('rejected',e)
else:raise AssertionError""",
    )
    for mod, col, note in [
        ("worldloom", 2, "检查当前环境默认导入。"),
        (
            "multifile_reconstruction.evidence_domain_assets",
            0,
            "须通过项目引入随附 Worldloom 源码。",
        ),
        ("multifile_reconstruction.evidence_graph", 0, "可复用必要性验证逻辑。"),
        (
            "multifile_reconstruction.reasoning_graph_mvp.logic_first.hotel_evidence",
            2,
            "酒店仅供演示，未验证迁移。",
        ),
    ]:
        py(
            mod,
            col,
            note,
            ("" if mod == "worldloom" else f"import sys;sys.path.insert(0,'{D}');")
            + f"import {mod} as m;print(m.__file__)"
            + (";print(type(m.scenario()))" if mod.endswith("evidence_graph") else ""),
        )
    py(
        "Worldloom 项目路径与原生读回",
        0,
        "临时目录运行医疗和体育计数样件。",
        f"import sys;sys.path.insert(0,'{D}');from multifile_reconstruction.evidence_domain_assets import build;import worldloom;print(worldloom.__file__);r=build('sample');assert r['passed'] and not r['agent_calls'];print({{k:len(v) for k,v in r['states'].items()}})",
    )
    run(
        "worldloom distribution",
        2,
        "仅当前解释器。",
        sys.executable,
        "-B",
        "-m",
        "pip",
        "show",
        "worldloom",
    )
    py(
        "python-docx / python-pptx",
        0,
        "创建和读回本地样件。",
        """import docx,pptx
d=docx.Document();d.add_paragraph('check');d.save('a.docx');assert docx.Document('a.docx').paragraphs[0].text=='check'
p=pptx.Presentation();s=p.slides.add_slide(p.slide_layouts[0]);s.shapes.title.text='check';p.save('b.pptx');assert pptx.Presentation('b.pptx').slides[0].shapes.title.text=='check'
print(docx.__version__,pptx.__version__)""",
    )
    run("LO", 0, "核对版本。", "libreoffice", "--version")
    run(
        "Office → PDF",
        0,
        "两个样件均须产出 PDF 并含 check。",
        "bash",
        "-ec",
        'libreoffice "-env:UserInstallation=file://$PWD/profile" --headless --convert-to pdf a.docx b.pptx; for p in a.pdf b.pdf; do pdftotext "$p" - | grep check; done',
    )
    with zipfile.ZipFile(L / "ICML2027_V3_实验执行包.zip") as z:
        for n in ("test_design.py", "paired.py", "design.py"):
            z.extract(n, tmp)
    for n, args in [
        ("test_design", "-m unittest -v test_design"),
        ("design", "design.py --families 40 --models 2 --out draft40"),
        ("fixture", "-c"),
        ("paired", "paired.py dummy.jsonl --primary M1 --n 6 --models 2"),
    ]:
        run(
            n,
            0,
            "执行包临时副本，纯标准库、合成记录。",
            sys.executable,
            "-B",
            "-S",
            *args.split(),
            *(
                [
                    "from test_design import dummy;import json;open('dummy.jsonl','w').writelines(json.dumps(x)+'\\n' for x in dummy())"
                ]
                if n == "fixture"
                else []
            ),
        )
json.dump(out, open("code_runnability_audit.json", "w"), ensure_ascii=False, indent=2)
with open("code_runnability_report.md", "w") as f:
    print(
        "# 旧代码离线体检\n\n每条命令在同一个新建临时目录内执行。执行包只解出三个 Python 文件。历史入口仅在内存编译，未运行构建、答题、真实交件或归档流程。能复用指可移植的组件，语法通过不能证明端到端可用。完整输出见 code_runnability_audit.json。\n\n|能复用|要改写|暂缓|\n|---|---|---|",
        file=f,
    )
    for i, r in enumerate(out, 1):
        row = [""] * 3
        row[r["column"]] = f"{i}. {r['label']}（退出 {r['exit']}）{r['note']}"
        print("|" + "|".join(row) + "|", file=f)
    for i, r in enumerate(out, 1):
        print(
            f"\n### {i}. {r['label']} · 退出 {r['exit']}\n\n```bash\n{r['command']}\n```\n\n```text\n{(r['stdout']+r['stderr'])[:2200]}\n```",
            file=f,
        )
