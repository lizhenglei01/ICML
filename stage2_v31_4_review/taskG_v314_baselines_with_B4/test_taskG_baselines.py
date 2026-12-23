"""Audit B3 ExceLint 风格自研启发式复现（heuristic reproduction，非原版 ExceLint 工具） and all other methods."""

import ast, re, zipfile, subprocess, json
from collections import Counter
from prompt_scoped_rule import NAME as B4, solve_scoped
from run_baselines import (
    ROOT,
    DEV,
    grader,
    jobs,
    patch,
    digest,
    NAMES,
    NOTE,
    dump,
    summary,
)


def unit_checks():
    from io import BytesIO
    from openpyxl import Workbook
    from traditional_solvers import solve

    count = 0
    for bad in (6, "=SUM(C1:C2)", "=SUM(B1:B3)", "=SUM(C1:C3)"):
        w = Workbook()
        ws = w.active
        for col in "ABCDE":
            for i in (1, 2, 3):
                ws[col + str(i)] = i
            ws[col + "4"] = f"=SUM({col}1:{col}3)"
        ws["C4"] = bad
        b = BytesIO()
        w.save(b)
        for mode in [1, 2, 3]:
            edits, d = solve(b.getvalue(), "Audit", mode)
            expected = {} if bad == "=SUM(C1:C3)" else {"Sheet!C4": "=SUM(C1:C3)"}
            assert edits == expected, (mode, bad, d)
            count += 1
    w = Workbook()
    ws = w.active
    for col in "ADG":
        ws[col + "1"] = 10
        ws[col + "2"] = f"={col}1*2"
    ws["D2"] = 20
    b = BytesIO()
    w.save(b)
    assert solve(b.getvalue(), "Audit", 2)[0] == {"Sheet!D2": "=D1*2"}
    prompt = "internal consistency both sides row headings single dot"
    for source, expected in [(".", {}), (2, {"Sheet!B2": "=B1"})]:
        w = Workbook()
        w.active.append([1, source, 3])
        w.active.append(["=A1", 0, "=C1"])
        b = BytesIO()
        w.save(b)
        assert solve_scoped(b.getvalue(), prompt)[0] == expected
        count += 1
    for label, expected in [("x", {"Sheet!C2": "=B2"}), ("y", {})]:
        w = Workbook()
        for i, v in enumerate(["x", label, "x"], 1):
            w.active.append([v, i, 0 if i == 2 else f"=B{i}"])
        b = BytesIO()
        w.save(b)
        assert solve_scoped(b.getvalue(), prompt)[0] == expected
        count += 1
    return count + 1


def verify(out, dataset, counts):
    src = ROOT / "traditional_solvers.py"
    r = json.loads((out / "taskG_baseline_results.json").read_bytes())
    assert r["solver_sha"] == digest(src.read_bytes())
    assert r["grader_sha"] == digest((DEV / "grade_v30.py").read_bytes())
    assert (
        "7.3.7.2"
        in r["lo"]
        == subprocess.check_output(["libreoffice", "--version"], text=True).strip()
    )
    expected = {(g, f, s, a): (m, d) for g, f, s, a, m, d in jobs(dataset)}
    assert r["dataset"] == str(dataset)
    if dataset != DEV:
        assert (
            r["roster_sha256"]
            == json.loads((dataset / "freeze_manifest.json").read_bytes())[
                "roster_sha256"
            ]
            == "d1f0f58ecb93e5a7f8f0760418f78b95391e8cb493046f403dea0ce7f0138269"
        )
        assert r["workers"] == 1 and r["B4_solver_sha"] == digest(
            (ROOT / "prompt_scoped_rule.py").read_bytes()
        )
        assert len(r["summary"]) == 10
    assert Counter(k[0] for k in expected) == counts
    if dataset == DEV:
        assert counts == {
            "main": 16,
            "real_independent": 4,
            "synthetic": 6,
        }
    pending = {
        (k, n, i)
        for k in expected
        for n in (NAMES if dataset == DEV else NAMES + [B4])
        if k[0] == "main" or n != NAMES[0]
        for i in range(5 if n == NAMES[0] else 1)
    }
    assert all(l["exit"] == l["errors"] == 0 for l in r["lo_log"])
    hashes = {l["sha"] for l in r["lo_log"]}
    statuses = Counter()
    checked = 0
    for row in r["rows"]:
        k = tuple(row[t] for t in ("group", "family", "source", "arm"))
        pending.remove((k, row["solver"], row["seed"]))
        m, d = expected[k]
        a = k[-1]
        folder = out / row["folder"]
        data = (folder / "output.xlsx").read_bytes()
        assert (
            digest(data) == row["output_sha"]
            and digest((folder / "decision.json").read_bytes()) == row["decision_sha"]
        )
        assert (
            row["input_sha"]
            == m["files"][a]["input_hash"]
            == digest((d / "input.xlsx").read_bytes())
        )
        if dataset != DEV:
            assert (
                row["prompt_sha"]
                == m["files"][a]["prompt_hash"]
                == digest((d / "prompt.txt").read_bytes())
            )
            if row["solver"] == B4:
                blob = (d / "input.xlsx").read_bytes()
                edits, dec = solve_scoped(blob, (d / "prompt.txt").read_text())
                assert dec == json.loads((folder / "decision.json").read_bytes())
                assert (patch(blob, edits) if edits else blob) == data
        checkpoint = json.loads((folder.parent / "scores.json").read_bytes())
        assert row in checkpoint["rows"]
        case_hashes = {v["sha"] for v in checkpoint["lo_log"]}
        assert case_hashes <= hashes
        g = row["grade"]
        statuses[g["status"]] += 1
        assert (
            grader.decision(folder, m, a) == g["decision"]
            and g["decision"]["status"] == "valid"
        )
        assert g["localization_pass"] == g["decision"]["correct"]
        for key in ["strict", "business"]:
            assert g["delivery_" + key] == (
                g["workbook_" + key] and g["localization_pass"]
            )
        if g["status"] == "collateral":
            assert not g["business_preserved"] and not g["business"]
        elif g.get("live") is False:
            assert g["status"] == "semantic" and not g["business"]
        else:
            assert g["scenario_count"] == 5 and len(g["dynamic"]) == 4
            assert {
                digest(data),
                *(digest(patch(data, p)) for p in m["probes"]),
            } <= case_hashes
            checked += 1
    assert not pending
    for key, stats in r["summary"].items():
        assert (
            summary(
                [
                    x
                    for x in r["rows"]
                    if "/".join(x[t] for t in ["group", "source", "solver"]) == key
                ]
            )
            == stats
        )
    return dict(
        grader_sha=r["grader_sha"],
        lo=r["lo"],
        lo_calls=len(r["lo_log"]),
        five_scenario_hash_verified=checked,
        grades=statuses,
        deliveries=len(r["rows"]),
    )


