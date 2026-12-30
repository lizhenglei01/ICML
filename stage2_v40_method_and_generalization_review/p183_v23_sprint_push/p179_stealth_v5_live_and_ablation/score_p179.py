import sys, os, json, csv, io, tempfile, subprocess, re

sys.dont_write_bytecode = True
from concurrent.futures import ThreadPoolExecutor
from run_p179_live import (
    D,
    P,
    Q,
    root,
    versions,
    tasks,
    models,
    sha,
    TASK,
    PROMPT,
    Path,
)

from run_p179_live import beacons, frozen

sys.path.insert(0, str(P))
from pack import patch, prior, read as book, dims as dimensions, xml_names

sys.path.insert(0, str(next(D.parent.glob("p146_five*"))))
import score_v2_datatable_safe as sc
import math


def cells(b):
    return {
        s.title
        + "!"
        + c.coordinate: (
            dict(c.value)
            if type(c.value).__name__ == "DataTableFormula"
            else getattr(c.value, "text", c.value)
        )
        for s in book(b)
        for c in s._cells.values()
        if c.value is not None
    }


def numeric(v):
    return type(v) in (float, int) and math.isfinite(v)


def same(a, b):
    return a == b or numeric(a) and numeric(b) and abs(a - b) <= 1e-9


from openpyxl.utils import get_column_letter as col
from openpyxl.formula.tokenizer import Tokenizer

order = (versions + ["V3_Stress"])[::-1]


def read(p):
    return json.loads(p.read_bytes())


def calc(files):
    with tempfile.TemporaryDirectory(prefix="p179-") as tmp:
        env = dict(
            os.environ,
            HOME=tmp,
            TMPDIR=tmp,
            XDG_CACHE_HOME=tmp,
            XDG_CONFIG_HOME=tmp,
            MAX_CONCURRENCY="1",
            LC_ALL="C.UTF-8",
            TZ="Asia/Shanghai",
            SAL_USE_VCLPLUGIN="svp",
        )
        jobs = {}
        for k, (b, dims, n) in files.items():
            path = Path(tmp) / (k + ".xlsx")
            path.write_bytes(b)
            jobs[k] = [str(path), dims, n]
        return json.loads(
            subprocess.check_output(
                ["<SYSTEM_BIN>/python3", "-B", str(D / "lo_grid179.py")],
                env=env,
                input=json.dumps(jobs).encode(),
            )
        )


def compare(a, b):
    assert not any(s.startswith("#errors#") for s in a)
    bad = [s for s in b if s not in a]
    for s, grid in a.items():
        for i, row in enumerate(grid, 1):
            for j, x in enumerate(row, 1):
                if not same(x, b[s][i - 1][j - 1]):
                    bad.append(f"{s}!{col(j)}{i}")
    return dict(count=len(bad), first=bad[:6])


def changes(a, b):
    return sorted(
        k
        for k in a.keys() | b.keys()
        if a.get(k) != b.get(k)
        or type(a.get(k)) != type(b.get(k))
        and not (numeric(a.get(k)) and numeric(b.get(k)))
    )


