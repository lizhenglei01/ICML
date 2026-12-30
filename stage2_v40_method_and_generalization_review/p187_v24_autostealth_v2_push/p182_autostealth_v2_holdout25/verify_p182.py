# REVIEW_PYTHON_ENTRY
"""Read-only checks. Never call the generator, edit a workbook on disk, or reseal data."""
import sys

sys.dont_write_bytecode = True
if not __debug__:
    raise RuntimeError("Do not disable assertions")
import ast, re, json, zipfile, subprocess, warnings
from pathlib import Path
from collections import Counter
from lxml import etree as ET
import run_p182_eval as e

D = e.D
CODE = "6e0f51ce3ecccf8ac7d56f677add319a54d82a10788db09ce2474765f2dfb2ff"
TASK = "4cb38b85ad15e35b91060d4d344e4c6c338fc79f44c94886ecb706f6651ce6e4"
LOCK = "446f488d2e6229e75d7f593e3d25cb16bf1810507a4f31a5ab739114ac93e679"
assert (
    e.sha(e.ENGINE) == CODE
    and e.sha(D / "TASK.md") == TASK
    and e.sha(D / e.SETS["dev_25_recheck"]) == LOCK
    and e.sha(D / e.SETS["holdout_25_v2"])
    == "b9ccc8e5391d45b12a3e46e795c960927039df6c9c31e328492fe52a1a00e226"
    and e.sha(D / "run_p182_eval.py")
    == "4735abc310f4e949dece1e9531e4d68e397536065ff4e85830625cebb8ac2f76"
)
import auto_stealth_3l_v2 as a

warnings.filterwarnings("ignore", category=UserWarning, module="openpyxl.*")


