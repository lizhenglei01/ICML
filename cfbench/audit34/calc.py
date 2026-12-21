"""Local Calc only. Run via /usr/bin/python3, no research package on its sys.path."""

import sys, time, json, os, subprocess, tempfile, uuid
from pathlib import Path
import uno


def prop(k, v):
    p = uno.createUnoStruct("com.sun.star.beans.PropertyValue")
    p.Name = k
    p.Value = v
    return p


def main():
    with tempfile.TemporaryDirectory(dir="/dev/shm") as d:
        name = "icml" + uuid.uuid4().hex
        addr = "pipe,name=" + name + ";urp;StarOffice.ComponentContext"
        proc = subprocess.Popen(
            [
                "/usr/bin/libreoffice",
                "-env:UserInstallation=" + Path(d).as_uri(),
                "--headless",
                "--norestore",
                "--nodefault",
                "--nolockcheck",
                "--accept=" + addr,
            ],
            stdout=subprocess.DEVNULL,
        )
        try:
            local = uno.getComponentContext()
            res = local.ServiceManager.createInstanceWithContext(
                "com.sun.star.bridge.UnoUrlResolver", local
            )
            for _ in range(200):
                try:
                    ctx = res.resolve("uno:" + addr)
                    break
                except Exception:
                    time.sleep(0.05)
            desk = ctx.ServiceManager.createInstanceWithContext(
                "com.sun.star.frame.Desktop", ctx
            )
            for line in sys.stdin:
                req = json.loads(line)
                t = time.monotonic()
                doc = desk.loadComponentFromURL(
                    Path(req["src"]).as_uri(),
                    "_blank",
                    0,
                    (
                        prop("Hidden", True),
                        prop("MacroExecutionMode", 0),
                        prop("UpdateDocMode", 0),
                    ),
                )
                doc.enableAutomaticCalculation(False)

                def cell(k):
                    return doc.Sheets.getByName(k[0]).getCellRangeByName(k[1])

                keys = [cell(k) for k in req["keys"]]
                roots = [cell(k) for k in req["roots"]]
                vals = [c.Value for c in roots]

                def read(c):
                    return (
                        "#ERR" + str(c.Error)
                        if c.Error
                        else c.Value if c.Type.value != "TEXT" else c.String
                    )

                out = []
                times = []
                loaded = time.monotonic() - t
                for probe in req["probes"]:
                    t = time.monotonic()
                    for c, v, m in zip(roots, vals, probe):
                        c.Value = v * m
                    doc.calculateAll()
                    out.append([read(c) for c in keys])
                    times.append(time.monotonic() - t)
                doc.close(True)
                print(
                    json.dumps(
                        dict(values=out, load=loaded, seconds=times, initial=vals)
                    ),
                    flush=True,
                )
            desk.terminate()
        finally:
            try:
                proc.wait(timeout=3)
            except subprocess.TimeoutExpired:
                proc.terminate()
                proc.wait(timeout=10)


if __name__ == "__main__":
    main()
