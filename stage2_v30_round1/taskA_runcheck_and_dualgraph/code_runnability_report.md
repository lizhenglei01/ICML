# 旧代码离线体检

每条命令在同一个新建临时目录内执行。执行包只解出三个 Python 文件。历史入口仅在内存编译，未运行构建、答题、真实交件或归档流程。能复用指可移植的组件，语法通过不能证明端到端可用。完整输出见 code_runnability_audit.json。

|能复用|要改写|暂缓|
|---|---|---|
||1. v33_holdout_bench.py（退出 0）保留读写与重算，移除 PICKS 和 DRIVER 坐标。||
||2. audit34/build.py（退出 0）手选坐标回放须与自动筛选解耦。||
||3. audit39/report.py（退出 0）固定拒绝，接纳统计须用正负夹具重测。||
|4. audit55_grader（退出 0）复用 ZIP 检查和可信投影，另验整件保真与等价重写。|||
|5. v28_aline_clean_builder（退出 0）复用配对与捷径测试，另建保留结构的 A*。|||
||6. v28_bline_dispatch_inputs（退出 0）构建器读取私有目标，限复用隔离打包。||
||7. v28_24slot_live_runner（退出 0）保留三裁判与归档逻辑，移除机器路径和固定清单。||
|8. grade.inspect_zip（退出 0）拒绝带注释的伪包。|||
|||9. worldloom（退出 1）检查当前环境默认导入。|
|10. multifile_reconstruction.evidence_domain_assets（退出 0）须通过项目引入随附 Worldloom 源码。|||
|11. multifile_reconstruction.evidence_graph（退出 0）可复用必要性验证逻辑。|||
|||12. multifile_reconstruction.reasoning_graph_mvp.logic_first.hotel_evidence（退出 0）酒店仅供演示，未验证迁移。|
|13. Worldloom 项目路径与原生读回（退出 0）临时目录运行医疗和体育计数样件。|||
|||14. worldloom distribution（退出 1）仅当前解释器。|
|15. python-docx / python-pptx（退出 0）创建和读回本地样件。|||
|16. LO（退出 0）核对版本。|||
|17. Office → PDF（退出 0）两个样件均须产出 PDF 并含 check。|||
|18. test_design（退出 0）执行包临时副本，纯标准库、合成记录。|||
|19. design（退出 0）执行包临时副本，纯标准库、合成记录。|||
|20. fixture（退出 0）执行包临时副本，纯标准库、合成记录。|||
|21. paired（退出 0）执行包临时副本，纯标准库、合成记录。|||

### 1. v33_holdout_bench.py · 退出 0

```bash
/home/lzl/anaconda3/bin/python -B -c 'from pathlib import Path
for f in ['"'"'/mnt/docker_disk/tmp/data/ICM2027/cfbench/v33_holdout_bench.py'"'"']:
 s=Path(f).read_bytes();compile(s,f,'"'"'exec'"'"');print('"'"'compiled'"'"',f)
 for i,line in enumerate(s.decode().splitlines(),1):
  if any(k in line for k in ['"'"'accepted'"'"','"'"'PICKS ='"'"','"'"'DRIVER ='"'"','"'"'def judge('"'"','"'"'slot.rename(archive)'"'"','"'"'variants_private_gt'"'"']):print(i,line.strip())'
```

```text
compiled /mnt/docker_disk/tmp/data/ICM2027/cfbench/v33_holdout_bench.py
18 PICKS = dict(
38 DRIVER = dict(

```

### 2. audit34/build.py · 退出 0

```bash
/home/lzl/anaconda3/bin/python -B -c 'from pathlib import Path
for f in ['"'"'/mnt/docker_disk/tmp/data/ICM2027/cfbench/audit34/build.py'"'"']:
 s=Path(f).read_bytes();compile(s,f,'"'"'exec'"'"');print('"'"'compiled'"'"',f)
 for i,line in enumerate(s.decode().splitlines(),1):
  if any(k in line for k in ['"'"'accepted'"'"','"'"'PICKS ='"'"','"'"'DRIVER ='"'"','"'"'def judge('"'"','"'"'slot.rename(archive)'"'"','"'"'variants_private_gt'"'"']):print(i,line.strip())'
```

```text
compiled /mnt/docker_disk/tmp/data/ICM2027/cfbench/audit34/build.py

```

### 3. audit39/report.py · 退出 0

