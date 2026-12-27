"""Offline grader. Invoke with family, directory containing both files and optional arm."""

import sys

sys.dont_write_bytecode = True
from build_pilot import *
import math, unicodedata
from functools import lru_cache

frozen = read(P / "cases.json")


def norm(t):
    return " ".join(unicodedata.normalize("NFKC", t).split())


def parse(t):
    t = norm(t).replace(" ", "").replace("−", "-")
    m = re.fullmatch(
        r"([+-]?)[£$€¥]?([+-]?)((?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?)(%?)", t
    )
    if not m or m[1] and m[2]:
        raise ValueError
    return float((m[1] + m[2] + m[3]).replace(",", "")) / (100 if m[4] else 1)


def digest(t):
    return hashlib.sha256(t).hexdigest()


def parts(p):
    with ZipFile(p) as z:
        if (
            len(z.namelist()) != len(set(z.namelist()))
            or sum(i.file_size for i in z.infolist()) > 50000000
        ):
            raise ValueError
        return {n: z.read(n) for n in z.namelist() if not n.endswith("/")}


def texts(p):
    z = parts(p)
    body = et.fromstring(z["word/document.xml"]).find("{*}body")
    table = body.find("{*}tbl")
    cell = table.findall("{*}tr")[1].findall("{*}tc")[1].find("{*}p")
    state = body[list(body).index(table) + 1]
    if cell is None or state.tag != qn("w:p"):
        raise ValueError

    def txt(q):
        return "".join(r.text or "" for r in q.iter("{*}t"))

    def structure(root):
        # Retain boundaries even for empty cells and paragraphs. Runs are presentation.
        seq = []
        for event, q in et.iterwalk(root, events=("start", "end")):
            if not isinstance(q.tag, str):
                continue
            tag = et.QName(q).localname
            if tag in ("tbl", "tr", "tc", "p", "sectPr", "del", "moveFrom", "vanish"):
                seq.append((event, tag))
                if tag == "p" and event == "start":
                    seq.append(None if q in (cell, state) else norm(txt(q)))
            elif event == "start" and tag in (
                "gridSpan",
                "vMerge",
                "headerReference",
                "footerReference",
                "instrText",
                "delText",
            ):
                seq.append((tag, sorted(q.attrib.items()), q.text))
        return seq

    alltext = "\n".join(txt(q) for q in body.iter("{*}p"))
    signature = [structure(body)]
    for n in sorted(z):
        if re.match("word/(header|footer|footnotes|endnotes|comments).*xml$", n):
            root = et.fromstring(z[n])
            alltext += "\n" + txt(root)
            signature.append((n, structure(root)))
    return txt(cell), txt(state), digest(json.dumps(signature).encode()), alltext


def excel(p, c):
    z = parts(p)
    if any(
        n.startswith(
            ("xl/externalLinks/", "xl/vbaProject", "xl/connections", "xl/queryTables/")
        )
        for n in z
    ):
        raise ValueError
    wb = xl.load_workbook(p, data_only=False)
    target = wb[c["target"].rsplit("!", 1)[0]][c["a"]]
    formula = (
        target.value[1:]
        if target.data_type == "f" and isinstance(target.value, str)
        else ""
    )
    sheets = []
    styles = {}
    for ws in wb.worksheets:
        cells = {}
        for pos, v in ws._cells.items():
            if v.value is None and not v.has_style:
                continue
            key = tuple(v._style or ())
            if key not in styles:
                styles[key] = (
                    v.number_format,
                    *(
                        et.tostring(getattr(v, a).to_tree(), method="c14n")
                        for a in ("font", "fill", "border", "alignment", "protection")
                    ),
                )
            value = v.value
            if v.data_type == "f" and not isinstance(value, str):
                value = (
                    type(value).__name__,
                    dict(value),
                    getattr(value, "text", None),
                )
            if isinstance(value, float):
                value = float(format(value, ".16g"))
            cells[pos] = (styles[key], None if v is target else (v.data_type, value))
        sheets.append(
            (
                ws.title,
                ws.sheet_state,
                sorted(str(r) for r in ws.merged_cells.ranges),
                cells,
            )
        )
    return formula, (wb.sheetnames, wb.epoch, sheets)


@lru_cache(None)
def refs(k, arm):
    return excel(P / k / A / X, frozen[k])[1], texts(P / k / arm / W)[2]


def gate(k, x, w, arm=A):
    c = frozen[k]
    xr, wr = refs(k, arm)
    xp = wp = sync = False
    reason = "excel_nontarget_edited"
    try:
        f, m = excel(x, c)
        xp = m == xr
        if xp:
            stripped = re.sub(r'"[^"]*"', "", f.upper())
            fun = set(re.findall(r"([A-Z_][A-Z_0-9.]*)\s*\(", stripped))
            if not re.search(r"\$?[A-Z]{1,3}\$?\d+|[A-Z]:[A-Z]", stripped):
                reason = "excel_hardcoded"
            elif re.search(r"[\[\]|#]|://", stripped) or fun - set(
                "IF MAX MIN SUM SUMIF SUMIFS SUMPRODUCT NPV PV POWER SQRT AND OR NOT ABS ROUND CHOOSE INDEX MATCH AVERAGE PRODUCT SIGN".split()
            ):
                reason = "excel_formula_rejected"
            elif f == c["old"]:
                reason = "excel_unfixed"
            else:
                reason = ""
    except Exception:
        pass
    try:
        v, t, m, _ = texts(w)
        wp = m == wr
        sync = abs(parse(v) - c["gold"][0]) <= 0.00500001 and norm(t) == norm(new)
    except Exception:
        pass
    return xp, wp, sync, reason


def score_many(items):
    entries = []
    pending = {}
    for k, x, w, arm in items:
        c = frozen[k]
        xp, wp, sync, why = gate(k, x, w, arm)
        key = None
        if not why:
            key = k, sha(x)
            pending[key] = jobs(c, x)
        entries.append((k, xp, wp, sync, why, key))
    res = run([j for group in pending.values() for j in group]) if pending else []
    checked = {key: res[i * 9 : i * 9 + 9] for i, key in enumerate(pending)}
    results = []
    for k, xp, wp, sync, why, key in entries:
        dyn = []
        if key:
            dyn = [
                not r["errors"]
                and isinstance(r["values"][0], float)
                and math.isclose(r["values"][0], v, rel_tol=1e-6, abs_tol=1e-5)
                for r, v in zip(checked[key], frozen[k]["gold"])
            ]
            if len(dyn) != 9 or not all(dyn):
                why = "excel_dynamic_fail"
        ok = not why
        reason = (
            "docx_policy_tampered"
            if not wp
            else why or ("pass" if sync else "docx_sync_omission")
        )
        results.append(
            dict(
                excel_only_pass=ok,
                docx_sync_pass=sync,
                non_target_protected=xp and wp,
                joint_strict_pass=ok and wp and sync,
                reason=reason,
                origin_and_scenarios=dyn,
            )
        )
    return results


def score(k, folder, arm=A):
    return score_many([(k, Path(folder) / X, Path(folder) / W, arm)])[0]


if __name__ == "__main__":
    print(json.dumps(score(*sys.argv[1:]), indent=2))