def static_audit(inputs):
    src = e.ENGINE.read_text()
    tree = ast.parse(src)
    nodes = list(ast.walk(tree))
    literals = {
        n.value
        for n in nodes
        if isinstance(n, ast.Constant) and isinstance(n.value, str)
    }
    sheets = set()
    for x in inputs:
        path = Path(x["path"])
        assert path.stem.casefold() not in src.casefold()
        assert not re.search(r"(?<!\w)" + re.escape(x["id"]) + r"(?!\w)", src, re.I)
        assert x["sha256"] not in src and x["repo"].casefold() not in src.casefold()
        with zipfile.ZipFile(path) as z:
            sheets.update(
                s.get("name")
                for s in ET.fromstring(z.read("xl/workbook.xml")).iter("{*}sheet")
            )
    # A worksheet may share its name with a diagnostic key or a numeric string.
    # Verify every such literal at the AST use site, including case variants.
    parents = {child: n for n in nodes for child in ast.iter_child_nodes(n)}
    sheetfold = {s.casefold() for s in sheets}
    for n in nodes:
        if (
            not isinstance(n, ast.Constant)
            or not isinstance(n.value, str)
            or n.value.casefold() not in sheetfold
        ):
            continue
        parent = parents[n]
        if n.value == "1":
            assert (
                isinstance(parent, ast.keyword) and parent.arg == "MAX_CONCURRENCY"
            ) or (
                isinstance(parent, ast.Tuple) and "BALANCED" in ast.literal_eval(parent)
            )
            continue
        if isinstance(parent, ast.Tuple):
            assert ast.literal_eval(parent) == ("blocks", "checks", "boxes")
            continue
        if isinstance(parent, ast.Compare):
            assert (
                n.value == "inputs"
                and isinstance(parent.left, ast.Name)
                and parent.left.id == "k"
                and isinstance(parent.ops[0], ast.NotEq)
            )
            continue
        assert isinstance(parent, ast.Subscript) and parent.slice is n
        target = parent.value
        if isinstance(target, ast.Subscript):
            assert (
                n.value == "base"
                and isinstance(target.value, ast.Name)
                and target.value.id == "drive"
            )
        else:
            assert isinstance(target, ast.Name)
            assert (
                target.id
                in {
                    "sensitivity": {"rec"},
                    "target": {"rec"},
                    "checks": {"log"},
                    "inputs": {"stress", "light", "strong", "obj", "q"},
                    "base": {"c"},
                }[n.value]
            )
    assert not re.search(r"\b(?:B\d+_\d+|[VENGM]\d{2,})\b", src, re.I)
    cell = r"(?<![\w])\$?[a-z]{1,3}\$?[1-9]\d{0,6}(?![\w])"
    assert set(re.findall(cell, src, re.I)) <= {"sha256", "w3"}
    for s in literals:
        assert not re.search(cell, s, re.I) or s in ("sha256", "http://www.w3.org/")
        assert "!" not in s or s == "!"
        assert not s.lower().endswith(".xlsx") or s in {
            ".xlsx",
            "input.xlsx",
            "gold.xlsx",
        }
    assert {"--inputs", "--out"} <= literals
    parents = {child: n for n in nodes for child in ast.iter_child_nodes(n)}

    def func(n):
        while n in parents:
            n = parents[n]
            if isinstance(n, ast.FunctionDef):
                return n.name

    allow = set(
        "os sys subprocess uuid time json tempfile re signal select math hashlib zipfile io datetime argparse traceback pathlib collections concurrent uno com openpyxl lxml".split()
    )
    for n in nodes:
        if isinstance(n, ast.Import):
            assert {p.name.split(".")[0] for p in n.names} <= allow
        if isinstance(n, ast.ImportFrom):
            assert n.module.split(".")[0] in allow
        if isinstance(n, ast.Call) and isinstance(n.func, ast.Name):
            assert n.func.id not in {"exec", "eval", "__import__", "compile"}
        if isinstance(n, ast.Dict) and n.keys:
            if func(n) == "inputs":
                assert ast.literal_eval(n.keys[0]) == "path" and len(n.keys) == 1
            else:
                assert (
                    func(n) in ("solve", "freeze")
                    and all(k is None or isinstance(k, ast.Name) for k in n.keys)
                    and all(not isinstance(v, ast.Constant) for v in n.values)
                )
        if isinstance(n, (ast.Tuple, ast.Set, ast.List)) and n.elts:
            try:
                seq = ast.literal_eval(n)
            except (ValueError, TypeError):
                continue
            if all(isinstance(v, (int, float)) for v in seq) and len(seq) > 2:
                assert (func(n), tuple(seq)) in {
                    ("bounds", (0, 1, -1)),
                    ("solve", (1, 0.75, 0.5, 0.25)),
                    ("replay", (3, 2, 1, 0)),
                }
        if (
            isinstance(n, ast.Call)
            and isinstance(n.func, ast.Name)
            and n.func.id == "dict"
        ):
            assert all(
                not isinstance(v.value, (ast.List, ast.Tuple, ast.Dict))
                or not getattr(v.value, "elts", getattr(v.value, "keys", []))
                or (
                    v.arg is None
                    and isinstance(v.value, ast.Dict)
                    and all(isinstance(k, ast.Name) for k in v.value.keys)
                )
                for v in n.keywords
            )
    for f, b in [
        ("MAX(0,R4-S4)", "(R4-S4)"),
        ("MAX(R4-S4,0)", "(R4-S4)"),
        ("-2*MIN(R4,S4)", "-2*(R4)"),
        ("IF(R4>=S4,R4*2,S4)", "(R4*2)"),
        ("IF(R4>S4,SUM(R4,S4),0)", "(SUM(R4,S4))"),
    ]:
        assert b in [p[0] for p in a.parse(f)]


def residual():
    found = []
    for p in Path("REVIEW_PROCFS").glob("[0-9]*/cmdline"):
        try:
            argv = p.read_bytes().split(b"\0")
        except (OSError, PermissionError):
            continue
        if (str(e.ENGINE).encode() in argv and b"--pipe" in argv) or (
            argv[0].split(b"/")[-1]
            in (b"soffice.bin", b"libreoffice", b"oosplash", b"soffice")
            and any(b"stealth-lo-second-" in arg for arg in argv)
        ):
            found.append(str(p))
    return found