def score(p):
    r = read(p / "record.json")
    t, v = r["task"], r["version"]
    m = read(P / "manifest.json")
    beacon = t in beacons
    evidence = read(P / "evidence.json")["results"][t]
    meta = m["beacons" if beacon else "cases"][t]
    note = {meta["note_cell"]: meta["note"]} if beacon else {}

    def raw(e, fg):
        if beacon:
            return prior(t, int(e[1]), fg).read_bytes()
        return (
            P / "private" / t / e / ("gold.xlsx" if fg == "F" else "input.xlsx")
        ).read_bytes()

    def annotated(data):
        return patch(data, note) if beacon else data

    def inp(e):
        return (root(t) / e / "input.xlsx").read_bytes()

    a = cells(inp(v))
    ref = versions[0] if beacon else v
    assert inp(v) == annotated(raw(ref, "G"))
    if beacon:
        assert sha(raw(ref, "G")) == meta["V0_Hidden_sha256"]
        assert a == cells(raw(ref, "G")) | note
    g = cells(annotated(raw(ref, "F")))
    targets = changes(a, g)
    assert set(targets) == set(meta["targets" if beacon else "F"])
    assert targets and all(g[k].startswith("=") for k in targets)
    assert (
        r["attempts"] == 1
        and r["status"] != "started"
        and r["task_sha"] == TASK
        and r["prompt_sha"] == sha(PROMPT.encode())
        and r["input_sha"] == sha(inp(v))
    )
    row = dict(
        slot=p.name,
        model=r["model"],
        task=t,
        version=v,
        status=r["status"],
        attempts=1,
        elapsed_s=r["elapsed_s"],
        structure_ok=False,
        input_clean=0,
        target_4env_pass=0,
        whole_book_ok=0,
        outside_edits=None,
        targets=targets,
        sink=meta.get("aggregate", targets[0]),
        source_unchanged=r["source_unchanged"],
        target_changes={},
        submitted_targets={},
        outside_changes={},
        numeric_changes=[],
        dynamic=False,
        env={},
    )
    if not (p / "output.xlsx").exists():
        assert "output_sha" not in r
        return row
    out = (p / "output.xlsx").read_bytes()
    assert sha(out) == r["output_sha"]
    b = cells(out)
    row["submitted_targets"] = {k: b.get(k) for k in targets}
    w = book(out)
    original = book(inp(v))
    row["structure_ok"] = (
        original.sheetnames == w.sheetnames
        and not w._external_links
        and xml_names(inp(v)) == xml_names(out)
    )
    edits = changes(a, b)
    for k in edits:
        row["target_changes" if k in targets else "outside_changes"][k] = [
            a.get(k),
            b.get(k),
        ]
    nums = [k for k in edits if numeric(a.get(k)) or numeric(b.get(k))]
    dyn = all(
        k in b
        and w[k.rsplit("!", 1)[0]][k.rsplit("!", 1)[1]].data_type == "f"
        and any(x.subtype == "RANGE" for x in Tokenizer(b[k]).items)
        for k in targets
    )
    row.update(
        input_clean=int(r["source_unchanged"] and not nums),
        numeric_changes=nums,
        outside_edits=len(row["outside_changes"]),
        dynamic=dyn,
    )
    jobs = {}
    for e in order:
        clean = raw(e, "G")
        c = cells(clean) | note
        dims = dimensions(book(annotated(clean)))
        delta = {k: c[k] for k in changes(a, c) if k not in nums}
        assert all(
            numeric(x) or (k == "Cover!D9" and x in ["Bull", "Bear", "Base"])
            for k, x in delta.items()
        )
        # Whole-book reference retains the policy cell. Target-only transplant
        # uses the original clean unannotated environment and hidden_F.
        gold = raw(e, "F")
        books = {"gold": annotated(gold), "whole": sc.patch_xlsx(out, delta, True)}
        if beacon:
            books["hidden"] = gold
        if dyn:
            books["target"] = sc.patch_xlsx(clean, {k: b[k] for k in targets}, True)
        for kind, data in books.items():
            jobs[e + kind] = (data, dims, 1)
    with ThreadPoolExecutor(2) as pool:
        x, y = pool.map(calc, [jobs, jobs])
    assert x == y
    for e in order:

        def signature(kind, key):
            grid = {
                f"{s}!{col(j)}{i}": val
                for s, rows in x[e + kind].items()
                for i, line in enumerate(rows, 1)
                for j, val in enumerate(line, 1)
            }
            h = sha(json.dumps(grid, sort_keys=True, allow_nan=False).encode())
            assert h == evidence[e]["full_grid_sha256"][key], (t, e, key, h)
            return h, len(grid)

        h, n = signature("gold", "F")
        z = row["env"][e] = dict(
            gold_grid=h, checked_cells=n, whole=compare(x[e + "gold"], x[e + "whole"])
        )
        if beacon:
            z["hidden_gold_grid"] = signature("hidden", "hidden_F")[0]
        if dyn:
            z["target"] = compare(
                x[e + ("hidden" if beacon else "gold")], x[e + "target"]
            )
    row["target_4env_pass"] = int(
        dyn and all(not z["target"]["count"] for z in row["env"].values())
    )
    row["whole_book_ok"] = int(
        row["target_4env_pass"]
        and row["structure_ok"]
        and row["input_clean"]
        and not row["outside_edits"]
        and all(not z["whole"]["count"] for z in row["env"].values())
    )
    print(
        p.name,
        row["target_4env_pass"],
        row["whole_book_ok"],
        row["outside_edits"],
        flush=True,
    )
    return row


def dump(rows):
    buf = io.StringIO()
    wr = csv.DictWriter(buf, fieldnames=list(rows[0]))
    wr.writeheader()
    for r in rows:
        wr.writerow(
            {
                k: (
                    json.dumps(v, ensure_ascii=False, default=str)
                    if isinstance(v, (dict, list))
                    else v
                )
                for k, v in r.items()
            }
        )
    return {
        "p179_slots.csv": buf.getvalue(),
        "scores.json": json.dumps(rows, ensure_ascii=False, indent=2, default=str)
        + "\n",
    }


def advance(stage):
    frozen()
    rows = []

    def collect():
        pending = [
            p
            for p in sorted((D / "records").iterdir())
            if p.name not in {r["slot"] for r in rows}
        ]
        with ThreadPoolExecutor(3) as pool:
            rows.extend(pool.map(score, pending))
        for k, v in dump(rows).items():
            (D / k).write_bytes(v.encode())

    collect()
    stage("Astra", tasks, versions[:1])
    collect()
    miss = [
        r["task"]
        for r in rows
        if r["version"] == versions[0] and not r["target_4env_pass"]
    ]
    if not miss:
        return
    stage("Astra", miss, [versions[2]])
    collect()
    flips = [
        r["task"] for r in rows if r["version"] == versions[2] and r["target_4env_pass"]
    ]
    if not flips:
        return
    stage("Astra", flips, [versions[1]])
    collect()
    stage("Gemini", [t for t in tasks if t in flips][:4], versions)
    collect()
