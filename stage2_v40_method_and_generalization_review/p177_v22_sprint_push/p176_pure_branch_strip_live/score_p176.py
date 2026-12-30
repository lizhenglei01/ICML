import sys, os, json, csv, io, tempfile, subprocess, re

sys.dont_write_bytecode = True
from concurrent.futures import ThreadPoolExecutor
from run_p176_live import (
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

sys.path.insert(0, str(Q))
from engine import book, cells, same, numeric, sc
from openpyxl.utils import get_column_letter as col
from openpyxl.formula.tokenizer import Tokenizer

order = (versions + ["V3_Stress"])[::-1]


def read(p):
    return json.loads(p.read_bytes())


def frozen():
    for base, files in [
        (P, read(P / "manifest.json")["sha256"]),
    ]:
        for k, h in files.items():
            if k.startswith(("private/", "frozen_inputs/")):
                assert sha((base / k).read_bytes()) == h, k
    assert "7.3.7.2" in subprocess.check_output(["libreoffice", "--version"], text=True)


def calc(files):
    with tempfile.TemporaryDirectory(prefix="p176-") as tmp:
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
                ["<USR><BIN>/python3", "-B", str(D / "lo_grid176.py")],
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
    base = root(t).parent.parent / "private" / t

    def inp(e):
        return ((base if e == order[0] else root(t)) / e / "input.xlsx").read_bytes()

    def gold(e):
        return (base / e / "gold.xlsx").read_bytes()

    a = cells(inp(v))
    g = cells(gold(v))
    targets = changes(a, g)
    evidence = read(P / "evidence.json")["tasks"][t]
    assert set(targets) == set(evidence["target"])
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
        sink=evidence["sink"],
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
        and original.defined_names == w.defined_names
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
        raw = inp(e)
        c = cells(raw)
        gw = book(raw)
        dims = {
            s.title: [
                max(
                    (
                        getattr(a, attr)
                        for a in s._cells.values()
                        if a.value is not None
                    ),
                    default=1,
                )
                for attr in ("row", "column")
            ]
            for s in gw
        }
        delta = {k: c[k] for k in changes(a, c) if k not in nums}
        assert all(
            numeric(x) or (k == "Cover!D9" and x in ["Bull", "Bear", "Base"])
            for k, x in delta.items()
        )
        books = {"gold": gold(e), "whole": sc.patch_xlsx(out, delta, True)}
        if dyn:
            books["target"] = sc.patch_xlsx(raw, {k: b[k] for k in targets}, True)
        for kind, data in books.items():
            jobs[e + kind] = (data, dims, 1)
    with ThreadPoolExecutor(2) as pool:
        x, y = pool.map(calc, [jobs, jobs])
    assert x == y
    for e in order:
        gold_cells = {
            f"{s}!{col(j)}{i}": val
            for s, grid in x[e + "gold"].items()
            for i, line in enumerate(grid, 1)
            for j, val in enumerate(line, 1)
        }
        gold_cells = {
            k: (
                (0.0 if abs(z) <= 1e-9 else float(format(z, ".12g")))
                if type(z) == float
                else z
            )
            for k, z in gold_cells.items()
        }
        signature = sha(
            json.dumps(
                gold_cells, sort_keys=True, ensure_ascii=False, allow_nan=False
            ).encode()
        )
        assert signature == evidence["versions"][e]["gold_grid"]
        row["env"][e] = {
            kind: compare(x[e + "gold"], x[e + kind])
            for kind in books
            if kind != "gold"
        }
        from openpyxl.utils.cell import coordinate_to_tuple

        sheet, coord = row["sink"].rsplit("!", 1)
        i, j = coordinate_to_tuple(coord)
        values = {kind: x[e + kind][sheet][i - 1][j - 1] for kind in books}
        values["whole_matches_gold"] = same(values["gold"], values["whole"])
        values["target_matches_gold"] = dyn and same(values["gold"], values["target"])
        values["fault"] = evidence["versions"][e]["G"]
        assert same(values["gold"], evidence["versions"][e]["F"])
        row["env"][e]["sink"] = values
        row["env"][e]["gold_grid"] = signature
        row["env"][e]["checked_cells"] = len(gold_cells)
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
        "p176_slots.csv": buf.getvalue(),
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
    miss = [r["task"] for r in rows if not r["target_4env_pass"]]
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
    stage("Gemini", flips, versions)
    collect()