def check_pack(folder, raw, w, graph, clean, r, boxes, checks):
    package = folder / r["package"]
    vectors = r["vectors"]
    assert len({tuple(sorted(z.items())) for z in vectors}) == 4
    mode = r["direction"]
    assert mode in ("single", "pair", "row_group", "row_group_tail", "pair_attenuated")
    if mode.startswith("row_group"):
        assert list(vectors[0]) in r["series_groups"]
        assert len(vectors[0]) >= 2
        keys = list(vectors[0])
        if mode == "row_group_tail":
            last = keys.pop()
            assert all(v[last] == r["bounds"][last]["low"] for v in vectors[1:])
        for v in vectors[1:]:
            if any(r["bounds"][k]["integer"] for k in keys):
                continue
            shifts = [
                v[k] - vectors[0][k] if r["bounds"][k]["rate"] else v[k] / vectors[0][k]
                for k in keys
            ]
            assert max(shifts) - min(shifts) < 1e-9
    else:
        assert len(vectors[0]) == (1 if mode == "single" else 2)
    leaves = dict(graph.leaves(r["target"]))
    seen = set()
    todo = set(r["target"])
    while todo:
        k = todo.pop()
        seen.add(k)
        todo.update(graph.deps.get(k, set()) - seen)
    assert not graph.unsupported.intersection(seen)
    for key, v in vectors[0].items():
        assert v == a.get(w, key).value
        assert key in leaves and key in r["tested_drivers"]
        limits = a.bounds(w, key)
        assert dict(limits, depth=leaves[key]) == r["bounds"][key]
        for vec in vectors:
            assert set(vec) == set(vectors[0])
            assert limits["low"] <= vec[key] <= limits["high"]
            if limits["integer"]:
                assert int(vec[key]) == vec[key]
    files = []
    expected = set()
    for j, version in enumerate(a.VERS):
        priv = package / "private" / version
        pub = priv if j == 3 else package / "frozen_inputs" / version
        task = pub / "TASK.md"
        inp = pub / "input.xlsx"
        gold = priv / "gold.xlsx"
        expected.update([task, inp, gold])
        assert e.sha(task) == TASK
        f = gold.read_bytes()
        g = inp.read_bytes()
        assert f == a.patch(clean, vectors[j]), gold
        assert g == a.patch(clean, {**vectors[j], **r["G"]}), inp
        for b in (f, g):
            assert not a.privacy(b)
            assert not (a.names(b) - a.names(raw))
            assert a.texts(a.book(b)) == a.texts(w)
        files.append((f, g))
    assert {p for p in package.rglob("*") if p.is_file()} == expected
    live = a.testpacks(files, r, boxes, checks)
    assert live == r["probes"]
    assert list(live) == a.VERS[::-1]
    for j, v in enumerate(a.VERS):
        probe = live[v]
        assert probe["equivalent"] and probe["overfit_matches"] == (j != 3)
        assert (probe["grid_F"] == probe["grid_G"]) == (j == 0)
        assert bool(probe["direct"]) == (j != 0)
        if j == 1:
            assert set(probe["direct"]) & set(r["target"][:-1])
            assert a.light_sign(r["trials"][0]["total"], probe["total_G"])
            assert max(map(abs, probe["diff"].values())) <= 0.05 * max(
                1, max(abs(row[2]) for row in r["trials"][0]["rows"])
            )
        assert probe["wrappers_active"]
    return expected


GATES = dict(
    pure_branch_strip=1,
    defined_names_added=0,
    non_url_text_edits=0,
    if_stub_in_G=0,
    orphan_param=0,
    sibling_boundary_templates=0,
    cross_sheet_scenario_twins=0,
    policy_note_leak=0,
)


def verify_source(sub, x):
    folder = D / sub / x["sha256"]
    log = e.read(folder / "diagnostics.json")
    passed = [r for r in log["blocks"] if "gates" in r]
    if not passed:
        return set()
    raw = Path(x["path"]).read_bytes()
    w = a.book(raw)
    boxes = a.dims(w)
    f = a.extract(w)
    assert boxes == log["boxes"] and len(f) == log["formulas"]
    shapes, opts, blocks = a.discover(w, f)
    assert blocks == [r["target"] for r in log["blocks"]]
    rule_cells = a.rules(w)
    assert not w._external_links
    before = a.texts(w)
    with a.Calc() as c:
        original = c.grid(raw, boxes)
        checks = a.checks(w, f, original)
        assert checks == log["checks"]
        a.sanitize(w)
        clean = a.encode(w)
        rebuilt = a.book(clean)
        assert (
            a.texts(rebuilt) == before
            and a.extract(rebuilt) == f
            and not a.names(clean) - a.names(raw)
        )
        native = c.grid(clean, boxes)
        assert all(
            a.equivalent_cell(native.get(k), original.get(k))
            or re.fullmatch(r"https?://\S+", str(original.get(k)))
            for k in native.keys() | original.keys()
        )
        graph = a.Graph(w, f)
        assert len(graph.unsupported) == log["unresolved_formulas"]
        active = a.inspect_options(c, w, boxes, opts, [r["target"] for r in passed])
        for r in passed:
            assert r["gates"] == GATES
            b = r["target"]
            g = r["G"]
            assert a.neighbors(b, shapes) == (0, 0)
            lost, placeholders = graph.lost(g)
            assert not lost and placeholders == r["zero_placeholder_lost"]
            assert not graph.unsupported.intersection(graph.closure(b))
            assert not a.policy(w, graph, b, rule_cells) and r["policy_evidence"] == []
            drive = {
                k: dict(v, depth=n) for k, n in graph.leaves(b) if (v := a.bounds(w, k))
            }
            try:
                groups = sorted(
                    a.series(w, drive),
                    key=lambda group: (
                        min(drive[k]["depth"] for k in group),
                        -len(group),
                        group,
                    ),
                )[:16]
            except AttributeError as err:
                assert (
                    r["status"] == "probe_or_solver_error" and str(err) == r["detail"]
                )
                assert not {"package", "series_groups", "vectors"}.intersection(r)
            else:
                if r["status"] == "privacy_reject":
                    assert a.privacy(clean) and "series_groups" not in r
                else:
                    assert not a.privacy(clean) and r["series_groups"] == groups
            assert list(g) == b and list(r["F"]) == b
            chosen = a.choose(b, opts, active)
            for k in b:
                assert r["F"][k] == f[k]
                assert g[k] == "=" + chosen[k][0] and r["margin"][k] == chosen[k][1]
                assert not re.search(r"\bIF(?:ERROR)?\s*\(", g[k], re.I)
                assert chosen[k][4] == r["wrappers"][k]
                assert any(
                    "=" + v[0] == g[k]
                    and v[1] == r["margin"][k]
                    and v[4] == r["wrappers"][k]
                    for v in a.parse(f[k][1:])
                )
            assert c.grid(a.patch(clean, g), boxes) == native
    files = set()
    for r in passed:
        if r["status"] == "success":
            files.update(check_pack(folder, raw, w, graph, clean, r, boxes, checks))
    return files


