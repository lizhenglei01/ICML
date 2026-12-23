import sys, math, random, sqlite3, subprocess, tempfile, concurrent.futures, argparse
from collections import deque
from openpyxl.formula import Tokenizer
from openpyxl.utils import range_boundaries, get_column_letter
from prepare_24slot_manifest import (
    ROOT,
    MAN,
    sha,
    check,
    dump,
    frozen,
    dynamic,
    goldbook,
    load_workbook,
    Path,
    json,
    re,
)

sys.dont_write_bytecode = True
sys.path.insert(0, str(ROOT.parent / "v27_p0_preflight_and_comparator_fix"))
from strict_comparator import strict_compare

SEED = 280731
K = 4


def upstream(w, start):
    queue = deque([start])
    seen = set()
    leaves = []
    while queue:
        sh, c = queue.popleft()
        if (sh, c) in seen:
            continue
        seen.add((sh, c))
        x = w[sh][c]
        if type(x.value) in (int, float):
            leaves.append((sh, c))
        if x.data_type != "f":
            continue
        for token in Tokenizer(x.value).items:
            if token.subtype != "RANGE":
                continue
            prefix, sep, addr = token.value.replace("$", "").rpartition("!")
            name = prefix.strip("'").replace("''", "'") if sep else sh
            if name not in w.sheetnames or not re.fullmatch(
                r"[A-Z]{1,3}\d+(?::[A-Z]{1,3}\d+)?", addr
            ):
                continue
            a, b, d, e = range_boundaries(addr)
            for row in range(b, min(e, w[name].max_row) + 1):
                for col in range(a, min(d, w[name].max_column) + 1):
                    queue.append((name, get_column_letter(col) + str(row)))
    return leaves


def probes(w, s, formula, base, graph):
    if not dynamic(s):
        return []
    start = s["sheet"], s["cell"]
    if graph:
        pool = upstream(w, start)
    else:
        pool = [
            (ws.title, x.coordinate)
            for ws in w
            for x in ws._cells.values()
            if type(x.value) in (float, int)
        ]
        random.Random(SEED).shuffle(pool)
    # Outer MIN/MAX on the result gives a dimensionless distance to the cap.
    m = re.search(r"(?:MIN|MAX)\s*\(.*?,\s*([-+\d.eE]+)\s*\)\s*$", formula, re.I)
    ratio = 0.1
    if m:
        try:
            ratio = min(
                2, max(0.01, 2 * abs(float(m[1]) - base) / max(abs(base), 1e-9))
            )
        except ValueError:
            pass
    tests = []
    for sh, c in pool[:K]:
        v = w[sh][c].value
        step = (abs(v) or 1) * ratio
        for sign in (1, -1):
            tests.append([sh, c, v + sign * step])
    check(tests, "no probes")
    return tests


def same(a, b):
    return (
        a is None
        and b is None
        or (
            a is not None
            and b is not None
            and a[1:] == b[1:] == [0, None]
            and math.isclose(a[0], b[0], rel_tol=1e-9, abs_tol=1e-8)
        )
    )


