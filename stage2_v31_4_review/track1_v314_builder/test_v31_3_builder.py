"""Run locally with python test_v31_3_builder.py. No remote providers."""

from pathlib import Path
import ast, sys, subprocess, json, re, zipfile, os, hashlib
from openpyxl import load_workbook
from openpyxl.formula.translate import Translator
from openpyxl import Workbook
from control_cases import controls, regression_cases
from series_audit import audit
from independent_blind_audit import review

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "frozen_dev24"


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def put(p, x):
    Path(p).write_text(
        json.dumps(x, ensure_ascii=False, indent=2, allow_nan=False, default=str)
    )


def execute(script, output, *args):
    b = subprocess.check_output([sys.executable, "-B", script, *args])
    Path(output).write_bytes(b)
    return json.loads(b)


def synthetic():
    for vertical in [False, True]:
        for indices in [(0,), (6,), (2, 3), (0, 1), (2, 4), (3,)]:
            w = Workbook()
            s = w.active
            bad = []
            for i in range(7):
                c = s.cell(5 + i if vertical else 5, 5 if vertical else 5 + i)
                a = c.column_letter
                if i in indices and 0 not in indices and 6 not in indices:
                    bad.append("Sheet!" + c.coordinate)
                c.value = (
                    123
                    if i in indices and i % 2 == 0
                    else f"=SUM({a}{c.row-4}:{a}{c.row-(2 if i in indices else 1)})"
                )
            assert (
                audit(w)["h_preexisting_violations"]
                == review(w)["suspects"]
                == sorted(bad)
            )

    def check(w, expected):
        assert audit(w)["h_preexisting_violations"] == review(w)["suspects"] == expected

    w = Workbook()
    s = w.active
    s.title = "S"
    s.append(["t", 1, 2, 3, 4, 5, 6, 7])
    for n in (2, 3):
        s.append([str(n)] + [f"={a}1*{n}" for a in "BCDEFGH"])
    s["E2"] = "=D1*2"
    check(w, ["S!E2"])
    s["E3"] = "=12"
    check(w, ["S!E2", "S!E3"])
    for labels, expected in [
        (("一", "β", "三"), []),
        (("α",) * 3, ["Sheet!D2"]),
        ((None,) * 3, ["Sheet!D2"]),
    ]:
        w = Workbook()
        for i, label in enumerate(labels, 1):
            w.active.append([label, "-", i, 0 if i == 2 else f"=C{i}"])
        check(w, expected)
    w = Workbook()
    w.active.append([1, ".", 3, 4, 5, 6])
    w.active.append(["=A1", 0, "=C1", "=D1*2", "=E1*2", "=F1"])
    check(w, [])
    w.active["B1"] = 2
    check(w, ["Sheet!B2"])
    w = Workbook()
    w.active.append(["=10", 2, "=10"])
    check(w, ["Sheet!B1"])


def independence():
    assert not list(ROOT.rglob("business_rules.py"))
    tree = ast.parse(Path("independent_blind_audit.py").read_text())
    assert not re.search("private|key[.]json", ast.dump(tree), re.I)
    for n in ast.walk(tree):
        names = []
        if isinstance(n, ast.ImportFrom):
            assert n.level == 0
            names = [n.module]
        if isinstance(n, ast.Import):
            names = [a.name for a in n.names]
        for x in names:
            assert x.split(".")[0] in sys.stdlib_module_names | {"openpyxl"}, x
        if isinstance(n, ast.Name):
            assert n.id not in {"__import__", "exec", "eval", "importlib"}
    return True


def label_check():
    labels = set()
    for path in (DATA / "public").glob("*/input.xlsx"):
        for sheet in load_workbook(path):
            labels.update(
                c.value.strip().casefold()
                for c in sheet._cells.values()
                if c.data_type == "s"
                and isinstance(c.value, str)
                and len(c.value.strip()) >= 4
            )
    assert labels
    for filename in [
        "series_audit.py",
        "auto_discover.py",
        "independent_blind_audit.py",
    ]:
        tree = ast.parse(Path(filename).read_text())
        metadata = {
            n.slice
            for n in ast.walk(tree)
            if isinstance(n, ast.Subscript)
            and isinstance(n.value, ast.Name)
            and n.value.id == "m"
            and isinstance(n.slice, ast.Constant)
            and n.slice.value == "target"
        }
        literals = {
            n.value.strip().casefold()
            for n in ast.walk(tree)
            if n not in metadata
            if isinstance(n, ast.Constant) and isinstance(n.value, str)
        }
        assert not labels & literals, (filename, labels & literals)
    return len(labels)


def credentials():
    pattern = re.compile(
        rb'(?i)\b(?:sk-(?:proj-)?[a-z0-9_-]{24,}|AKIA[A-Z0-9]{16}|gh[pousr]_[A-Za-z0-9]{30,}|AIza[\w-]{35}|xox[baprs]-[\w-]{20,}|Bearer\s+[\w.-]{20,}|-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----|(?:api[_-]?key|password|access_token|secret_key)["\x27]?\s*[:=]\s*["\x27][^"\x27\s]{10,})'
    )
    hits = []
    for p in ROOT.rglob("*"):
        if not p.is_file():
            continue
        if pattern.search(p.read_bytes()):
            hits.append(str(p))
        if zipfile.is_zipfile(p):
            with zipfile.ZipFile(p) as z:
                hits.extend(
                    str(p) + "/" + n for n in z.namelist() if pattern.search(z.read(n))
                )
    return hits


