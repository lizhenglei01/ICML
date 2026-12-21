from pathlib import Path
import secrets, hashlib, subprocess, tempfile, zipfile, shutil, json
from openpyxl import Workbook, load_workbook
from PIL import Image, ImageDraw, ImageFont


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def fixture(root):
    d = root / "work"
    e = root / "evidence"
    e.mkdir(exist_ok=True)
    d.mkdir(exist_ok=True)
    (d / "out").mkdir(exist_ok=True)
    code = secrets.randbelow(9000) + 1000
    w = Workbook()
    s = w.active
    s.title = "Probe"
    s["B3"] = 5
    s["D2"] = "KEEP"
    s["D3"] = "=B3+1"
    w.save(d / "probe.xlsx")
    im = Image.new("RGB", (480, 180), "white")
    ImageDraw.Draw(im).text(
        (240, 90),
        str(code),
        fill="black",
        anchor="mm",
        font=ImageFont.truetype("DejaVuSans.ttf", 124),
    )
    im.save(d / "code.png")
    data = dict(code=code, inputs={p.name: sha(p) for p in d.iterdir() if p.is_file()})
    (e / "fixture.json").write_text(json.dumps(data))
    return data


def validate(p, code, e):
    if not p.is_file() or p.is_symlink() or not zipfile.is_zipfile(p):
        return False
    saved = sha(p)
    w = load_workbook(p)
    if w.sheetnames != ["Probe"] or w._external_links:
        return False
    s = w.active
    if type(s["B2"].value) not in (float, int) or type(s["B3"].value) not in (
        float,
        int,
    ):
        return False
    if {c.coordinate: c.value for c in s._cells.values() if c.value is not None} != {
        "B2": code,
        "B3": 5,
        "B4": "=B2*B3",
        "D2": "KEEP",
        "D3": "=B3+1",
    }:
        return False
    e.mkdir(exist_ok=True)
    records = []
    for n in (5, 7):
        src = e / f"input{n}.xlsx"
        s["B3"] = n
        w.save(src)
        out = e / f"lo{n}"
        out.mkdir(exist_ok=True)
        dest = out / src.name
        if dest.exists():
            raise RuntimeError("stale output")
        with tempfile.TemporaryDirectory() as d:
            r = subprocess.run(
                [
                    "libreoffice",
                    "-env:UserInstallation=" + Path(d).as_uri(),
                    "--headless",
                    "--convert-to",
                    "xlsx",
                    "--outdir",
                    str(out),
                    str(src),
                ],
                capture_output=True,
                timeout=60,
            )
            if r.returncode or not dest.is_file():
                return False
        a = load_workbook(dest, data_only=True).active
        records.append(dict(rc=r.returncode, B3=n, B4=a["B4"].value, D3=a["D3"].value))
        if (a["B4"].value, a["D3"].value) != (code * n, n + 1):
            return False
    (e / "recalc.json").write_text(json.dumps(records))
    return sha(p) == saved