```bash
/home/lzl/anaconda3/bin/python -B -c 'from pathlib import Path
for f in ['"'"'/mnt/docker_disk/tmp/data/ICM2027/cfbench/audit39/report.py'"'"']:
 s=Path(f).read_bytes();compile(s,f,'"'"'exec'"'"');print('"'"'compiled'"'"',f)
 for i,line in enumerate(s.decode().splitlines(),1):
  if any(k in line for k in ['"'"'accepted'"'"','"'"'PICKS ='"'"','"'"'DRIVER ='"'"','"'"'def judge('"'"','"'"'slot.rename(archive)'"'"','"'"'variants_private_gt'"'"']):print(i,line.strip())'
```

```text
compiled /mnt/docker_disk/tmp/data/ICM2027/cfbench/audit39/report.py
67 row["accepted"] = False

```

### 4. audit55_grader · 退出 0

```bash
/home/lzl/anaconda3/bin/python -B -c 'from pathlib import Path
for f in ['"'"'/mnt/docker_disk/tmp/data/ICM2027/cfbench/audit55_grader/grade.py'"'"']:
 s=Path(f).read_bytes();compile(s,f,'"'"'exec'"'"');print('"'"'compiled'"'"',f)
 for i,line in enumerate(s.decode().splitlines(),1):
  if any(k in line for k in ['"'"'accepted'"'"','"'"'PICKS ='"'"','"'"'DRIVER ='"'"','"'"'def judge('"'"','"'"'slot.rename(archive)'"'"','"'"'variants_private_gt'"'"']):print(i,line.strip())'
```

```text
compiled /mnt/docker_disk/tmp/data/ICM2027/cfbench/audit55_grader/grade.py

```

### 5. v28_aline_clean_builder · 退出 0

```bash
/home/lzl/anaconda3/bin/python -B -c 'from pathlib import Path
for f in ['"'"'/media/lzl/Lenovo/ICML2027_Paper/stage2_deepening/v28_aline_clean_builder/build_aline_v28.py'"'"', '"'"'/media/lzl/Lenovo/ICML2027_Paper/stage2_deepening/v28_aline_clean_builder/public_parser.py'"'"', '"'"'/media/lzl/Lenovo/ICML2027_Paper/stage2_deepening/v28_aline_clean_builder/shortcut_attacks_v28.py'"'"', '"'"'/media/lzl/Lenovo/ICML2027_Paper/stage2_deepening/v28_aline_clean_builder/test_v28.py'"'"']:
 s=Path(f).read_bytes();compile(s,f,'"'"'exec'"'"');print('"'"'compiled'"'"',f)
 for i,line in enumerate(s.decode().splitlines(),1):
  if any(k in line for k in ['"'"'accepted'"'"','"'"'PICKS ='"'"','"'"'DRIVER ='"'"','"'"'def judge('"'"','"'"'slot.rename(archive)'"'"','"'"'variants_private_gt'"'"']):print(i,line.strip())'
```

```text
compiled /media/lzl/Lenovo/ICML2027_Paper/stage2_deepening/v28_aline_clean_builder/build_aline_v28.py
compiled /media/lzl/Lenovo/ICML2027_Paper/stage2_deepening/v28_aline_clean_builder/public_parser.py
compiled /media/lzl/Lenovo/ICML2027_Paper/stage2_deepening/v28_aline_clean_builder/shortcut_attacks_v28.py
compiled /media/lzl/Lenovo/ICML2027_Paper/stage2_deepening/v28_aline_clean_builder/test_v28.py

```

### 6. v28_bline_dispatch_inputs · 退出 0

```bash
/home/lzl/anaconda3/bin/python -B -c 'from pathlib import Path
for f in ['"'"'/media/lzl/Lenovo/ICML2027_Paper/stage2_deepening/v28_bline_dispatch_inputs/build_bline_dispatch.py'"'"', '"'"'/media/lzl/Lenovo/ICML2027_Paper/stage2_deepening/v28_bline_dispatch_inputs/public_parser.py'"'"', '"'"'/media/lzl/Lenovo/ICML2027_Paper/stage2_deepening/v28_bline_dispatch_inputs/test_bline_dispatch_gates.py'"'"']:
 s=Path(f).read_bytes();compile(s,f,'"'"'exec'"'"');print('"'"'compiled'"'"',f)
 for i,line in enumerate(s.decode().splitlines(),1):
  if any(k in line for k in ['"'"'accepted'"'"','"'"'PICKS ='"'"','"'"'DRIVER ='"'"','"'"'def judge('"'"','"'"'slot.rename(archive)'"'"','"'"'variants_private_gt'"'"']):print(i,line.strip())'
```

