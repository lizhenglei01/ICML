"""Offline checks on the public evidence. No original workbooks or providers."""

import ast, csv, hashlib, json, py_compile, random, re, runpy, sys, tempfile
from collections import Counter
from pathlib import Path
from types import SimpleNamespace

if not __debug__:
    raise RuntimeError("assertions required")
sys.dont_write_bytecode = True
root = Path(__file__).resolve().parents[1]
A, B, C = sorted(root.glob("task*"))
out = C / "public_results"


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def read(p):
    return json.loads(p.read_text())


def table(p):
    with p.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def integrity():
    pattern = re.compile(
        r"""(?ix)/(?:home|media|mnt|Users|root)/[\w.-]+/|(?:sk-|gh[pousr]_|github_pat_|AIza|AKIA|ya29\.)[\w-]{15,}|Bearer\s+[\w.-]{12,}|-----BEGIN\s+(?:RSA\s+)?PRIVATE\s+KEY|(?:password|api[_-]?key|access_token|secret|token)["']?\s*[:=]\s*["'][^"'\s]{8,}["']|https?://[^/\s]+@|github\.com/[\w.-]+/"""
    )
    hashes = []
    with tempfile.TemporaryDirectory() as tmp:
        for p in sorted(root.rglob("*")):
            assert not p.is_symlink() and not p.name.lower().startswith(
                ("private", "dryrun_", "__pycache__")
            ), p
            if p.is_dir():
                continue
            text = p.read_text()
            assert "\0" not in text and not pattern.search(text), p
            if p == root / "SHA256SUMS.txt":
                continue
            assert p.suffix in {".py", ".md", ".json", ".jsonl", ".csv", ".sh"}, p
            hashes.append(f"{sha(p)}  {p.relative_to(root)}\n")
            if p.suffix == ".py":
                py_compile.compile(
                    str(p), cfile=str(Path(tmp) / "check.pyc"), doraise=True
                )
            if p.suffix == ".json":
                read(p)
    assert (
        "".join(sorted(hashes, key=lambda x: x[66:]))
        == (root / "SHA256SUMS.txt").read_text()
    )
    print("SHA256, text, credentials, paths and compile OK", len(hashes))


def controls():
    # Extract only the synthetic constructors and negative cases, avoiding private imports.
    import openpyxl, io, zipfile

    ns = dict(
        f=SimpleNamespace(openpyxl=openpyxl),
        io=io,
        zipfile=zipfile,
        s=SimpleNamespace(**runpy.run_path(str(A / "sanitizer_v328.py"))),
    )
    tree = ast.parse((A / "controls.py").read_text())
    funcs = {n.name: n for n in tree.body if isinstance(n, ast.FunctionDef)}
    body = funcs["controls"].body
    nodes = [funcs[n] for n in ("book", "inject", "reject")] + [body[0]] + body[2:5]
    exec(compile(ast.Module(nodes, type_ignores=[]), "synthetic", "exec"), ns)
    assert len(ns["negative"]) == 13
    for raw in ns["negative"]:
        ns["reject"](ns["s"].strip_links, raw, {})


def replay():
    d = read(A / "github6_v326_vs_v328_replay.json")
    m = d["summary"]
    rows = d["rows"]
    assert m["mode"] == "preprocessing_fix_dev_replay" and m["families"] == 6
    assert m["terminal_added"] == m["new_openings"] == m["model_calls"] == 0
    assert len(rows) == 12 and all(r["mode"] == m["mode"] for r in rows)
    assert table(A / "github6_v326_vs_v328_replay.csv") == [
        {k: "" if v is None else str(v) for k, v in r.items()} for r in rows
    ]
    evidence = read(A / "regression_summary.json")
    assert set(evidence["dev"]) == {f"dev_0{i}" for i in range(1, 5)}
    for old, new in evidence["dev"].values():
        assert (
            old == new
            and new["slots"] == 8
            and re.fullmatch("[0-9a-f]{64}", new["digest"])
        )
    for step in (1, 2):
        rs = [r for r in rows if r["step"] == step]
        assert len(rs) == 6 and {r["id"] for r in rs} == set(
            "C059 C033 C018 C061 C030 C040".split()
        )
        for ver, n, k in [("v326", 2, 1), ("v328", 3, 2)]:
            assert sum(r[ver + "_entered"] for r in rs) == m[ver + "_entered"] == n
            passed = {r["id"] for r in rs if r[ver + "_status"] == "success"}
            assert len(passed) == m[ver + "_strict"] == k
            assert passed == ({"C061"} if k == 1 else {"C033", "C061"})
        for r in rs:
            if r["id"] in passed:
                assert (
                    r["joint"]
                    and r["slots"] == 8
                    and r["max_error"] == r["H_alarms"] == 0
                    and r["layer"].startswith("strict")
                )
                assert evidence["errors"][r["id"]] == dict(H=[0] * 5, U=[0] * 5)
    controls()
    print(
        "preprocessing_fix_dev_replay 2→3 entrants, 1→2 strict, 2 x 10 zero errors, dev 4/4, rejected 13/13"
    )


