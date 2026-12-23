import uno, subprocess, tempfile, time, os, json, sys
from com.sun.star.beans import PropertyValue


def prop(k, v):
    return PropertyValue(k, 0, v, 0)


def start():
    global proc, tmp, desktop
    tmp = tempfile.TemporaryDirectory(dir=os.getcwd())
    pipe = "corp" + str(os.getpid())
    proc = subprocess.Popen(
        [
            "soffice",
            "-env:UserInstallation=file://" + tmp.name,
            "--headless",
            "--accept=pipe,name=" + pipe + ";urp;StarOffice.ComponentContext",
        ]
    )
    c = uno.getComponentContext()
    resolver = c.ServiceManager.createInstanceWithContext(
        "com.sun.star.bridge.UnoUrlResolver", c
    )
    for i in range(100):
        try:
            c = resolver.resolve(
                "uno:pipe,name=" + pipe + ";urp;StarOffice.ComponentContext"
            )
            break
        except Exception:
            time.sleep(0.1)
    desktop = c.ServiceManager.createInstanceWithContext(
        "com.sun.star.frame.Desktop", c
    )


def load(p):
    d = desktop.loadComponentFromURL(
        uno.systemPathToFileUrl(os.path.abspath(p)),
        "_blank",
        0,
        (
            prop("Hidden", True),
            prop("MacroExecutionMode", 0),
            prop("UpdateDocMode", 0),
            prop("AsTemplate", True),
        ),
    )
    d.calculateAll()
    return d


def errors(d):
    return [
        s.queryFormulaCells(4).RangeAddressesAsString
        for s in d.Sheets
        if s.queryFormulaCells(4).Count
    ]


def cell(d, t):
    return d.Sheets[t[0]].getCellRangeByName(t[1])


def stop():
    desktop.terminate()
    proc.wait()
    tmp.cleanup()


if __name__ == "__main__":
    start()
    for r in json.load(open("sources.json")):
        d = load(r["copy"])
        c = cell(d, [r["sheet"], r["target"]])
        print(c.Formula, c.Value, r["baseline"], str(errors(d))[:500])
        d.close(True)
    stop()