def negative_control():
    meta = e.read(e.M / "private/B7_018.json")
    p = e.P.parents[1] / meta["local_file"]
    assert (
        e.sha(p) == "bdbb929550a75915710fd0f67ae56e6b52559cffc12c16eeb1750118b9730448"
    )
    w = a.book(p.read_bytes())
    f = a.extract(w)
    block = next(b for b in a.discover(w, f)[2] if b[0] == "DCF!E12")
    assert a.get(w, "DCF!C40").value.startswith(
        "Cash taxes apply only to positive EBIT"
    )
    assert "DCF!C40" in a.policy(w, a.Graph(w, f), block)
    return dict(id="B7_018", path=str(p), sha256=e.sha(p), repo=meta["repo"])


def unit_checks():
    assert a.light_sign(0, -1) and a.light_sign(1e-8, 0)
    assert not a.light_sign(1, -1) and not a.light_sign(-1, 0)
    assert (
        a.symptom(1, 5, 1, 10) and a.symptom(1, 2, 2, 10) and not a.symptom(1, 2, 1, 10)
    )
    assert a.equivalent_cell(0, 1e-9) and not a.equivalent_cell(0, 1.01e-9)
    assert not a.equivalent_cell("0", 0)
    w = a.xl.Workbook()
    s = w.active
    s.title = "Forecast"
    s.append(["Metric", "2025A", "2026E", "2027E", "2028E"])
    s.append(["Revenue growth", 0.2, 0, 0.1, 0.3])
    s.append(["Capital expenditure", 55, 50, 60, 70])
    s.append(["Start month", 3, 3, 4, 5])
    s.append(["ID", 2, 22, 23, 24])
    s.append(["Flag", 1, 1, 0, 1])
    s.append(["Quantity", 2, 1990, 2022, 2111])
    for c in s[2][1:]:
        c.number_format = "0%"
    for j in range(3, 6):
        t = a.col(j)
        s.cell(8, j, f'=IF({t}6=1,IFERROR(MAX(0,{t}2*{t}3),0),"")')
    drive = {
        k: v
        for cell in s._cells.values()
        if (k := "Forecast!" + cell.coordinate) and (v := a.bounds(w, k))
    }
    assert len(drive) == 9 and len(list(a.series(w, drive))) == 3
    assert drive["Forecast!C4"]["integer"]
    assert drive["Forecast!C2"]["base"] == 0 and drive["Forecast!C3"]["high"] == 250
    for group in a.series(w, drive):
        assert len(list(a.group_directions(group, drive))) == 2
    f = a.extract(w)
    _, opt, blocks = a.discover(w, f)
    assert len(blocks) == 1 and all(len(p[4]) == 2 for p in opt["Forecast!C8"])
    with a.Calc() as c:
        active = a.inspect_options(c, w, a.dims(w), opt, blocks)
        assert active["Forecast!C8"] and not active["Forecast!D8"]
    notes = w.create_sheet("Assumptions")
    notes["A1"] = "Debt cannot exceed borrowing capacity"
    notes["B1"] = 5
    s["A9"] = "Cash taxes"
    s["C9"] = "=MAX(0,Assumptions!B1)"
    graph = a.Graph(w, a.extract(w))
    assert not a.policy(w, graph, ["Forecast!C9"])
    notes["A2"] = "Cash taxes apply only to positive EBIT"
    assert a.policy(w, graph, ["Forecast!C9"]) == ["Assumptions!A2"]
    for text in (
        "税额不得为负",
        "No puede superar el límite",
        "Ne peut pas dépasser le seuil",
    ):
        s["A10"] = text
        assert "Forecast!A10" in a.policy(w, graph, ["Forecast!C9"])
    vertical = w.create_sheet("Volume")
    vertical.append(["Period", "Passengers"])
    for i in range(2, 6):
        vertical.append([2020 + i, 120 + i])
    drive = {
        k: a.bounds(w, k) for k in ["Volume!B2", "Volume!B3", "Volume!B4", "Volume!B5"]
    }
    assert list(a.series(w, drive)) == [list(drive)]


