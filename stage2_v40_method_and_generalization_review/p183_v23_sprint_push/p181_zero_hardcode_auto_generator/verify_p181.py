#!<SYSTEM_BIN>/env python3
"""Read-only checks. Never call the generator, edit a workbook on disk, or reseal data."""
import sys

sys.dont_write_bytecode = True
if not __debug__:
    raise RuntimeError("Do not disable assertions")
import ast, re, json, zipfile, subprocess, warnings
from pathlib import Path
from collections import Counter
from lxml import etree as ET
import run_p181_eval as e

D = e.D
CODE = "3a03b52e11e9eb4cc70630594671e4c92293e4be239a81a9eb8b0ec57a0f7084"
TASK = "4cb38b85ad15e35b91060d4d344e4c6c338fc79f44c94886ecb706f6651ce6e4"
LOCK = "446f488d2e6229e75d7f593e3d25cb16bf1810507a4f31a5ab739114ac93e679"
assert (
    e.sha(e.ENGINE) == CODE
    and e.sha(D / "TASK.md") == TASK
    and e.sha(D / e.SETS["holdout"]) == LOCK
)
import auto_stealth_3l as a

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
    assert not sheets.intersection(literals)
    # Lowercase ledger keys can coincide with generic sheet titles only in data dictionaries.
    sheetfold = {s.casefold() for s in sheets}
    for n in nodes:
        if (
            isinstance(n, ast.Subscript)
            and isinstance(n.slice, ast.Constant)
            and str(n.slice.value).casefold() in sheetfold
        ):
            assert isinstance(n.value, ast.Name) and n.value.id in {
                "log",
                "rec",
                "stress",
                "light",
                "strong",
                "obj",
                "q",
            }
    assert not {s for s in literals if s.casefold() in sheetfold} - {
        "sensitivity",
        "target",
        "checks",
        "inputs",
    }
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
    for p in Path("<PROC>").glob("[0-9]*/cmdline"):
        try:
            argv = p.read_bytes().split(b"\0")
        except (OSError, PermissionError):
            continue
        if (str(e.ENGINE).encode() in argv and b"--pipe" in argv) or (
            argv[0].split(b"/")[-1]
            in (b"soffice.bin", b"libreoffice", b"oosplash", b"soffice")
            and any(b"stealth-lo-" in arg for arg in argv)
        ):
            found.append(str(p))
    return found


def check_pack(folder, raw, w, graph, clean, r, boxes, checks):
    package = folder / r["package"]
    vectors = r["vectors"]
    assert len({tuple(sorted(z.items())) for z in vectors}) == 4
    assert 1 <= len(vectors[0]) <= 2
    leaves = dict(graph.leaves(r["target"]))
    seen = set()
    todo = set(r["target"])
    while todo:
        k = todo.pop()
        seen.add(k)
        todo.update(graph.deps.get(k, set()) - seen)
    assert not graph.unsupported.intersection(seen)
    for key, v in vectors[0].items():
        assert v == a.get(w, key).value and v not in (0, 1, -1)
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
            assert len(probe["direct"]) == 1 and r["target"][-1] not in probe["direct"]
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
    assert not a.policy(w) and not w._external_links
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
            native.get(k) == original.get(k)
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
            assert not graph.lost(g) and not graph.unsupported.intersection(b)
            assert list(g) == b and list(r["F"]) == b
            chosen = a.choose(b, opts, active)
            for k in b:
                assert r["F"][k] == f[k]
                assert g[k] == "=" + chosen[k][0] and r["margin"][k] == chosen[k][1]
                assert not re.search(r"\bIF\s*\(", g[k], re.I)
            assert c.grid(a.patch(clean, g), boxes) == native
    files = set()
    for r in passed:
        if r["status"] == "success":
            files.update(check_pack(folder, raw, w, graph, clean, r, boxes, checks))
    return files


def main():
    baseline = e.read(D / "integrity.json")
    assert baseline == e.inventory()
    version = subprocess.check_output(["libreoffice", "--version"], text=True).strip()
    assert "7.3.7.2" in version
    reg, hold = e.sample()
    assert reg == e.read(D / e.SETS["regression"]) and hold == e.read(
        D / e.SETS["holdout"]
    )
    listed = reg["inputs"] + hold["inputs"]
    assert len(reg["inputs"]) == 6 and len(hold["inputs"]) == 25
    assert len({x["sha256"] for x in listed}) == 31
    assert not set(hold["exclude_ids"]) & {x["id"] for x in hold["inputs"]}
    assert hold["eligible_hashes"] == sorted(hold["eligible_hashes"])
    assert hold["eligible_hashes"][:25] == [x["sha256"] for x in hold["inputs"]]
    for dev in (D / "development").glob("*.json"):
        m = e.read(dev)
        assert m["new_calls"] == 0 and set(m["inputs"]) == {
            x["sha256"] for x in reg["inputs"]
        }
    static_audit(listed)
    output = e.collect()
    assert (
        output == e.read(D / "p181_results.json")
        and e.render(output) == (D / "p181_report.md").read_text()
    )
    expected = set()
    for sub, manifest in e.SETS.items():
        assert output[sub]["version"] == version
        for x in e.read(D / manifest)["inputs"]:
            expected.update(verify_source(sub, x))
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
