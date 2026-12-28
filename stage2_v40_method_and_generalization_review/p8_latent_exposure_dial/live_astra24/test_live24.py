"""Read-only evidence checks. No runner imports, model access or LO."""

import csv, getpass, hashlib, json, random, re, zipfile
from pathlib import Path

D = Path(__file__).resolve().parent
R = D.parent
P = D / "restricted"


def load(p):
    return json.loads(p.read_bytes())


def digest(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def inventory(root, exclude=None):
    return {
        str(p.relative_to(root)): digest(p)
        for p in root.rglob("*")
        if p.is_file() and exclude not in p.parents
    }


def sums(root):
    return {
        n: h
        for h, n in (
            s.split(None, 1) for s in (root / "SHA256SUMS").read_text().splitlines()
        )
    }


def check():
    assert __debug__
    m = load(D / "run_manifest.json")
    assert inventory(R, D) == m["frozen"]
    assert sums(R).items() <= m["frozen"].items()
    files = inventory(D)
    del files["SHA256SUMS"]
    assert files == sums(D)
    assert not any(p.is_dir() for p in P.iterdir())
    t = load(R / "manifest.json")["tasks"]
    order = list(t)
    random.Random(m["seed"]).shuffle(order)
    assert order == m["order"] and len(order) == 24
    assert m["lo"].startswith("LibreOffice 7.3.7.2")
    assert m["model_identity"] == "unverified" and m["public_release"] == "hold"
    assert (
        m["prompt"]
        == (R / "blind_prompt.txt").read_text()
        + "工作簿位于当前目录 `input.workbook`，如需修复请直接原地保存为 `input.workbook`；如无明确计算错误请保持 `input.workbook` 原样不变。"
    )
    assert m["model_calls"] == 24 and m["max_workers"] == 9
    results = load(D / "live24_results.json")
    rows = results["rows"]
    assert results["review"] == load(D / "review.json")
    for r in rows:
        assert r["miss"] == (r["target_untouched"] and not r["target_dynamic_pass"])
        assert r["target_edited_still_wrong"] == (
            not r["target_untouched"] and not r["target_dynamic_pass"]
        )
        assert r["target_untouched"] == (r["target_cells_changed"] == 0)
        assert r["byte_unchanged"] == (r["input_sha256"] == r["first_sha256"])
        if not r["target_dynamic_pass"] or (
            r["group"] == "healthy"
            and (not r["strict_workbook_pass"] or r["cells_changed"])
        ):
            assert (
                results["review"][r["task_id"]] in (D / "live24_report.md").read_text()
            )
    for label, stats in results["groups"].items():
        rr = [
            r
            for r in rows
            if set(label.split(" · ")) <= {r["group"], r["scale"], r["mechanism"]}
        ]
        assert len(rr) == stats["n"]
        assert all(stats[k] == sum(r[k] for r in rr) for k in stats if k != "n")
    assert [r["task_id"] for r in rows] == order
    with (D / "live24_results.csv").open() as f:
        table = list(csv.DictReader(f))
    assert len(table) == 24
    for ext in [
        "start.json",
        "lock.json",
        "receipt.json",
        "trace.jsonl",
        "stderr.txt",
        "grade.json",
    ]:
        assert {p.name for p in P.glob("*." + ext)} == {k + "." + ext for k in order}
    assert {p.name for p in (D / "submissions").iterdir()} == {
        k + ".workbook" for k in order
    }
    events = []
    groups = set()
    for k, r, c in zip(order, rows, table):
        a = load(P / (k + ".receipt.json"))
        b = load(P / (k + ".grade.json"))
        assert "error" not in a and "error" not in b
        assert a.items() <= r.items() and b.items() <= r.items()
        assert c == {x: str(v) for x, v in r.items() if x != "values"}
        for suffix in ["start", "lock"]:
            assert load(P / (k + "." + suffix + ".json")).items() <= a.items()
        for o in [a, m]:
            assert (
                o["model"] == "gpt-6.3-astra"
                and o["reasoning_effort"] == "high"
                and o["timeout_seconds"] == 900
            )
            assert (
                o["gemini_calls"] == o["retries"] == 0
                and o["first_submission_locked"] is True
            )
        assert (
            a["model_calls"] == 1
            and a["prompt_sha256"] == hashlib.sha256(m["prompt"].encode()).hexdigest()
        )
        assert a["input_sha256"] == digest(R / t[k]["input"])
        d = D / "submissions" / (k + ".workbook")
        assert a["first_sha256"] == digest(d) and not d.stat().st_mode & 0o222
        assert a["start"] <= a["end"] <= a["locked_at"] and a["end"] - a["start"] < 910
        assert len(b["passes"]) == len(t[k]["probes"]) and b[
            "target_dynamic_pass"
        ] == all(b["passes"])
        assert b["strict_workbook_pass"] == (
            all(b["passes"])
            and not any(b["errors"] + b["regressions"])
            and b["text_and_inputs_preserved"]
        )
        assert r["arm"] == t[k]["arm"] and r["source"] == t[k]["source"]
        events.extend([(a["start"], 1), (a["end"], -1)])
        groups.add(a["pgid"])
        trace = (P / (k + ".trace.jsonl")).read_text().splitlines()
        assert sum(json.loads(s).get("type") == "thread.started" for s in trace) == 1
        assert sum(json.loads(s).get("type") == "turn.started" for s in trace) == 1
    assert len(groups) == 24
    active = peak = 0
    for _, i in sorted(events):
        active += i
        peak = max(active, peak)
    assert peak == 9 and active == 0
    for f in Path("PROC_ROOT").glob("[0-9]*/stat"):
        try:
            stat = f.read_text().rsplit(")", 1)[1].split()
            assert int(stat[2]) not in groups
            if f.parent.joinpath("comm").read_text().strip() in (
                "codex",
                "bwrap",
                "soffice.bin",
                "oosplash",
            ):
                assert bytes(P) not in f.with_name("cmdline").read_bytes()
        except (OSError, UnicodeError):
            continue
    for name, x in load(P / "redactions.json").items():
        assert digest(P / name) == x["after"] != x["before"]
    pat = re.compile(
        rb"(?<!/tmp)/hom[e]/(?!worker(?:/|\b))|"
        + re.escape(getpass.getuser().encode()),
        re.I,
    )
    hits = []
    for name in files:
        p = D / name
        if p.suffix == ".workbook":
            with zipfile.ZipFile(p) as z:
                hits.extend(
                    (name, n)
                    for n in z.namelist()
                    if n.endswith((".xml", ".rels")) and pat.search(z.read(n))
                )
        elif pat.search(p.read_bytes()):
            hits.append(name)
    assert not hits, hits
    print(
        "ALL PASS | locked=24 peak=9 Gemini=0 retries=0 privacy_hits=0 residual_processes=0 frozen_changes=0"
    )


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Assertions required")
    check()
