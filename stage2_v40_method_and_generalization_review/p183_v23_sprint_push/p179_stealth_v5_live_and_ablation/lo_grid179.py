#!<SYSTEM_BIN>/env python3
"""System Python UNO bridge for LibreOffice 7.3.7.2 deterministic recalculation.

Local pipe transport only; MacroExecutionMode=0, UpdateDocMode=0; isolated UserInstallation.
"""
import functools
import hashlib
import json
import re
import subprocess
import sys
import tempfile
import time
import uuid
from pathlib import Path

import uno
from com.sun.star.beans import PropertyValue


def prop(k, v):
    p = PropertyValue()
    p.Name = k
    p.Value = v
    return p


def execute(desktop, request):
    results = {}
    for key, (path, dims, rounds) in request.items():
        doc = desktop.loadComponentFromURL(
            Path(path).as_uri(),
            "_blank",
            0,
            tuple(
                prop(k, v)
                for k, v in dict(
                    Hidden=True, ReadOnly=True, MacroExecutionMode=0, UpdateDocMode=0
                ).items()
            ),
        )
        assert doc, path
        try:
            doc.enableAutomaticCalculation(False)
            for _ in range(rounds):
                doc.calculateAll()
            assert list(doc.Sheets.ElementNames) == list(dims)
            data = {}
            for sheet, (r, c) in dims.items():
                s = doc.Sheets[sheet]
                errors = s.queryFormulaCells(4).getRangeAddressesAsString()
                if errors:
                    data["#errors#" + sheet] = [[errors]]
                data[sheet] = s.getCellRangeByPosition(0, 0, c - 1, r - 1).DataArray
            results[key] = data
        finally:
            doc.close(True)
    return results


def main():
    req = json.load(sys.stdin)
    with tempfile.TemporaryDirectory(prefix="p179-lo-") as tmp:
        pipe = "pipe,name=" + uuid.uuid4().hex + ";urp;"
        cmd = [
            "libreoffice",
            "-env:UserInstallation=" + Path(tmp).as_uri(),
            "--headless",
            "--norestore",
            "--nofirststartwizard",
            "--accept=" + pipe,
        ]
        proc = subprocess.Popen(
            cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL
        )
        desktop = None
        try:
            ctx = uno.getComponentContext()
            resolver = ctx.ServiceManager.createInstanceWithContext(
                "com.sun.star.bridge.UnoUrlResolver", ctx
            )
            for _ in range(240):
                try:
                    remote = resolver.resolve(
                        "uno:" + pipe + "StarOffice.ComponentContext"
                    )
                    break
                except Exception:
                    time.sleep(0.05)
            else:
                raise RuntimeError("LO startup timeout")
            desktop = remote.ServiceManager.createInstanceWithContext(
                "com.sun.star.frame.Desktop", remote
            )
            json.dump(execute(desktop, req), sys.stdout, allow_nan=False)
        finally:
            if desktop:
                try:
                    desktop.terminate()
                except Exception:
                    pass
            try:
                proc.wait(5)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait()


if __name__ == "__main__":
    main()
