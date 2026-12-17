"""Loopback-only soffice with throwaway profiles. Compare PDF text, clip and line geometry."""

from pathlib import Path
from tempfile import TemporaryDirectory
import sys, subprocess, shutil
from concurrent.futures import ThreadPoolExecutor
from collections import defaultdict
import fitz
from openpyxl import load_workbook
from procurement_stage1.render import plain
from procurement_stage2.grade import override
from .office import ROOT, FILES, XLS, readback, policy, record, check, digest, write
from .model import solve


def convert(files, out, fmt):
    with TemporaryDirectory() as td:
        cmd = [
            "unshare",
            "-Urn",
            "--",
            sys.executable,
            "-c",
            "import socket,os,sys; n=socket.if_nameindex(); print(n,flush=True); assert [k for i,k in n]==['lo']; os.execvp('libreoffice',sys.argv[1:])",
            "libreoffice",
            "-env:UserInstallation=" + Path(td).as_uri(),
            "--headless",
            "--convert-to",
            fmt,
            "--outdir",
            str(out.resolve()),
            *map(str, files),
        ]
        r = subprocess.run(cmd, capture_output=True, text=True, check=True, timeout=150)
        check("[(1, 'lo')]" in r.stdout, r.stdout)
        return r.stdout + r.stderr


def inspect(path, required):
    report = []
    with fitz.open(path) as pdf:
        check(len(pdf) == len(required), (path, len(pdf)))
        for page, want in zip(pdf, required):
            visible = plain(page.get_text())
            missing = [str(s) for s in want if plain(str(s)) not in visible]
            lines = [
                fitz.Rect(l["bbox"])
                for b in page.get_text("dict")["blocks"]
                for l in b.get("lines", [])
                if any(s["text"].strip() for s in l["spans"])
            ]
            outside = [list(x) for x in lines if not page.rect.contains(x)]
            overlap = [
                (list(x), list(y))
                for i, x in enumerate(lines)
                for y in lines[:i]
                if (x & y).get_area() > 0.28 * min(x.get_area(), y.get_area())
            ]
            check(
                not (missing or outside or overlap),
                (path, page.number, missing, outside, overlap[:1], visible[:200]),
            )
            report.append(
                dict(
                    page=page.number + 1,
                    text_boxes=len(lines),
                    checked=len(want),
                    missing=missing,
                    outside=outside,
                    overlap=overlap,
                )
            )
    return dict(pdf_sha256=digest(path), pages=report)


def proof(f):
    out = f.parent / "proof"
    out.mkdir(exist_ok=True)
    log = convert([f / k for k in FILES if k != XLS], out, "pdf")
    log += convert(
        [f / XLS],
        out,
        'pdf:calc_pdf_Export:{"SinglePageSheets":{"type":"boolean","value":"true"}}',
    )
    data = readback(f)
    actual = solve(data)
    w = load_workbook(f / XLS)
    expectations = {
        "policy": [policy(data["theme"])],
        "briefing": [[record(data["claims"][1]), *[r[0] for r in data["rows"]]]],
        "review": [
            [
                c.value
                for row in s
                for c in row
                if c.value != None and c.data_type != "f"
            ]
            for s in w
        ],
    }
    native = {k: inspect(out / (k + ".pdf"), v) for k, v in expectations.items()}
    calc = {}
    with TemporaryDirectory() as td:
        inp = Path(td)
        editable = [i for i, r in enumerate(data["rows"], 4) if r[1] != "已结"]
        filled = {
            f"C{i}": actual["rows"][r[0]][1] for i, r in enumerate(data["rows"], 4)
        }
        variants = {
            "original": {},
            "reference": filled,
            "change1": {**filled, f"C{editable[0]}": filled[f"C{editable[0]}"] + 13},
            "change2": {**filled, f"C{editable[-1]}": filled[f"C{editable[-1]}"] + 31},
        }
        for k, v in variants.items():
            src = (f / XLS).read_bytes()
            (inp / (k + ".xlsx")).write_bytes(override(src, v) if v else src)
        log += convert(sorted(inp.glob("*.xlsx")), out, "xlsx")
        for k in variants:
            p = out / (k + ".xlsx")
            sheet = load_workbook(p, data_only=True).worksheets[0]
            got = sheet["C10"].value
            want = (
                sum(variants[k].values())
                if k != "original"
                else next(r[-1] for r in data["rows"] if r[1] == "已结")
            )
            check(want == got, (k, got, want))
            calc[k] = dict(
                file_sha256=digest(p), input=variants[k], expected=want, observed=got
            )
    (out / "libreoffice.log").write_text(log)
    res = dict(
        render=native,
        recalc=calc,
        network="unshare -Urn, lo only",
        log=digest(out / "libreoffice.log"),
    )
    write(out / "check.json", res)
    return str(f.parent.relative_to(ROOT)), res


if __name__ == "__main__":
    with ThreadPoolExecutor(max_workers=5) as pool:
        report = dict(pool.map(proof, sorted((ROOT / "cases").glob("*/*/public"))))
    check(len(report) == 40, "count")
    write(ROOT / "post/render.json", report)