def audit():
    checks = unit_checks()
    runner = ast.parse((ROOT / "run_baselines.py").read_text())
    calls = [ast.unparse(n) for n in ast.walk(runner) if isinstance(n, ast.Call)]
    assert "grader.grade(folder, m, arm, e)" in calls
    assert [s for s in calls if s.startswith("solve(")] == [
        "solve(blob, (d / 'prompt.txt').read_text(), mode, seed)"
    ]
    src = ROOT / "traditional_solvers.py"
    assert [s for s in calls if s.startswith("solve_scoped(")] == [
        "solve_scoped(blob, (d / 'prompt.txt').read_text())"
    ]
    tree = ast.parse(
        src.read_text() + "\n" + (ROOT / "prompt_scoped_rule.py").read_text()
    )
    for node in ast.walk(tree):
        if isinstance(node, ast.Constant) and isinstance(node.value, str):
            assert not re.search(r"private|key\.json|gold", node.value, re.I)
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            for module in (
                [node.module]
                if isinstance(node, ast.ImportFrom)
                else [a.name for a in node.names]
            ):
                assert module.split(".")[0] in {
                    "collections",
                    "io",
                    "math",
                    "random",
                    "re",
                    "openpyxl",
                }
        if isinstance(node, ast.Call):
            assert ast.unparse(node.func).split(".")[-1] not in {
                "open",
                "read_text",
                "read_bytes",
                "exec",
                "eval",
                "getattr",
                "__import__",
                "compile",
                "system",
                "popen",
            }
            if ast.unparse(node.func) == "load_workbook":
                assert ast.unparse(node.args[0]) == "BytesIO(blob)"
    original = verify(ROOT, DEV, dict(main=16, real_independent=4, synthetic=6))
    frozen = ROOT.parent / "v31_3_frozen_dev24" / "frozen_dev24"
    extra = {}
    if (ROOT / "eval_frozen_dev24").exists():
        manifest = json.loads((frozen / "freeze_manifest.json").read_bytes())
        assert manifest["slots"] == 24
        for name, h in manifest["hashes"].items():
            assert digest((frozen / name).read_bytes()) == h
        roster = []
        for path in (frozen / "private").glob("*/*/key.json"):
            key = json.loads(path.read_bytes())
            for arm, meta in key["files"].items():
                public = frozen / meta["folder"]
                roster.append(
                    [
                        key["family"],
                        key["source"],
                        arm,
                        digest((public / "input.xlsx").read_bytes()),
                        digest((public / "prompt.txt").read_bytes()),
                        digest(path.read_bytes()),
                    ]
                )
        assert (
            len(roster) == 24
            and digest(json.dumps(sorted(roster), ensure_ascii=False).encode())
            == manifest["roster_sha256"]
        )
        from itertools import product

        assert {(f, s, a) for _, f, s, a, _, _ in jobs(frozen)} == set(
            product(manifest["families"], ("B", "Astar"), "UH")
        )
        extra = verify(ROOT / "eval_frozen_dev24", frozen, dict(main=12))
        extra.update(
            roster_sha256=manifest["roster_sha256"],
            frozen_manifest_verified=True,
            roster_recomputed=True,
            B4_replayed=12,
            workers=1,
        )
    pattern = re.compile(
        rb'(?:sk-(?:proj-)?[\w-]{25,}|gh[pousr]_[\w]{30,}|AKIA[A-Z0-9]{16}|-----BEGIN [A-Z ]*PRIVATE KEY-----|Bearer\s+[\w.-]{25,}|(?:api[_-]?key|password|secret)\s*[:=]\s*["\x27][^"\x27]{10,})',
        re.I,
    )
    hits = []
    count = 0
    for p in ROOT.rglob("*"):
        if p.suffix not in {".py", ".json", ".md", ".txt", ".log", ".xlsx"}:
            continue
        count += 1
        if p.suffix == ".xlsx":
            with zipfile.ZipFile(p) as z:
                if any(
                    pattern.search(z.read(n))
                    for n in z.namelist()
                    if n.endswith((".xml", ".rels"))
                ):
                    hits.append(str(p))
        elif pattern.search(p.read_bytes()):
            hits.append(str(p))
    assert not hits, hits
    dump(
        ROOT / "taskG_selftest.json",
        dict(
            B3=NOTE,
            passed=True,
            unit_checks=checks,
            model_calls=0,
            solver_ast="B0–B4 allowlisted imports, public workbook bytes and prompt only",
            **original,
            frozen_dev24=extra,
            credential_files=count,
            credential_hits=hits,
        ),
    )


if __name__ == "__main__":
    audit()