def rights():
    d = read(B / "remaining38_rights_audit.json")
    q = read(B / "batch3_application_queue.json")
    m = d["summary"]
    rows = d["rows"]
    reg = read(B / "registry_ids.json")
    old = set(m["previous"])
    new = {r["merged_family_id"] for r in rows}
    assert (
        len(reg) == 70
        and len(set(reg)) == m["total"] == 60
        and old.isdisjoint(new)
        and old | new == set(reg)
    )
    assert (
        len(old) == len(m["previous"]) == 22
        and len(new) == len(rows) == m["families"] == 38
    )
    assert m == q["summary"] and m["workbooks_opened"] == m["model_calls"] == 0
    members = [x for r in rows for x in [r] + r["other_members"]]
    assert len(members) == len({x["candidate_id"] for x in members}) == 43
    assert all(
        x["repo"] == "repo_" + x["candidate_id"]
        and x["readme_summary"] == "[REDACTED]"
        and x["external_model_input"] == x["public_release"] == "hold"
        and x["internal_processing"] == "sealed_pending"
        for x in members
    )
    for r, x in zip(rows, table(B / "remaining38_rights_audit.csv"), strict=True):
        assert json.loads(x.pop("other_members")) == r["other_members"] and x == {
            k: str(v) for k, v in r.items() if k != "other_members"
        }
    assert (
        Counter(r["spdx"] for r in rows)
        == m["spdx_counts"]
        == dict(MIT=3, NOASSERTION=35)
    )
    assert (
        Counter(r["tier"] for r in rows) == m["tiers"]
        and "Batch-3A" not in m["tiers"]
        and not q["Batch-3A"]
    )
    ids = [x["merged_family_id"] for x in q["Batch-3B"]]
    assert (
        ids == ["F063", "F061", "F062"]
        and set(ids) == {r["merged_family_id"] for r in rows if r["tier"] == "Batch-3B"}
        and set(q["excluded"]) == new - set(ids)
    )
    print("22+38=60 MIT 3 NOASSERTION 35 Batch-3A 0 Batch-3B 3 opened/calls 0")


def approval():
    tree = ast.parse((C / "run_24n_coldstart_eval.py").read_text())
    funcs = {n.name: n for n in tree.body if isinstance(n, ast.FunctionDef)}
    # Run only the approval prefix with inert context and no dispatch functions.
    main = funcs["main"]
    main.body = main.body[:4]
    ns = dict(
        args=lambda: SimpleNamespace(mode="live", confirm_live_approval=None),
        context=lambda a: ("hash", range(24), None),
        read=lambda p: {"approved": False},
    )
    exec(
        compile(ast.Module([funcs["need"], main], type_ignores=[]), "gate", "exec"), ns
    )
    try:
        ns["main"]()
    except SystemExit as e:
        assert "requires --confirm-live-approval" in str(e)
    else:
        raise AssertionError("missing approval accepted")
    ns["args"] = lambda: SimpleNamespace(mode="live", confirm_live_approval=True)
    try:
        ns["main"]()
    except ValueError as e:
        assert "approval mismatch" in str(e)
    else:
        raise AssertionError("denied approval accepted")


def harness():
    lock = read(out / "report_lock.json")
    for folder, key in [(C, "code"), (out, "reports")]:
        for name, h in lock[key].items():
            assert Path(name).name == name and sha(folder / name) == h, name
    first, resume = [read(out / (n + ".json")) for n in ("first_run", "resume")]
    assert first["first_digest"] == resume["first_digest"] == lock["archive"]
    assert (
        first["dispatched"] == resume["skipped"] == 24
        and first["skipped"]
        == resume["dispatched"]
        == first["live_attempts"]
        == resume["live_attempts"]
        == 0
    )
    roster = read(out / "roster.json")
    assert roster["mode"] == "dryrun"
    grid = roster["roster"]
    rows = [
        json.loads(x)
        for x in (out / "deidentified_24n_slots.jsonl").read_text().splitlines()
    ]
    assert len(grid) == len(rows) == len({r["slot"] for r in rows}) == 24
    assert {r["slot"] for r in grid} == {r["slot"] for r in rows}
    stats = read(out / "stats.json")
    summary = runpy.run_path(str(C / "main24n.py"))["summary"]
    csvrows = table(out / "main24n_summary.csv")
    assert len(csvrows) == 12 and stats["shuffle_invariant"]
    systems = ["mock_gemini", "mock_openai", "mock_deepseek"]
    for score in [
        "strict_primary_pass",
        "roundtrip_sensitivity_pass",
        "k4_pass",
        "k6_pass",
    ]:
        expected = [8, 7 if score == "roundtrip_sensitivity_pass" else 6, 6]
        result = summary(grid, rows, score)
        assert result == stats["results"][score]
        for system, n in zip(systems, expected):
            (entry,) = [
                r for r in csvrows if r["system"] == system and r["score"] == score
            ]
            assert (
                sum(r[score] for r in rows if r["system"] == system)
                == int(entry["passed_sum"])
                == result["systems"][system]["total"]["sum"]
                == n
            )
            assert int(entry["passed_evaluable"]) == 8
        for seed in range(5):
            random.Random(seed).shuffle(grid)
            random.Random(seed + 10).shuffle(rows)
            assert summary(grid, rows, score) == result
    assert [
        r["delivery_status"]
        for r in rows
        if r["strict_primary_pass"] != r["roundtrip_sensitivity_pass"]
    ] == ["synthetic_tail"]
    approval()
    print(
        "mock strict 8/6/6 sensitivity 8/7/6 resume 24/24 stable shuffle 20/20 live denied attempts 0"
    )


if __name__ == "__main__":
    integrity()
    replay()
    rights()
    harness()
