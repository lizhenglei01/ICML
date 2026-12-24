from run_m2plus_v328 import *
import re, zipfile, io
from lxml import etree as ET
import sanitizer_v328 as prep
from collections import Counter

BASE = ROOT / "private_diag"


def get(i, step):
    return f.load(BASE / f"step{step}" / (i + ".json"))


def old(i, step):
    if i in DEV:
        return f.load(F / "private_diag/dev_step2" / (i + ".json"))
    return f.load(
        next((G / "private_runs" / f"step{step}").glob("external_*/" + i + ".json"))
    )


def privacy(text, words):
    assert not re.search(
        r"(?i)/home/|/media/|/tmp/|github_pat_|ghp_|sk-[a-z0-9]{15}|bearer |[\w.+-]+@[\w.-]+\.",
        text,
    )
    assert not any(
        re.search(r"(?<!\w)" + re.escape(w) + r"(?!\w)", text, re.I) for w in words
    )


def gates(i, step, rescore=False):
    r = get(i, step)
    assert r["status"] == "success" and len(r["items"]) == 8 and r["H_alarms"] == 0
    s = r["score"]
    assert all(
        s[k] for k in ["valid", "joint", "stable", "matched", "witness", "unique"]
    )
    assert s["protected_count"] > 0 and not s["errors"] and not s["second_errors"]
    assert {k: len(v) for k, v in s["checks"].items()} == {"H": 5, "U": 5}
    assert all(z[2] == 0 for rows in s["checks"].values() for z in rows)
    files = {}
    for item in r["items"]:
        d = BASE / f"step{step}" / "anonymous_inputs" / item["id"]
        assert (
            f.sha(d / "input.xlsx") == item["input_sha256"]
            and f.sha(d / "prompt.txt") == item["prompt_sha256"]
        )
        a = item["layout"] == "Astar"
        key = ("A" if a else "") + item["state"]
        files[key] = (d / "input.xlsx").read_bytes()
        assert (d / "prompt.txt").read_text() == f.prompts(
            (s["astar"] if a else s)["target"]
        )[item["state"]]
        words = GH[i]["redactions"] if i in GH else f.san.names
        with zipfile.ZipFile(io.BytesIO(files[key])) as z:
            content = "\n".join(
                z.read(n).decode()
                for n in z.namelist()
                if n.endswith((".rels", ".xml", ".vml"))
            )
            privacy(re.sub(r'(?:xmlns:\w+|typeface)="[^"]*"', "", content), words)
    for prefix, score in [("", s), ("A", s["astar"])]:
        q = f.judge.structural(files, prefix)
        assert (
            f.judge.clean(q)
            and q["unique"]
            and not q["preexisting"]
            and q["violations"] == [score["target"]]
        )
        assert files[prefix + "K"] == files[prefix + "U"]
    assert f.sc.digest(files["U"]) == r["B_U"]
    if rescore:
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp)
            for k, v in files.items():
                (p / (k + ".xlsx")).write_bytes(v)
            q = f.judge.score(
                p, r["baseline_error_cells"], terminal=r["terminal_fallback"]
            )
            assert q["joint"] and q["checks"] == s["checks"]
            f.dump(BASE / (i + "_rescore.json"), q)


def diagnosis(i):
    x = GH[i]
    raw = (M.parent / (i + ".xlsx")).read_bytes()
    assert f.sc.digest(raw) == x["raw_sha256"]
    r = {}
    if i == "C059":
        with zipfile.ZipFile(io.BytesIO(raw)) as z:
            targets = [
                t.get("Target")
                for n in z.namelist()
                if n.endswith(".rels")
                for t in ET.fromstring(z.read(n))
                if t.get("TargetMode") == "External"
            ]
            assert len(targets) == 6 and all(t.startswith("../") for t in targets)
        return "relative_file_link_6"
    b = prep.strip_links(raw, r)
    with zipfile.ZipFile(io.BytesIO(raw)) as left, zipfile.ZipFile(
        io.BytesIO(b)
    ) as right:
        assert left.namelist() == right.namelist()
        for n in left.namelist():
            if left.read(n) == right.read(n):
                continue
            if n.endswith(".rels"):
                continue
            assert n.startswith("xl/worksheets/")

            def sheet_data(blob):
                return ET.tostring(
                    ET.fromstring(blob).find(prep.S + "sheetData"), method="c14n"
                )

            assert sheet_data(left.read(n)) == sheet_data(right.read(n))
    w = f.openpyxl.load_workbook(io.BytesIO(b))
    forms = [c for c in f.san.cells(w) if c.data_type == "f"]
    counts = Counter(
        type(c.value).__name__ for c in forms if not isinstance(c.value, str)
    )
    if counts:
        assert len(counts) == 1
        name, count = next(iter(counts.items()))
        return name + "_" + str(count)
    if i == "C033":
        assert len(forms) == 1395 and sum(c.value == "" for c in f.san.cells(w)) == 448
        try:
            f.normalize(i, dict(x, path=M.parent / x["path"]), False)
        except AssertionError as e:
            tb = e.__traceback__
            while tb.tb_next:
                tb = tb.tb_next
            assert tb.tb_lineno == 82 and tb.tb_frame.f_code.co_name == "sanitize"
            ctx = tb.tb_frame.f_locals

            def snap(w):
                return [
                    (
                        f.san.key(c),
                        c.value,
                        c.data_type,
                        c.number_format,
                        c.comment and c.comment.text,
                    )
                    for c in f.san.cells(w)
                ]

            a, b = map(snap, (ctx["w"], ctx["clone"]))
            assert (len(a), len(b)) == (4585, 4137) and [
                v for v in a if v[1:3] != ("", "s")
            ] == b
        else:
            raise AssertionError("expected historical assertion")
        return "empty_strings_448"
    return ""


if __name__ == "__main__":
    assert os.getenv("V326_OFFLINE")
    gates("C033", 1, True)
    print("independent C033 score PASS")
