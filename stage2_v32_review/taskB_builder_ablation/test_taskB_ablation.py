import ast, re, hashlib, zipfile, json, sys
from pathlib import Path
import test_judge_v32
from summarize import D, H, read, dump


def isolation():
    allowed = set(sys.stdlib_module_names) | {"openpyxl", "lxml", "locklo"}
    for path in ["evaluate_ablation_v32.py", "locklo.py"]:
        tree = ast.parse((D / path).read_text())
        for node in ast.walk(tree):
            if isinstance(node, (ast.Import, ast.ImportFrom)):
                names = (
                    [node.module]
                    if isinstance(node, ast.ImportFrom)
                    else [a.name for a in node.names]
                )
                assert all(n.split(".")[0] in allowed for n in names), names
            if isinstance(node, ast.Call):
                assert getattr(node.func, "id", "") not in {
                    "exec",
                    "eval",
                    "__import__",
                }


def verify():
    isolation()
    cfg = read(H / "ablation_frozen_config.json")
    for book, digest in cfg["dev_sha256"].items():
        p = H.parent / "v31_unknown_builder_upgraded" / "private" / (book + ".xlsx")
        assert hashlib.sha256(p.read_bytes()).hexdigest() == digest
    assert len(cfg["dev_sha256"]) == 4
    repro = read(D / "pre_fix_repro_H.json")
    assert len(repro) == 5 and all(x["exit"] == 0 for x in repro)
    assert all(json.loads(x["stdout"])["missed_mismatch"] for x in repro[:4])
    assert "7.3.7.2" in repro[1]["stdout"]
    t = read(D / "judge_tests.json")
    assert set(t) == set(
        "second equivalent filled truncated misaligned vanished freeze_const".split()
    )
    assert [k for k, s in t.items() if s["matched"] or s["joint"]] == [
        "freeze_const"
    ] and t["freeze_const"]["joint"]
    assert t["second"]["checks"]["U"][-1][:2] == [70, 71]
    a = read(D / "results.json")
    assert len(a["rows"]) == 72 and a["model_calls"] == 0
    for x in a["rows"]:
        s = a["details"][x["folder"]]
        assert "FileNotFound" not in str(s)
        assert x["joint"] == (x["valid"] and x["matched"])
        if x["matched"]:
            assert all(len(s["checks"][arm]) == 5 for arm in "HU")
            assert s["unique"] and s["astar"]["unique"]
        if x["old_valid"] is not None:
            assert (
                hashlib.sha256(
                    (H / "private" / x["folder"] / "U.xlsx").read_bytes()
                ).hexdigest()
                == x["U"]
            )
    for x in read(H / "taskH_ablation_results.json")["rows"]:
        for tag, digest in (
            x["files"] | x["shared_astar_control"].get("files", {})
        ).items():
            p = next((H / "private" / x["folder"]).rglob(tag + ".xlsx"))
            assert hashlib.sha256(p.read_bytes()).hexdigest() == digest
    assert len(a["details"]) == 75 and len(a["budget"]) == 18
    old = next(s for s in a["summary"] if s["method"] == "M1" and s["judge"] == "old")
    assert old["matched"] == 3 and old["joint"] == 2
    plus = read(D / "plus.json")
    for x, y in zip(plus[::2], plus[1::2]):
        assert x["sequence"] == y["sequence"] and len(x["sequence"]) <= 8
        for z in [x, y]:
            assert [a["target"] for a in z["attempts"]] == z["sequence"][
                : len(z["attempts"])
            ]
    for i in (0, 14, 20):
        folder = D / "private" / ("fixed_extra" + str(i))
        counterpart = D / "private" / plus[i]["folder"]
        assert len(list(folder.glob("*.xlsx"))) == 8
        for path in folder.glob("*.xlsx"):
            assert path.read_bytes() == next(counterpart.rglob(path.name)).read_bytes()
    names = [
        "evaluate_ablation_v32.py",
        "locklo.py",
        "build_plus.py",
        "fixed.py",
        "rescore.py",
        "summarize.py",
        "report.py",
        "test_judge_v32.py",
        "judge_tests.json",
        "summary.csv",
        "summary.json",
        "budget.csv",
        "fixed_M3.csv",
        "runs.csv",
        "results.json",
        "taskB_ablation_v32_report.md",
    ]
    package = D / "taskB_public_review.zip"
    with zipfile.ZipFile(package, "w", zipfile.ZIP_DEFLATED) as z:
        for n in names:
            z.write(D / n, n)
    with zipfile.ZipFile(package) as z:
        assert z.namelist() == names
        checks = [
            rb"manual[_]seed|blind_audit_key|BEGIN [A-Z ]*PRIVATE KEY",
            rb"sk-[a-zA-Z0-9_-]{20,}|gh[pousr]_[A-Za-z0-9]{30,}|AKIA[A-Z0-9]{16}",
            rb'(?i)(api[_-]?key|authorization|password)\s*[:=]\s*["\x27]?[A-Za-z0-9_-]{12,}',
            rb"/(?:media|home)/[^/]+",
        ]
        hits = [n for n in names if any(re.search(q, z.read(n)) for q in checks)]
        assert not hits, hits
    dump(
        "selftest.json",
        dict(
            credential_hits=hits,
            dev_hashes=cfg["dev_sha256"],
            ast_isolation=True,
            tests=len(t),
            public_files=names,
            public_sha256=hashlib.sha256(package.read_bytes()).hexdigest(),
            model_calls=0,
        ),
    )
    print("PASS")


if __name__ == "__main__":
    verify()