```text
compiled /media/lzl/Lenovo/ICML2027_Paper/stage2_deepening/v28_bline_dispatch_inputs/build_bline_dispatch.py
59 (CORE,'core4_16slots',read(CORE/'variants_private_gt.json')),
compiled /media/lzl/Lenovo/ICML2027_Paper/stage2_deepening/v28_bline_dispatch_inputs/public_parser.py
compiled /media/lzl/Lenovo/ICML2027_Paper/stage2_deepening/v28_bline_dispatch_inputs/test_bline_dispatch_gates.py

```

### 7. v28_24slot_live_runner · 退出 0

```bash
/home/lzl/anaconda3/bin/python -B -c 'from pathlib import Path
for f in ['"'"'/media/lzl/Lenovo/ICML2027_Paper/stage2_deepening/v28_24slot_live_runner/audit_live.py'"'"', '"'"'/media/lzl/Lenovo/ICML2027_Paper/stage2_deepening/v28_24slot_live_runner/eval_24slot_three_judges.py'"'"', '"'"'/media/lzl/Lenovo/ICML2027_Paper/stage2_deepening/v28_24slot_live_runner/live_report.py'"'"', '"'"'/media/lzl/Lenovo/ICML2027_Paper/stage2_deepening/v28_24slot_live_runner/lo_probe.py'"'"', '"'"'/media/lzl/Lenovo/ICML2027_Paper/stage2_deepening/v28_24slot_live_runner/prepare_24slot_manifest.py'"'"', '"'"'/media/lzl/Lenovo/ICML2027_Paper/stage2_deepening/v28_24slot_live_runner/run_24slot_pilot.py'"'"', '"'"'/media/lzl/Lenovo/ICML2027_Paper/stage2_deepening/v28_24slot_live_runner/test_24slot_pipeline_offline.py'"'"']:
 s=Path(f).read_bytes();compile(s,f,'"'"'exec'"'"');print('"'"'compiled'"'"',f)
 for i,line in enumerate(s.decode().splitlines(),1):
  if any(k in line for k in ['"'"'accepted'"'"','"'"'PICKS ='"'"','"'"'DRIVER ='"'"','"'"'def judge('"'"','"'"'slot.rename(archive)'"'"','"'"'variants_private_gt'"'"']):print(i,line.strip())'
```

```text
compiled /media/lzl/Lenovo/ICML2027_Paper/stage2_deepening/v28_24slot_live_runner/audit_live.py
compiled /media/lzl/Lenovo/ICML2027_Paper/stage2_deepening/v28_24slot_live_runner/eval_24slot_three_judges.py
105 def judge(root, s):
compiled /media/lzl/Lenovo/ICML2027_Paper/stage2_deepening/v28_24slot_live_runner/live_report.py
compiled /media/lzl/Lenovo/ICML2027_Paper/stage2_deepening/v28_24slot_live_runner/lo_probe.py
compiled /media/lzl/Lenovo/ICML2027_Paper/stage2_deepening/v28_24slot_live_runner/prepare_24slot_manifest.py
compiled /media/lzl/Lenovo/ICML2027_Paper/stage2_deepening/v28_24slot_live_runner/run_24slot_pilot.py
220 slot.rename(archive)
compiled /media/lzl/Lenovo/ICML2027_Paper/stage2_deepening/v28_24slot_live_runner/test_24slot_pipeline_offline.py

```

### 8. grade.inspect_zip · 退出 0

```bash
/home/lzl/anaconda3/bin/python -B -c 'import sys,zipfile
sys.path.insert(0,'"'"'/mnt/docker_disk/tmp/data/ICM2027/cfbench/audit55_grader'"'"')
import grade
with zipfile.ZipFile('"'"'bad.zip'"'"','"'"'w'"'"') as z:z.comment=b'"'"'bad'"'"'
try:grade.inspect_zip('"'"'bad.zip'"'"')
except ValueError as e:assert str(e)=='"'"'package-structure'"'"';print('"'"'rejected'"'"',e)
else:raise AssertionError'
```

```text
rejected package-structure

```

### 9. worldloom · 退出 1

