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
    docs = {}

    def load(path):
        if path not in docs:
            doc = desktop.loadComponentFromURL(
                Path(path).as_uri(),
                "_blank",
                0,
                tuple(
                    prop(k, v)
                    for k, v in dict(
                        Hidden=True, MacroExecutionMode=0, UpdateDocMode=0
                    ).items()
                ),
            )
            doc.enableAutomaticCalculation(False)
            docs[path] = doc
        return docs[path]

    @functools.lru_cache(None)
    def address(k):
        sheet, a = k.rsplit("!", 1)
        col, row = re.fullmatch(r"([A-Z]+)([0-9]+)", a).groups()
        j = 0
        for c in col:
            j = j * 26 + ord(c) - 64
        return sheet, int(row), j

    def spans(keys):
        group = []
        ps = pr = pc = None
        for key in sorted(keys, key=address):
            s, r, c = address(key)
            if group and (s, r, c) != (ps, pr, pc + 1):
                yield group
                group = []
            group.append(key)
            ps, pr, pc = s, r, c
        if group:
            yield group

    @functools.lru_cache(None)
    def region(path, start, end):
        sheet, r, c = address(start)
        return (
            load(path)
            .Sheets[sheet]
            .getCellRangeByPosition(c - 1, r - 1, address(end)[2] - 1, r - 1)
        )

    @functools.lru_cache(None)
    def formulas(path, start, end):
        return region(path, start, end).FormulaArray[0]

    results = []
    reference = None
    try:
        for path, edits in request["jobs"]:
            d = load(path)
            old = []
            groups = {}
            for k, v in edits.items():
                category = (
                    (v["source"], bool(v.get("rewrite")))
                    if isinstance(v, dict)
                    else (None, False)
                )
                groups.setdefault(category, []).append(k)
            patches = []
            for (source, rewrite), keys in groups.items():
                for block in spans(keys):
                    bounds = block[0], block[-1]
                    c = region(path, *bounds)
                    old.append((c, c.FormulaArray))
                    if source:
                        vals = formulas(source, *bounds)
                        if rewrite:
                            vals = tuple("=(" + f[1:] + ")+0" for f in vals)
                    else:
                        vals = tuple(
                            edits[k] if isinstance(edits[k], str) else float(edits[k])
                            for k in block
                        )
                    patches.append((c, source or isinstance(vals[0], str), vals))
            for c, is_str, vals in patches:
                if is_str:
                    c.FormulaArray = (vals,)
                else:
                    c.DataArray = (vals,)
            d.calculateAll()
            errors = {}
            digest = []
            values = {}
            for s in d.Sheets:
                name = s.Name
                errors[name] = s.queryFormulaCells(4).getRangeAddressesAsString()
                for a in request["ranges"].get(name, []):
                    rg = s.getCellRangeByName(a)
                    data = rg.DataArray
                    digest.append(
                        tuple(
                            tuple(0.0 if type(x) == float and x == 0 else x for x in row)
                            for row in data
                        )
                    )
                    pos = rg.RangeAddress
                    for k in request["read"]:
                        sheet, r, c = address(k)
                        if (
                            sheet == name
                            and pos.StartRow < r <= pos.EndRow + 1
                            and pos.StartColumn < c <= pos.EndColumn + 1
                        ):
                            values[k] = data[r - 1 - pos.StartRow][c - 1 - pos.StartColumn]
            if any(errors.values()):
                for k in request.get("targets", []):
                    s, a = k.rsplit("!", 1)
                    if s in d.Sheets:
                        cell = d.Sheets[s].getCellRangeByName(a)
                        if cell.Error:
                            values[k] = dict(error=cell.Error, text=cell.String)
            for k in request["read"]:
                if k not in values:
                    s, a = k.rsplit("!", 1)
                    cell = d.Sheets[s].getCellRangeByName(a)
                    if cell.Error:
                        values[k] = dict(error=cell.Error, text=cell.String)
                    elif cell.Type.value == "TEXT":
                        values[k] = cell.String
                    elif cell.Type.value == "EMPTY":
                        values[k] = ""
                    else:
                        v = cell.Value
                        values[k] = 0.0 if v == 0 else v
            nums = {
                (j, r, c): v
                for j, grid in enumerate(digest)
                for r, row in enumerate(grid)
                for c, v in enumerate(row)
                if type(v) in (int, float)
            }
            if reference is None:
                reference = nums
            delta = (
                max((abs(v - reference[k]) for k, v in nums.items() if k in reference), default=0.0)
                if nums.keys() == reference.keys()
                else None
            )
            results.append(
                [values, errors, hashlib.sha256(repr(digest).encode()).hexdigest(), delta]
            )
            for c, f in old:
                c.FormulaArray = f
    finally:
        for d in docs.values():
            try:
                d.close(True)
            except Exception:
                pass
    return results


def main():
    req = json.load(sys.stdin)
    with tempfile.TemporaryDirectory(prefix="p146-lo-") as tmp:
        pipe = "pipe,name=" + uuid.uuid4().hex + ";urp;"
        cmd = [
            "libreoffice",
            "-env:UserInstallation=" + Path(tmp).as_uri(),
            "--headless",
            "--norestore",
            "--nofirststartwizard",
            "--accept=" + pipe,
        ]
        proc = subprocess.Popen(cmd, -1, None, None, subprocess.DEVNULL, subprocess.DEVNULL)
        desktop = None
        try:
            ctx = uno.getComponentContext()
            resolver = ctx.ServiceManager.createInstanceWithContext(
                "com.sun.star.bridge.UnoUrlResolver", ctx
            )
            for _ in range(240):
                try:
                    remote = resolver.resolve("uno:" + pipe + "StarOffice.ComponentContext")
                    break
                except Exception:
                    time.sleep(0.05)
            else:
                raise RuntimeError("LO startup timeout")
            desktop = remote.ServiceManager.createInstanceWithContext(
                "com.sun.star.frame.Desktop", remote
            )
            print(json.dumps(execute(desktop, req), allow_nan=False))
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
