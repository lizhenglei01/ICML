import sys, os, time, tempfile, subprocess, contextlib
from pathlib import Path

sys.path.append("/usr/lib/python3/dist-packages")
import uno
from com.sun.star.beans import PropertyValue


@contextlib.contextmanager
def office():
    with tempfile.TemporaryDirectory() as tmp:
        pipe = "pipe,name=calib" + str(os.getpid()) + ";urp;"
        p = subprocess.Popen(
            [
                "libreoffice",
                "-env:UserInstallation=" + Path(tmp).as_uri(),
                "--headless",
                "--accept=" + pipe + "StarOffice.ComponentContext",
            ]
        )
        try:
            local = uno.getComponentContext()
            resolve = local.ServiceManager.createInstanceWithContext(
                "com.sun.star.bridge.UnoUrlResolver", local
            )
            for i in range(100):
                try:
                    ctx = resolve.resolve("uno:" + pipe + "StarOffice.ComponentContext")
                    break
                except Exception as e:
                    time.sleep(0.1)
            desktop = ctx.ServiceManager.createInstanceWithContext(
                "com.sun.star.frame.Desktop", ctx
            )
            yield desktop
            desktop.terminate()
        finally:
            try:
                p.wait(timeout=3)
            except subprocess.TimeoutExpired:
                p.terminate()
                p.wait()


@contextlib.contextmanager
def book(desktop, path, sheet):
    props = tuple(
        PropertyValue(k, 0, v, 0)
        for k, v in [("Hidden", True), ("MacroExecutionMode", 0), ("UpdateDocMode", 0)]
    )
    doc = desktop.loadComponentFromURL(
        Path(path).resolve().as_uri(), "_blank", 0, props
    )
    try:
        doc.calculateAll()
        yield doc, doc.Sheets.getByName(sheet).getCellRangeByName
    finally:
        doc.close(True)


def val(cell):
    assert not cell.Error, (cell.Formula, cell.Error)
    return cell.Value