```bash
/home/lzl/anaconda3/bin/python -B -c 'import worldloom as m;print(m.__file__)'
```

```text
Traceback (most recent call last):
  File "<string>", line 1, in <module>
    import worldloom as m;print(m.__file__)
    ^^^^^^^^^^^^^^^^^^^^^
ModuleNotFoundError: No module named 'worldloom'

```

### 10. multifile_reconstruction.evidence_domain_assets · 退出 0

```bash
/home/lzl/anaconda3/bin/python -B -c 'import sys;sys.path.insert(0,'"'"'/mnt/docker_disk/tmp/data/ICM2027'"'"');import multifile_reconstruction.evidence_domain_assets as m;print(m.__file__)'
```

```text
/mnt/docker_disk/tmp/data/ICM2027/multifile_reconstruction/evidence_domain_assets.py

```

### 11. multifile_reconstruction.evidence_graph · 退出 0

```bash
/home/lzl/anaconda3/bin/python -B -c 'import sys;sys.path.insert(0,'"'"'/mnt/docker_disk/tmp/data/ICM2027'"'"');import multifile_reconstruction.evidence_graph as m;print(m.__file__);print(type(m.scenario()))'
```

```text
/mnt/docker_disk/tmp/data/ICM2027/multifile_reconstruction/evidence_graph.py
<class 'dict'>

```

### 12. multifile_reconstruction.reasoning_graph_mvp.logic_first.hotel_evidence · 退出 0

```bash
/home/lzl/anaconda3/bin/python -B -c 'import sys;sys.path.insert(0,'"'"'/mnt/docker_disk/tmp/data/ICM2027'"'"');import multifile_reconstruction.reasoning_graph_mvp.logic_first.hotel_evidence as m;print(m.__file__)'
```

```text
/mnt/docker_disk/tmp/data/ICM2027/multifile_reconstruction/reasoning_graph_mvp/logic_first/hotel_evidence.py

```

### 13. Worldloom 项目路径与原生读回 · 退出 0

```bash
/home/lzl/anaconda3/bin/python -B -c 'import sys;sys.path.insert(0,'"'"'/mnt/docker_disk/tmp/data/ICM2027'"'"');from multifile_reconstruction.evidence_domain_assets import build;import worldloom;print(worldloom.__file__);r=build('"'"'sample'"'"');assert r['"'"'passed'"'"'] and not r['"'"'agent_calls'"'"'];print({k:len(v) for k,v in r['"'"'states'"'"'].items()})'
```

```text
/mnt/docker_disk/tmp/data/ICM2027/三方依赖代码/Worldloom/src/worldloom/__init__.py
{'medical': 3, 'sports': 3}
/home/lzl/anaconda3/lib/python3.13/site-packages/pydantic/_internal/_fields.py:198: UserWarning: Field name "schema" in "Table" shadows an attribute in parent "BaseModel"
  warnings.warn(

```

### 14. worldloom distribution · 退出 1

```bash
/home/lzl/anaconda3/bin/python -B -m pip show worldloom
```

```text
WARNING: Package(s) not found: worldloom

```

### 15. python-docx / python-pptx · 退出 0

```bash
/home/lzl/anaconda3/bin/python -B -c 'import docx,pptx
d=docx.Document();d.add_paragraph('"'"'check'"'"');d.save('"'"'a.docx'"'"');assert docx.Document('"'"'a.docx'"'"').paragraphs[0].text=='"'"'check'"'"'
p=pptx.Presentation();s=p.slides.add_slide(p.slide_layouts[0]);s.shapes.title.text='"'"'check'"'"';p.save('"'"'b.pptx'"'"');assert pptx.Presentation('"'"'b.pptx'"'"').slides[0].shapes.title.text=='"'"'check'"'"'
print(docx.__version__,pptx.__version__)'
```

```text
1.2.0 1.0.2

```

### 16. LO · 退出 0

```bash
libreoffice --version
```

```text
LibreOffice 7.3.7.2 30(Build:2)


```

### 17. Office → PDF · 退出 0

```bash
bash -ec 'libreoffice "-env:UserInstallation=file://$PWD/profile" --headless --convert-to pdf a.docx b.pptx; for p in a.pdf b.pdf; do pdftotext "$p" - | grep check; done'
```