def main():
    baseline = e.read(D / "integrity.json")
    assert baseline == e.inventory()
    version = subprocess.check_output(["libreoffice", "--version"], text=True).strip()
    assert "7.3.7.2" in version
    from report_p182 import render

    reg, dev, blind = e.sample()
    listed = []
    last = (D / "precommit.json").stat().st_mtime_ns
    assert all(
        (D / name).stat().st_mtime_ns <= last for name in e.read(D / "precommit.json")
    )
    for (sub, name), manifest, size in zip(
        e.SETS.items(), [reg, dev, blind], [6, 25, 25]
    ):
        assert manifest == e.read(D / name) and len(manifest["inputs"]) == size
        assert (
            last
            <= (D / sub / "started.json").stat().st_mtime_ns
            <= (D / sub / "ledger.json").stat().st_mtime_ns
        )
        last = (D / sub / "ledger.json").stat().st_mtime_ns
        listed.extend(manifest["inputs"])
        assert {p.name for p in (D / sub).iterdir() if p.is_dir()} == {
            x["sha256"] for x in manifest["inputs"]
        }
    assert len({x["sha256"] for x in listed}) == len({x["id"] for x in listed}) == 56
    hashes = blind["eligible_hashes"]
    assert hashes == sorted(set(hashes)) and len(hashes) == 78
    assert hashes[:50] == [x["sha256"] for x in listed[6:]]
    assert not set(blind["exclude_ids"]) & {x["id"] for x in listed[6:]}
    assert len({x["repo"].casefold().split("/")[0] for x in listed[6:]}) == 50
    sig = [x["signature"] for x in listed[6:] if x["signature"]]
    assert len(sig) == len(set(sig))
    static_audit(listed + [negative_control()])
    unit_checks()
    output = e.collect()
    assert output == e.read(D / "p182_results.json")
    from audit_p182 import audit

    approved = audit(output)
    assert approved == e.read(D / "qualified_packages.json")
    for sub in e.SETS:
        paths = {p["path"] for p in approved[sub]["accepted"]}
        quarantined = {p["path"] for p in approved[sub]["excluded"]}
        assert not paths & quarantined
        assert paths | quarantined == {p["path"] for p in output[sub]["packages"]}
    assert render(output) == (D / "p182_report.md").read_text()
    expected = set()
    from concurrent.futures import ProcessPoolExecutor

    with ProcessPoolExecutor(5) as pool:
        jobs = []
        for sub, manifest in e.SETS.items():
            assert output[sub]["version"] == version
            for x in e.read(D / manifest)["inputs"]:
                jobs.append(pool.submit(verify_source, sub, x))
        for j in jobs:
            expected.update(j.result())
    assert len(expected) == 12 * sum(output[sub]["solved"] for sub in e.SETS)
    assert expected == {
        p
        for p in D.rglob("*")
        if p.is_file()
        and (p.suffix.lower() == ".xlsx" or p.name == "TASK.md" and p.parent != D)
    }
    assert e.inventory() == baseline and e.read(D / "integrity.json") == baseline
    assert not residual(), residual()
    print("ALL PASS | privacy_hits=0 | residual_processes=0 | new_calls=0")


if __name__ == "__main__":
    main()
