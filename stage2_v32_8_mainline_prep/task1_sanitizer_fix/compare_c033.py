"""Verify all live formula results against input under the same locked engine."""

from verify_replay import *


def check():
    assert os.getenv("V326_OFFLINE")
    i = "C033"
    raw = (M.parent / (i + ".xlsx")).read_bytes()
    assert f.sc.digest(raw) == GH[i]["raw_sha256"]
    clean = normalize(i, {})
    w = f.san.read(raw)
    z = f.san.read(clean)
    redact = prep.cleaner(GH[i]["redactions"])
    keys = [
        (f.san.key(c), redact(f.san.key(c)))
        for c in f.san.cells(w)
        if c.data_type == "f"
    ]
    assert len(keys) == 1395
    assert {
        redact(f.san.key(c)): redact(c.value)
        for c in f.san.cells(w)
        if c.data_type == "f"
    } == {f.san.key(c): c.value for c in f.san.cells(z) if c.data_type == "f"}
    buf = io.BytesIO()
    count = 0
    with zipfile.ZipFile(io.BytesIO(raw)) as src, zipfile.ZipFile(
        buf, "w", zipfile.ZIP_DEFLATED
    ) as out:
        for n in src.namelist():
            b = src.read(n)
            match = re.fullmatch("xl/worksheets/sheet([0-9]+)[.]xml", n)
            if match:
                ws = w.worksheets[int(match[1]) - 1]
                root = ET.fromstring(b)
                for c in root.iter(prep.S + "c"):
                    if ws[c.get("r")].value == "":
                        assert c.get("t") == "s"
                        c.attrib.pop("t")
                        c.remove(c.find(prep.S + "v"))
                        count += 1
                b = ET.tostring(root)
            out.writestr(n, b)
    assert count == 448
    data, log = f.judge.batch(dict(before=raw, blanks=buf.getvalue(), after=clean))
    assert log["exit"] == 0 and log["errors"] == dict(before={}, blanks={}, after={})
    blank_diff = sum(data["before"].get(a) != data["blanks"].get(a) for a, b in keys)
    changes = {
        b: abs(data["before"].get(a) - data["after"].get(b))
        for a, b in keys
        if data["before"].get(a) != data["after"].get(b)
    }
    print(blank_diff, changes)
    f.dump(
        BASE / "formula_audit.json",
        dict(
            formulas=len(keys),
            blank_diff=blank_diff,
            full_roundtrip_diff=changes,
            before=f.sc.digest(raw),
            after=f.sc.digest(clean),
        ),
    )


if __name__ == "__main__":
    check()
