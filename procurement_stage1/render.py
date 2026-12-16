"""LibreOffice PDF verification in a network namespace with loopback only."""

import json
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import unicodedata
import fitz
from .office import line, spec, MAIN, TIER, NET
from .model import require, LAYOUT
from research_archive import digest


def plain(text):
    return "".join(unicodedata.normalize("NFKC", text).split())


def render(root, d, arm):
    output = root / "proof" / arm
    output.mkdir(parents=True)
    files = [(root / arm / f).resolve() for f in ("policy.docx", "briefing.pptx")]
    with TemporaryDirectory() as tmp:
        command = [
            "unshare",
            "-Urn",
            "--",
            "python",
            "-c",
            "import socket,os,sys; n=socket.if_nameindex(); print(n,flush=True); "
            "assert [s for i,s in n]==['lo']; os.execvp('libreoffice',sys.argv[1:])",
            "libreoffice",
            "-env:UserInstallation=" + Path(tmp).as_uri(),
            "--headless",
            "--convert-to",
            "pdf",
            "--outdir",
            str(output.resolve()),
            *map(str, files),
        ]
        proc = subprocess.run(
            command, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=90, check=True
        )
        (output / "conversion.log").write_text(proc.stdout)
    report = {"network": "loopback only", "log": digest(output / "conversion.log"), "pages": []}
    for name in ["briefing", "policy"]:
        path = output / (name + ".pdf")
        report[name + "_pdf"] = digest(path)
        with fitz.open(path) as pdf:
            require(len(pdf) == (4 if name == "briefing" else 1), (arm, name, len(pdf)))
            for i, page in enumerate(pdf):
                text = plain(page.get_text())
                page.get_pixmap(matrix=fitz.Matrix(1, 1), alpha=False).save(output / f"{name}-{i+1}.png")
                visible = []
                if name == "briefing" and i < 3:
                    pair = spec(d)["pages"][i]
                    for item in pair:
                        require(
                            plain(item["title"]) in text and plain(item["subtitle"]) in text,
                            "missing heading",
                        )
                    req = {item["request"] for item in pair}
                    for record in d["cert"]:
                        wanted = not LAYOUT[arm][1] and record[3] == "正式" and record[1] in req
                        require((plain(line(record)) in text) == wanted, (arm, i, record, text))
                        if wanted:
                            boxes = page.search_for(record[0])
                            require(len(boxes) == 1, "record occurrence")
                            box = next(
                                fitz.Rect(ln["bbox"])
                                for block in page.get_text("dict")["blocks"]
                                for ln in block.get("lines", [])
                                if record[0] in "".join(s["text"] for s in ln["spans"])
                            )
                            require(
                                page.rect.contains(box)
                                and all(not box.intersects(fitz.Rect(v["box"])) for v in visible),
                                "record outside page or overlap",
                            )
                            for block in page.get_text("dict")["blocks"]:
                                for ln in block.get("lines", []):
                                    if record[0] not in "".join(s["text"] for s in ln["spans"]):
                                        require(
                                            not box.intersects(fitz.Rect(ln["bbox"])), "other text overlaps"
                                        )
                            require(
                                not any(
                                    box.intersects(b)
                                    for ty, b in page.get_bboxlog()
                                    if ty in ("fill-image", "fill-path")
                                    and fitz.Rect(b).get_area() < page.rect.get_area() * 0.9
                                ),
                                "overlaid graphic",
                            )
                            visible.append(dict(id=record[0], box=list(box), complete=True, clear=True))
                if name == "policy":
                    for clause in (
                        [b for _, b in MAIN if b != "BODY_SLOT"] + [TIER] + ([] if LAYOUT[arm][0] else [NET])
                    ):
                        require(plain(clause) in text, ("policy clause", clause, text))
                report["pages"].append(dict(file=name, page=i + 1, visible=visible))
    require(
        sum(len(p["visible"]) for p in report["pages"])
        == (0 if LAYOUT[arm][1] else sum(r[3] == "正式" for r in d["cert"])),
        "official record count",
    )
    return report
