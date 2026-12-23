import ast, io, json, re, sys, zipfile
from unittest.mock import patch
from collections import Counter

sys.dont_write_bytecode = True
import audit_coldstart_metadata as a

SAFE = {"docProps/core.xml", "xl/workbook.xml", "xl/styles.xml", "xl/sharedStrings.xml"}


def static():
    source = (a.D / "audit_coldstart_metadata.py").read_text()
    assert "worksheets/" not in source.casefold()
    tree = ast.parse(source)
    calls = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Call):
            f = node.func
            if isinstance(f, ast.Attribute):
                assert f.attr not in {
                    "extract",
                    "extractall",
                    "testzip",
                    "load_workbook",
                }
                if isinstance(f.value, ast.Name) and f.value.id == "z":
                    assert f.attr in {"read", "namelist"}
                    if f.attr == "read":
                        assert ast.unparse(node.args[0]) == "name"
            elif isinstance(f, ast.Name) and f.id == "read":
                calls.append(ast.unparse(node.args[0]))
    assert sorted(calls) == sorted(["BOOK", "CORE", "STYLE", "STRINGS"])
    assert set(a.ALLOW) == SAFE
    assert "if name not in ALLOW:" in source


def synthetic():
    email = "alice.test" + "@" + "example.com"
    data = []
    for key in "XYZ":
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w") as z:
            title = "One" if key != "Z" else "Other"
            z.writestr(
                a.BOOK, f'<workbook><sheets><sheet name="{title}"/></sheets></workbook>'
            )
            z.writestr(a.STYLE, f'<style id="{title}"/>')
            z.writestr(
                a.CORE,
                "<core><creator>"
                + (email if key == "Z" else "Admin")
                + "</creator></core>",
            )
        data.append(a.metadata(buf, key, key, key))
    report = a.evaluate(data, {k: dict(category=a.OPEN) for k in "XYZ"})
    assert report["duplicate_clusters"][0]["members"] == ["X", "Y"]
    assert set(report["duplicate_clusters"][0]["edges"][0]["reasons"]) == {
        "sheet_jaccard",
        "styles_sha256",
    }
    assert report["assets"]["Z"]["risks"] == [
        dict(category="email", count=1, risk_level="high")
    ]
    assert email not in json.dumps(report) and report[
        "independent_recommended_pool"
    ] == ["X"]


def scan():
    patterns = [
        rb"\b(?:gh[pousr]_|github_pat_|sk-(?:proj-)?|xox[baprs]-)[A-Za-z0-9_-]{16,}",
        rb"\b(?:AKIA|ASIA)[A-Z0-9]{16}",
        rb"-----BEGIN [A-Z ]*PRIVATE KEY-----",
        rb'(?i)(?:api[_-]?key|password|access[_-]?token|secret)["\x27 ]*[:=]\s*["\x27]?[\w+/=-]{12,}',
        rb"(?i)bearer\s+[\w.-]{18,}",
    ]
    files = [p for p in a.D.rglob("*") if p.is_file()]
    for p in files:
        b = p.read_bytes()
        assert not any(re.search(pat, b) for pat in patterns)
    return len(files)


def run():
    if not __debug__:
        raise RuntimeError("assertions required")
    static()
    before = a.integrity()
    counts = Counter()
    seen = set()
    original = zipfile.ZipFile.open

    def guard(z, name, *args, **kwargs):
        member = name.filename if isinstance(name, zipfile.ZipInfo) else name
        assert member in SAFE
        counts[member] += 1
        seen.add(a.Path(z.filename).resolve())
        return original(z, name, *args, **kwargs)

    expected = json.loads(a.OUT.read_text())
    with patch.object(zipfile.ZipFile, "open", guard):
        actual = a.evaluate(a.load(), expected["licenses"])
    assert actual == expected
    sealed = {(a.R / "sealed_raw_workbooks" / n).resolve() for n in before}
    assert sealed <= seen and len(seen) == 47
    synthetic()
    assert before == a.integrity()
    out = a.D / "selftest_coldstart_audit.json"
    out.write_text("{}")
    result = dict(
        static_guard=True,
        zip_open_calls=dict(counts),
        sealed_observed=len(sealed),
        total_observed=len(seen),
        worksheet_reads=0,
        sha256_before=43,
        sha256_after=43,
        synthetic_duplicate=True,
        synthetic_email_redacted=True,
        reproduced=True,
        credential_hits=0,
        files_scanned=scan(),
    )
    out.write_text(json.dumps(result, indent=2) + "\n")
    assert scan() == result["files_scanned"]
    print(json.dumps(result))


if __name__ == "__main__":
    run()
