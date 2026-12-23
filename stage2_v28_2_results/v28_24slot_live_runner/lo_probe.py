"""Invoked with system Python (python3-uno). One private profile per pair."""

import uno, sys, json, subprocess, time, uuid, tempfile
from pathlib import Path
from com.sun.star.beans import PropertyValue


def prop(name, value):
    p = PropertyValue()
    p.Name, p.Value = name, value
    return p


def measure(desktop, path, sheet, cell, tests):
    doc = desktop.loadComponentFromURL(
        Path(path).resolve().as_uri(),
        "_blank",
        0,
        tuple(
            prop(k, v)
            for k, v in [
                ("Hidden", True),
                ("AsTemplate", True),
                ("MacroExecutionMode", 0),
                ("UpdateDocMode", 0),
            ]
        ),
    )
    if not doc:
        raise RuntimeError("load failed")
    try:

        def at(sh, c):
            return doc.Sheets.getByName(sh).getCellRangeByName(c)

        def read():
            doc.calculateAll()
            if not cell:
                return None
            t = at(sheet, cell)
            return [
                t.Value,
                t.Error,
                t.String if t.Error or t.FormulaResultType.value != "VALUE" else None,
            ]

        base = read()
        errors = {}
        for name in doc.Sheets.ElementNames:
            ranges = (
                doc.Sheets.getByName(name).queryFormulaCells(4).RangeAddressesAsString
            )
            if ranges:
                errors[name] = ranges
        values = []
        for sh, c, v in tests:
            x = at(sh, c)
            old = x.Formula
            x.Value = v
            values.append(read())
            x.Formula = old
        return dict(base=base, errors=errors, values=values)
    finally:
        doc.close(True)


def run(request):
    channel = "pipe,name=p" + uuid.uuid4().hex + ";urp;"
    with tempfile.TemporaryDirectory() as tmp:
        p = subprocess.Popen(
            [
                "libreoffice",
                "-env:UserInstallation=" + Path(tmp).as_uri(),
                "--headless",
                "--norestore",
                "--accept=" + channel + "StarOffice.ComponentContext",
            ],
            stdout=subprocess.DEVNULL,
        )
        try:
            local = uno.getComponentContext()
            resolver = local.ServiceManager.createInstanceWithContext(
                "com.sun.star.bridge.UnoUrlResolver", local
            )
            for _ in range(300):
                try:
                    ctx = resolver.resolve(
                        "uno:" + channel + "StarOffice.ComponentContext"
                    )
                    break
                except Exception:
                    time.sleep(0.05)
            else:
                raise RuntimeError("LO startup")
            desk = ctx.ServiceManager.createInstanceWithContext(
                "com.sun.star.frame.Desktop", ctx
            )
            result = [measure(desk, path, *request[1:]) for path in request[0]]
            desk.terminate()
            return result
        finally:
            try:
                p.wait(3)
            except subprocess.TimeoutExpired:
                p.kill()
                p.wait()


if __name__ == "__main__":
    print(json.dumps(run(json.load(sys.stdin)), allow_nan=False))