def check_xml_pairs(report, roster):
    assert report["roster_sha256"] == roster
    rows = report["pairs"]
    assert len(rows) == 6
    assert {(r["family"], r["source"]) for r in rows} == {
        (f, s) for f in ("dev_01", "dev_02", "dev_04") for s in ("B", "Astar")
    }
    for row in rows:
        assert row["matched_structure"] is True, row
        assert row["unique_signature_locates_U"] is False, row
        assert row["no_H_alarm"] is True, row


def main():
    os.chdir(ROOT)
    assert __debug__
    synthetic()
    repro = execute("repro_b.py", "repro_b_fixed_result.json")
    assert repro["H_builder"] == ["S!E2"] and repro["U_builder"] == ["S!E2", "S!E3"]
    assert independence()
    raw = execute("independent_blind_audit.py", "blind_audit_raw.json", DATA / "public")
    rec = execute("reconcile_blind.py", "blind_audit_reconciliation.json")
    assert rec["matched"] == dict(H=6, U=6)
    gate = execute(
        "gate24.py",
        "gate24_output.json",
        "stage2_v31_2_review",
        DATA,
        "--names",
        DATA / "company_names.json",
    )
    assert gate["slots"] == 24 and len(list((DATA / "public").iterdir())) == 24
    xml = execute(
        "check_xml.py",
        "new_frozen_check_xml.json",
        DATA,
        "--roster",
        gate["roster_sha256"],
    )
    check_xml_pairs(xml, gate["roster_sha256"])
    subprocess.run(
        [sys.executable, "-B", "test_gate24.py", "stage2_v31_2_review"], check=True
    )
    diffs = []
    operators = []
    roots = []
    for family in gate["families"]:
        b = json.loads(Path(family + "_build.json").read_bytes())
        assert (
            b["generated"] == 1 and not b["h_preexisting_violations"] and not b["drift"]
        )
        assert all(x["sha"] == b["source_hash"] for x in b["lo"][:2]) and all(
            x["errors"] == x["exit"] == 0 for x in b["lo"]
        )
        operators.append(b["operator"])
        targets = []
        for version in ["B", "Astar"]:
            d = DATA / "private" / family / version
            roots.append(d)
            m = json.loads((d / "key.json").read_bytes())
            assert m["operator"] == b["operator"]
            assert m["target"] in m["scope"][1:-1]
            w = load_workbook(DATA / m["files"]["H"]["folder"] / "input.xlsx")
            tab, origin = m["target"].rsplit("!", 1)
            t = Translator(w[tab][origin].value, origin=origin)
            i = m["scope"].index(m["target"])
            for j in [i - 1, i + 1]:
                sheet, addr = m["scope"][j].rsplit("!", 1)
                assert sheet == tab and t.translate_formula(addr) == w[tab][addr].value
            targets.append([r[m["target"]] for r in m["reference"]])
            prompt = (DATA / m["files"]["C"]["folder"] / "prompt.txt").read_text()
            assert m["target"] in prompt and m["formula"] not in prompt
        diffs.extend(abs(x - y) for x, y in zip(*targets))
    assert len(diffs) == 15 and max(diffs) <= 1e-10 and len(set(operators)) == 3
    result = dict(
        model_calls=0,
        independent_imports=True,
        checked_labels=label_check(),
        gate=gate,
        xml=xml,
        blind=rec["matched"],
        operators=operators,
        target_abs_differences=diffs,
        regressions=regression_cases(),
        controls={},
    )
    for d in roots:
        r = controls(d)
        print(d, len(r["rows"]), flush=True)
        assert len(r["rows"]) == 32 and all(
            x["expected"] == x["business"] and x["status"] != "stopped"
            for x in r["rows"]
        )
        assert [r["flips"][k]["status"] for k in ["reference", "probes", "zero"]] == [
            "semantic",
            "stopped",
            "semantic",
        ]
        result["controls"][str(d.relative_to(DATA))] = r
    put(
        DATA / "freeze_manifest.json",
        dict(
            version="3.1.4",
            **gate,
            hashes={
                str(p.relative_to(DATA)): sha(p)
                for p in sorted(DATA.rglob("*"))
                if p.is_file() and p.name != "freeze_manifest.json"
            },
            evidence={
                str(p.relative_to(ROOT)): sha(p)
                for p in sorted(ROOT.rglob("*.py"))
                + [
                    ROOT / n
                    for n in [
                        "blind_audit_raw.json",
                        "blind_audit_reconciliation.json",
                        "gate24_output.json",
                        "old_frozen_check_xml.json",
                        "new_frozen_check_xml.json",
                        "repro_b_fixed_result.json",
                    ]
                ]
            },
        ),
    )
    result.update(passed=True, credential_hits=[])
    put("v31_3_builder_selftest.json", result)
    hits = credentials()
    if hits:
        result.update(passed=False, credential_hits=hits)
        put("v31_3_builder_selftest.json", result)
        raise ValueError(hits)
    print("PASS 24 slots, 192 controls")


if __name__ == "__main__":
    main()
