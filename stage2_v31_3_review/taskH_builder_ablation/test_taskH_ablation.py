"""Replay evidence checks plus adversarial runs through the disk-only referee."""

from evaluate_ablation import ROOT, sha, version, score, scan, save
from openpyxl import Workbook
from pathlib import Path
import re, sys, json, csv, tempfile, itertools, zipfile, ast


def check(test, label):
    if not test:
        raise AssertionError(label)


def fixture(mode):
    with tempfile.TemporaryDirectory() as td:
        folder = Path(td)
        for s in "CKUH":
            w = Workbook()
            ws = w.active
            ws.append(["Revenue", 100, 200, 300])
            ws.append(["Cost", 30, 40, 50])
            ws.append(["Result", "=B1-B2", "=C1-C2", "=D1-D2"])
            ws.append(
                ["Summary", "=B3*2", "=1/C3" if mode == "div" else "=2*C3", "=D3*2"]
            )
            if mode == "flat":
                ws["C3"] = "=160+0*C1+0*C2"
            if s == "C":
                ws["C3"] = None
            if s in "KU":
                ws["C3"] = "=150"
            w.save(folder / (s + ".xlsx"))
        return score(folder)


def negatives():
    div, flat = map(fixture, ["div", "flat"])
    check(
        not div["stable"]
        and all("#DIV/0!" in str(log["errors"].get("C")) for log in div["lo"]),
        "C division",
    )
    check(
        flat["stable"]
        and flat["downstream"]
        and flat["responsive"] == [False] * 4
        and not flat["witness"],
        "constant target",
    )
    w = Workbook()
    w.active.append(["Item", "=B2", 12, "=D2"])
    check(
        scan(w, w, {"Sheet!" + x + "1": 1 for x in "BCD"}) == [["Sheet!C1"]] * 2,
        "preexisting hardcode",
    )
    return dict(division=div, constant=flat, preexisting_detected=True)


def scan_files(out):
    pat = re.compile(
        rb'(?:sk-[A-Za-z0-9_-]{20,}|gh[pousr]_[A-Za-z0-9]{25,}|AKIA[A-Z0-9]{16}|-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----|(?i:Bearer)\s+[\w.\-]{20,}|(?i:api[_-]?key|password|access_token)\s*[:=]\s*["\x27][^"\x27\s]{12,})'
    )
    files = (
        set(ROOT.glob("*.py"))
        | {ROOT / "ablation_frozen_config.json"}
        | {x for x in out.iterdir() if x.suffix in (".json", ".md", ".csv", ".log")}
        | set((out / "private").rglob("*.json"))
        | set((out / "private").rglob("*.xlsx"))
    )
    hits = []
    for p in files:
        if p.suffix == ".xlsx":
            with zipfile.ZipFile(p) as z:
                if any(
                    pat.search(z.read(n))
                    for n in z.namelist()
                    if n.endswith((".xml", ".rels"))
                ):
                    hits.append(p.name)
        elif pat.search(p.read_bytes()):
            hits.append(p.name)
    check(not hits, "credential match " + str(hits))
    return dict(scanned=len(files), hits=hits)


def main(out):
    data = json.loads((out / "taskH_ablation_results.json").read_text())
    cfg = data["config"]
    check(
        cfg == json.loads((ROOT / "ablation_frozen_config.json").read_text())
        and cfg["max_trials"] == 8
        and cfg["seeds"] == [731, 732, 733],
        "config",
    )
    check(data["before"] == data["after"] and data["model_calls"] == 0, "integrity")
    if data["dev"]:
        expected = {f"dev_{i:02}" for i in range(1, 5)}
        check(set(data["before"]) == expected, "dev allowlist")
        for name in expected:
            check(
                sha(
                    (
                        ROOT.parent
                        / "v31_unknown_builder_upgraded"
                        / "private"
                        / (name + ".xlsx")
                    ).read_bytes()
                )
                == data["before"][name],
                "source changed",
            )
    rows = data["rows"]
    grid = set(itertools.product(data["before"], cfg["seeds"], cfg["methods"]))
    check(
        len(rows)
        == len(grid)
        == len({(x["book"], x["seed"], x["method"]) for x in rows} & grid),
        "grid",
    )
    for x in rows:
        f = out / "private" / x["folder"]
        r = x["score"]
        check(
            x["sha"] == data["before"][x["book"]]
            and len(x["attempts"]) <= 8
            and x["seconds"] > 0,
            "budget",
        )
        check(
            {k: v for k, v in x.items() if k != "score"}
            == json.loads((f / "record.json").read_text()),
            "record",
        )
        check(r == json.loads((f / "judge.json").read_text()), "judge evidence")
        check(
            r["raw"] == bool(x.get("files"))
            and r["valid"] == all(r[k] for k in ("stable", "unique", "witness")),
            "validity",
        )
        for s, d in x.get("files", {}).items():
            check(sha((f / (s + ".xlsx")).read_bytes()) == d, "workbook hash")
            if len(s) == 1:
                check(r["digests"][s] == d, "judge input")
        if r["raw"]:
            check(
                r["target"] == x["attempts"][-1]["target"] and len(r["lo"]) == 2,
                "target or cold run",
            )
        if r["matched"]:
            check(r["max_abs"] <= 1e-10 and r["pair_checks"] >= 5, "pair")
    for m, summary in data["summary"].items():
        group = [r["score"] for r in rows if r["method"] == m]
        check(
            all(sum(s[k] for s in group) == n for k, n in summary["counts"].items()),
            "totals",
        )
        check(
            all(
                abs(summary["rates"][k] - n / len(group)) < 1e-12
                for k, n in summary["counts"].items()
            ),
            "rates",
        )
    for node in ast.walk(ast.parse((ROOT / "evaluate_ablation.py").read_text())):
        if isinstance(node, ast.Import):
            check(
                all(n.name in sys.stdlib_module_names for n in node.names),
                "unexpected import",
            )
    imports = [
        n.module or ""
        for n in ast.walk(ast.parse((ROOT / "evaluate_ablation.py").read_text()))
        if isinstance(n, ast.ImportFrom)
    ]
    check(
        all(
            x.split(".")[0] in ("pathlib", "lxml", "openpyxl", "concurrent")
            for x in imports
        ),
        "independent imports",
    )
    key = json.loads((out / "private_blind_audit_key.json").read_text())
    sheet = (out / "blind_manual_audit_sheet.csv").read_text(encoding="utf-8-sig")
    check(
        not re.search(r"M[0-3]|dev_\d", sheet)
        and list(key) == [x[0] for x in list(csv.reader(sheet.splitlines()))[1:]],
        "blind audit",
    )
    result = dict(
        passed=True,
        groups=len(rows),
        lo=version(),
        source_hashes_unchanged=True,
        model_calls=0,
        manual_rows=len(key),
        negative_controls=negatives(),
    )
    result["credentials"] = scan_files(out)
    result["code_hashes"] = {
        p.name: sha(p.read_bytes())
        for p in [*ROOT.glob("*.py"), ROOT / "ablation_frozen_config.json"]
    }
    result["builder_library_hashes"] = {
        p.name: sha(p.read_bytes())
        for p in (ROOT.parent / "v31_unknown_builder_upgraded").glob("*.py")
        if p.stem
        in (
            "engine",
            "graph",
            "build_four_state",
            "build_astar",
            "series_audit",
            "auto_discover",
        )
    }
    save(out / "taskH_selftest.json", result)
    check(scan_files(out)["hits"] == [], "final secret scan")
    print("PASS", len(rows), result["credentials"])


if __name__ == "__main__":
    main(Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT)
