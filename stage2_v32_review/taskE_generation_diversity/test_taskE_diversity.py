from pathlib import Path
import hashlib, re, json, csv, sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
DEV = ROOT / "v31_unknown_builder_upgraded" / "private"
EXPECTED = {
    "dev_01": "cb8d8fd54fbe4e1d7458a00eadae1ec3c15ff1ba5780ae66baf14ceebc9dec9c",
    "dev_02": "5785cbd6e717dbce293f28187aebb1356888155b5f247e551a1dd44c646fb75e",
    "dev_03": "a95460b7d77cce4743be2edea2aa18caf95300cb13919ea051d279a9b9843a53",
    "dev_04": "3db99a81e9a733139e1f84349e83a2e85b0dbd4b718b8a46a68ed759d3d4376d",
}
for n, h in EXPECTED.items():
    assert hashlib.sha256((DEV / (n + ".xlsx")).read_bytes()).hexdigest() == h, n
import ast, itertools
from openpyxl.formula import Tokenizer


def read(p):
    return json.loads((HERE / p).read_text())


def rows(p):
    with (HERE / p).open() as f:
        return list(csv.DictReader(f))


for p in HERE.glob("*.py"):
    tree = ast.parse(p.read_text())
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            assert all(
                a.name.split(".")[0]
                in sys.stdlib_module_names
                | {
                    "auto_discover",
                    "evaluate_ablation_v32",
                    "locklo",
                    "openpyxl",
                    "summarize",
                    "build_astar",
                }
                for a in node.names
            )
        if isinstance(node, ast.ImportFrom):
            assert node.module.split(".")[0] in sys.stdlib_module_names | {
                "auto_discover",
                "openpyxl",
                "summarize",
            }
        if isinstance(node, ast.Attribute):
            assert node.attr not in {
                "getenv",
                "environ",
                "urlopen",
                "connect",
                "post",
                "request",
                "system",
                "Popen",
                "completion",
                "generate_content",
                "rglob",
                "walk_credentials",
            }
s = read("diversity_summary.json")
assert s["status"] == "completed" and s["credential_scans"] == s["model_calls"] == 0
r = rows("diversity_runs.csv")
c = rows("budget_curves.csv")
d = read("dedupe_levels.json")
seeds = list(range(1001, 1011))
bs = [1, 2, 4, 8, 16]
assert len(c) == 200 and {
    (x["book"], int(x["seed"]), int(x["budget"])) for x in c
} == set(itertools.product(EXPECTED, seeds, bs))
assert len(r) == s["run_rows"]


def check(data, m, prior=0):
    v = [x for x in data if x["valid"]]
    j = [x for x in v if x["joint"]]
    n = len({x["u_sha256"] for x in v})
    for k, t in dict(
        candidates=len(data),
        valid_outputs=len(v),
        joint=len(j),
        unique_u=n,
        unique_targets=len({(x["book"], x["target"]) for x in v}),
        unique_formula_templates=len({x["template"] for x in v}),
        joint_unique_u=len({x["u_sha256"] for x in j}),
        marginal_new=n - prior,
    ).items():
        assert int(m[k]) == t, (k, t, m)
    for k, t in [
        ("pair_rate", len(j) / len(v) if v else None),
        ("duplicate_ratio", 1 - n / len(v) if v else None),
    ]:
        assert (float(m[k]) if m[k] not in ("", None) else None) == t
    return n


allpool = []
prefix = []
for book in EXPECTED:
    folder = HERE / "cache" / book
    p = read(folder / "pool.json")
    assert p["source"] == EXPECTED[book]
    meta = s["books"][book]
    pool = []
    for i in range(len(p["orders"]["1001"])):
        path = folder / str(i)
        x = read(path / "result.json")
        x["template"] = "".join(
            ("RANGE" if ":" in t.value else "REF") if t.subtype == "RANGE" else t.value
            for t in Tokenizer(x["formula"]).items
            if t.type != "WHITE-SPACE"
        )
        if x["u_sha256"]:
            assert all(
                (path / (tag + ".xlsx")).stat().st_size
                for tag in "C K U H AC AK AU AH".split()
            )
            assert (
                hashlib.sha256((path / "U.xlsx").read_bytes()).hexdigest()
                == x["u_sha256"]
            )
            z = x["score"]
            assert z["valid"] == x["valid"] and z["joint"] == x["joint"] == (
                z["valid"] and z["matched"]
            )
            if x["joint"]:
                assert all(len(z["checks"][tag]) == 5 for tag in "HU")
        else:
            assert not x["valid"] and x["reason"]
        pool.append(x)
    check(pool, meta["exhaustive"])
    allpool += pool
    seqs = []
    for seed in seeds:
        order = p["orders"][str(seed)]
        assert sorted(order) == list(range(len(pool)))
        data = [pool[i] for i in order[:16]]
        seqs.append(data)
        prefix += data
        actual = [x for x in r if x["book"] == book and int(x["seed"]) == seed]
        assert len(actual) == len(data)
        for rank, (x, y) in enumerate(zip(actual, data), 1):
            assert int(x["candidate_rank"]) == rank and all(
                x[k] == str(y[k])
                for k in [
                    "index",
                    "valid",
                    "joint",
                    "target",
                    "u_sha256",
                    "depth",
                    "operator",
                    "template",
                ]
            )
        prev = 0
        for m in c:
            if m["book"] == book and int(m["seed"]) == seed:
                prev = check(data[: int(m["budget"])], m, prev)
    prev = 0
    for m in meta["by_budget"]:
        prev = check([x for seq in seqs for x in seq[: m["budget"]]], m, prev)
assert len(prefix) == len(r)
for key, data in [("prefix16", prefix), ("exhaustive", allpool)]:
    check(data, s[key])
    for flag in ["valid", "joint"]:
        v = [x for x in data if x[flag]]
        m = d[key][flag]
        assert m["valid_rows"] == len(v)
        for k, field, items in [
            ("file_sha256_unique", "sha256", {x["u_sha256"] for x in v}),
            ("target_unique", "targets", {x["book"] + "/" + x["target"] for x in v}),
            ("formula_template_unique", "templates", {x["template"] for x in v}),
        ]:
            assert m[k] == len(items) and m[field] == sorted(items)
            if key == "prefix16" and flag == "valid":
                assert d[k] == m[k]
print(
    "PASS 4 source hashes, 200 budget rows, all prefixes and exhaustive cache, three dedupe levels, zero credential scans and model calls (static checks and run counts)"
)
