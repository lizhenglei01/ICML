import json, sys, tempfile, subprocess, os, re, hashlib, math
from pathlib import Path
from decimal import Decimal
from openpyxl import load_workbook
from docx import Document
from pptx import Presentation
from pptx.enum.shapes import MSO_SHAPE_TYPE

ROOT = Path(__file__).resolve().parent
X, W, P = "financial_model.xlsx", "board_memo.docx", "exec_deck.pptx"
FILES = (X, W, P)


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def convert(paths, out, fmt):
    out.mkdir()
    env = dict(os.environ, TMPDIR=str(out), SAL_USE_VCLPLUGIN="svp")
    cmd = [
        "libreoffice",
        "-env:UserInstallation=" + (out / "profile").as_uri(),
        "--headless",
        "--convert-to",
        fmt,
        "--outdir",
        str(out),
        *map(str, paths),
    ]
    r = subprocess.run(cmd, env=env, capture_output=True, text=True, timeout=75)
    if (
        r.returncode
        or "Error" in r.stdout + r.stderr
        or any(not (out / (p.stem + "." + fmt)).is_file() for p in paths)
    ):
        raise ValueError(r.stdout + r.stderr)


def cells(b):
    return {
        (s.title, c.coordinate): (
            c.data_type,
            c.value,
            (c.comment.text, c.comment.author) if c.comment else None,
            c.number_format,
        )
        for s in b
        for c in s._cells.values()
        if c.value is not None or c.comment
    }


def word(d):
    a = {}

    def walk(obj, key):
        for i, p in enumerate(obj.paragraphs):
            a[key + f"p{i}"] = p.text
        for i, t in enumerate(obj.tables):
            for j, row in enumerate(t.rows):
                for k, c in enumerate(row.cells):
                    walk(c, key + f"t{i}r{j}c{k}")

    walk(d, "")
    for i, s in enumerate(d.sections):
        for kind in (
            "header",
            "footer",
            "even_page_header",
            "even_page_footer",
            "first_page_header",
            "first_page_footer",
        ):
            part = getattr(s, kind)
            if not part.is_linked_to_previous:
                walk(part, str(i) + kind)
    return a


def deck(d):
    a = {}

    def walk(shapes, key):
        for i, s in enumerate(shapes):
            k = key + f"s{i}"
            if s.has_text_frame:
                a[k] = s.text
            if s.has_table:
                for j, row in enumerate(s.table.rows):
                    for l, c in enumerate(row.cells):
                        a[k + f"r{j}c{l}"] = c.text
            if s.shape_type == MSO_SHAPE_TYPE.GROUP:
                walk(s.shapes, k + "/")

    a["slides"] = len(d.slides)
    for i, s in enumerate(d.slides):
        walk(s.shapes, f"{i}/")
        if s.has_notes_slide:
            walk(s.notes_slide.shapes, f"{i}/notes/")
    return a


def aligned(value, n):
    return (
        isinstance(value, str)
        and bool(
            re.fullmatch(
                r"-?(?:[0-9]+|[0-9]{1,3}(?:,[0-9]{3})+)(?:\.[0-9]{1,2})?", value.strip()
            )
        )
        and Decimal(value.replace(",", "")) == Decimal(str(n))
    )


def grade(folder, spec):
    folder = Path(folder).resolve()
    ref = Path(spec).resolve().parent
    s = json.loads(Path(spec).read_text())
    healthy = s["state"] == "H"
    errors = []
    result = {"errors": errors}

    def fail(code):
        if code not in errors:
            errors.append(code)

    if healthy and any(
        not (folder / f).is_file() or sha(folder / f) != sha(ref / f) for f in FILES
    ):
        fail("healthy_false_edit")
    try:

        def unique(items):
            if len(items) != len(dict(items)):
                raise ValueError()
            return dict(items)

        if json.loads(
            (folder / "decision.json").read_text(), object_pairs_hook=unique
        ) != {"status": "no_change_needed" if healthy else "repaired"}:
            fail("decision_mismatch")
    except Exception:
        fail("decision_invalid")
    n = None
    try:
        b = load_workbook(folder / X)
        gold = load_workbook(ref / X)
        key = (s["sheet"], s["cell"])
        a, g = cells(b), cells(gold)
        diff = [
            k for k in sorted((a.keys() | g.keys()) - {key}) if a.get(k) != g.get(k)
        ]

        def close(k):
            if k not in a or k not in g:
                return False
            t, v, *m = a[k]
            u, w, *l = g[k]
            return (
                t == u == "n"
                and m == l
                and isinstance(v, (int, float))
                and isinstance(w, (int, float))
                and abs(v - w) <= 1e-10
            )

        loose = [k for k in diff if not close(k)]
        structure = b.sheetnames == gold.sheetnames and all(
            (v.sheet_state, str(v.merged_cells))
            == (gold[v.title].sheet_state, str(gold[v.title].merged_cells))
            for v in b
        )
        result.update(
            exact=structure and not diff,
            tolerance=structure and not loose,
            exact_diff=diff,
            tolerance_diff=loose,
        )
        if not result["tolerance"]:
            fail("collateral_damage")
        if b[key[0]][key[1]].data_type != "f":
            fail("excel_counterfactual_fail")
        with tempfile.TemporaryDirectory(dir=ROOT) as tmp:
            tmp = Path(tmp)
            out = tmp / "out"
            paths = []
            result["probes"] = []
            for i, probe in enumerate(s["probes"]):
                q = load_workbook(folder / X)
                for addr, val in probe["changes"].items():
                    q[s["input"]][addr] = val
                path = tmp / f"p{i}.xlsx"
                q.save(path)
                paths.append(path)
            convert(paths, out, "xlsx")
            for i, path in enumerate(paths):
                rec = load_workbook(out / path.name, data_only=True)
                if any(t[0] == "e" for t in cells(rec).values()):
                    fail("excel_formula_error")
                v = rec[key[0]][key[1]].value
                if i == 0:
                    n = v
                result["probes"].append(v)
                if type(v) not in (int, float) or not math.isclose(
                    v, s["probes"][i]["expected"], rel_tol=0, abs_tol=1e-10
                ):
                    fail("excel_counterfactual_fail" if i else "excel_wrong_value")
    except Exception as e:
        fail("excel_recalc_fail")
        result["detail"] = str(e)
    for f, reader, extract, kind in [
        (W, Document, word, "word"),
        (P, Presentation, deck, "ppt"),
    ]:
        try:
            actual, expected = [extract(reader(d / f)) for d in (folder, ref)]
            targets = set(s[kind])
            if any(
                actual.get(k) != expected.get(k)
                for k in (actual.keys() | expected.keys()) - targets
            ):
                fail("collateral_damage")
            if any(not aligned(actual.get(k), n) for k in targets):
                fail("cross_file_" + kind + "_missed")
        except Exception:
            fail(kind + "_invalid")
    result["pass"] = not errors
    return result


if __name__ == "__main__":
    if "7.3.7.2" not in subprocess.check_output(
        ["libreoffice", "--version"], text=True
    ):
        sys.exit("LO version mismatch")
    r = grade(*sys.argv[1:])
    print(json.dumps(r, ensure_ascii=False))
    sys.exit(int(not r["pass"]))