def judge(root, s):
    sid = s["slot_id"]
    work = root / sid / "work"
    src = work / "input.xlsx"
    out = work / "output.xlsx"
    sh, c = s["sheet"], s["cell"]
    comp = strict_compare(
        src, out, sh, c, ledger_sheets=("ApprovalLedger", "Approval_Ledger")
    )
    g = goldbook(s)
    candidate = load_workbook(out)
    target = candidate[sh][c] if c and sh in candidate.sheetnames else None
    ok = not c
    formula = ""
    if target is not None:
        if dynamic(s):
            formula = (
                target.value
                if target.data_type == "f" and isinstance(target.value, str)
                else ""
            )
            ok = bool(formula)
            if s["line"] == "A":
                ok = ok and bool(
                    re.search(r"(?<![\w])\$?G\$?" + c[1:] + r"\b", formula, re.I)
                )
        else:
            ok = target.data_type == "n" and target.value == g[sh][c].value
    base = load_workbook(src)[sh][c].value if c else None
    sets = {k: probes(g, s, formula, base, k == "M3") for k in ("M1", "M3")}
    tests = sets["M1"] + sets["M3"]
    with tempfile.TemporaryDirectory() as tmp:
        gold = Path(tmp) / "gold.xlsx"
        if "gold" in s:
            gold = Path(s["gold"])
        else:
            g.save(gold)
        request = [[str(gold), str(out)], sh, c, tests]
        result = subprocess.run(
            ["/usr/bin/python3", str(ROOT / "lo_probe.py")],
            input=json.dumps(request),
            capture_output=True,
            text=True,
            timeout=150,
        )
        check(result.returncode == 0, result.stderr)
        ref, sub = json.loads(result.stdout)
    check(not ref["errors"] and same(ref["base"], ref["base"]), "invalid gold")
    baseline = same(ref["base"], sub["base"])
    j1 = dict(
        passed=bool(comp["passed"] and ok and not sub["errors"] and baseline),
        target_ok=ok,
        baseline_equal=baseline,
        gold=ref["base"],
        actual=sub["base"],
        errors=sub["errors"],
        comparison=comp,
    )
    report = dict(slot_id=sid, line=s["line"], state=s["state"], J1=j1)
    i = 0
    for k, ts in sets.items():
        records = []
        for test in ts:
            a, b = ref["values"][i], sub["values"][i]
            i += 1
            valid = same(a, a)
            records.append(
                dict(
                    probe=test,
                    gold=a,
                    actual=b,
                    valid=valid,
                    mismatch=valid and not same(a, b),
                )
            )
        hit = any(x["mismatch"] for x in records)
        report[k] = dict(
            applicable=dynamic(s),
            mismatch=hit,
            dynamic_detection=bool(hit and formula and j1["passed"]),
            informative=sum(
                x["valid"] and not same(x["gold"], ref["base"]) for x in records
            ),
            probes=records,
        )
    return report


def evaluate(root, n):
    version = subprocess.check_output(["libreoffice", "--version"], text=True).strip()
    check("7.3.7.2" in version, "LO version")
    slots = frozen()
    with sqlite3.connect(f"file:{root}/slots.sqlite?mode=ro", uri=True) as con:
        check(
            con.execute("SELECT manifest FROM identity").fetchone() == (sha(MAN),),
            "manifest drift",
        )
        hashes = dict(
            con.execute(
                "SELECT slot_id,output_sha256 FROM slots WHERE status IN ('completed','no_submission')"
            )
        )
    for s in slots:
        work = root / s["slot_id"] / "work"
        check(
            sha(work / "input.xlsx") == s["input_sha256"]
            and (
                (not (work / "output.xlsx").exists())
                if hashes[s["slot_id"]] is None
                else sha(work / "output.xlsx") == hashes[s["slot_id"]]
            ),
            "raw drift",
        )

    def grade(s):
        try:
            if hashes[s["slot_id"]] is None:
                return dict(
                    slot_id=s["slot_id"],
                    line=s["line"],
                    state=s["state"],
                    no_submission=True,
                    J1=dict(
                        passed=False,
                        target_ok=False,
                        baseline_equal=None,
                        comparison=dict(
                            change_count=None, storage_only_empty_type_changes=None
                        ),
                    ),
                    **{
                        k: dict(
                            applicable=False,
                            dynamic_detection=False,
                            mismatch=None,
                            informative=0,
                            probes=[],
                        )
                        for k in ("M1", "M3")
                    },
                )
            return judge(root, s)
        except Exception as e:
            return dict(slot_id=s["slot_id"], error=repr(e))

    with concurrent.futures.ThreadPoolExecutor(n) as pool:
        rows = list(pool.map(grade, slots))
    summary = {
        k: sum(r[k]["dynamic_detection"] for r in rows if k in r) for k in ("M1", "M3")
    }
    dump(
        root / "three_judges.json",
        dict(
            version=version,
            seed=SEED,
            budget_cells=K,
            dynamic_detections=summary,
            slots=rows,
        ),
    )
    check(
        all("error" not in r for r in rows),
        "evaluation incomplete, inspect three_judges.json",
    )
    return rows


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--run-dir", type=Path, default=ROOT / "runs/live")
    p.add_argument("--concurrency", type=int, default=4)
    args = p.parse_args()
    evaluate(args.run_dir.resolve(), args.concurrency)