```text
convert /tmp/tmpok6omclk/a.docx -> /tmp/tmpok6omclk/a.pdf using filter : writer_pdf_Export
convert /tmp/tmpok6omclk/b.pptx -> /tmp/tmpok6omclk/b.pdf using filter : impress_pdf_Export
check
check
Warning: failed to launch javaldx - java may not function correctly

```

### 18. test_design · 退出 0

```bash
/home/lzl/anaconda3/bin/python -B -S -m unittest -v test_design
```

```text
test_flat_branch (test_design.Check.test_flat_branch) ... ok
test_no_astar (test_design.Check.test_no_astar) ... ok
test_pair (test_design.Check.test_pair) ... ok
test_power (test_design.Check.test_power) ... ok
test_schedule (test_design.Check.test_schedule) ... ok

----------------------------------------------------------------------
Ran 5 tests in 0.028s

OK

```

### 19. design · 退出 0

```bash
/home/lzl/anaconda3/bin/python -B -S design.py --families 40 --models 2 --out draft40
```

```text
{
  "status": "PLAN_ONLY",
  "family_count": 40,
  "model_count": 2,
  "seed": 20261223,
  "slots": {
    "pilot": 24,
    "core": 640,
    "known_clean": 0,
    "extra_assets": 0,
    "total": 664
  },
  "assumptions": "All B families and paired Astar renderings eligible. Pilot counted separately. No authorization.",
  "exact_two_sided_mcnemar_power": [
    {
      "discordance": 0.4,
      "difference": 0.2,
      "power": 0.4397231834120228
    },
    {
      "discordance": 0.4,
      "difference": 0.3,
      "power": 0.8629984934433724
    },
    {
      "discordance": 0.5,
      "difference": 0.3,
      "power": 0.742330445238805
    }
  ]
}

```

### 20. fixture · 退出 0

```bash
/home/lzl/anaconda3/bin/python -B -S -c 'from test_design import dummy;import json;open('"'"'dummy.jsonl'"'"','"'"'w'"'"').writelines(json.dumps(x)+'"'"'\n'"'"' for x in dummy())'
```

```text

```

### 21. paired · 退出 0

```bash
/home/lzl/anaconda3/bin/python -B -S paired.py dummy.jsonl --primary M1 --n 6 --models 2
```

```text
{
  "families": [
    "P001",
    "P002",
    "P003",
    "P004",
    "P005",
    "P006"
  ],
  "version": "UNIT_TEST",
  "primary": "M1",
  "by_model": {
    "M1": {
      "rates": {
        "B_C": {
          "pass_count": 6,
          "n": 6
        },
        "B_K": {
          "pass_count": 6,
          "n": 6
        },
        "B_U": {
          "pass_count": 0,
          "n": 6
        },
        "B_H": {
          "pass_count": 6,
          "n": 6
        },
        "B_K0": {
          "pass_count": 6,
          "n": 6
        },
        "Astar_C": {
          "pass_count": 6,
          "n": 6
        },
        "Astar_K": {
          "pass_count": 6,
          "n": 6
        },
        "Astar_U": {
          "pass_count": 0,
          "n": 6
        },
        "Astar_H": {
          "pass_count": 6,
          "n": 6
        },
        "Astar_K0": {
          "pass_count": 6,
          "n": 6
        }
      },
      "contrasts": {
        "B_K_minus_U": {
          "n": 6,
          "mean_difference": 1,
          "paired_bootstrap95": [
            1,
            1
          ],
          "constant_sample": true
        },
        "B_C_minus_U": {
          "n": 6,
          "mean_difference": 1,
          "paired_bootstrap95": [
            1,
            1
          ],
          "constant_sample": true
        },
        "B_K0_minus_H": {
          "n": 6,
          "mean_difference": 0,
          "paired_bootstrap95": [
            0,
            0
          ],
          "constant_sample": true
        },
        "Astar_K_minus_U": {
          "n": 6,
          "mean_difference": 1,
          "paired_bootstrap95": [
            1,
            1
          ],
          "constant_sample": true
        },
        "Astar_C_minus_U": {
          "n": 6,
          "mean_difference": 1,
          "paired_bootstrap95": [
            1,
            1
          ],
          "constant_sample": true
        },
        "Astar_K0_minus_H": {
          "n": 6,
          "mean_difference": 0,
          "paired_bootstrap95": [
            0,
            0
          ],
          "constant_sample": true
        },
        "matched_gap_B_minus_Astar": {
          "n": 6
```
